"""Step 3: ask every model every golden question (through OpenRouter), score the SQL it returns,
print each result live, and finish with the model-selection report. Everything is terminal output; no files are written.

    python 03_run_eval.py                  # full run
    python 03_run_eval.py --limit 3        # smoke test with 3 questions
    python 03_run_eval.py --min-accuracy 80 --max-p95 8 --max-cost 1.5   # hard requirements
"""
import argparse
import json
import math
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv
from openai import APIConnectionError, InternalServerError, OpenAI, RateLimitError
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import config
from config import GOLDEN_PATH, MODELS, OPENROUTER_BASE_URL, WEIGHTS
from schema import SCHEMA_SQL
from sql_utils import connect_readonly, extract_sql, normalise_rows, rows_match, run_query

console = Console()
LEVELS = ["easy", "medium", "hard"]

SYSTEM_PROMPT = f"""You are a data analyst for a food delivery company. Write ONE SQLite query that answers the user's question.

Rules:
- Output only the SQL. No explanation, no markdown.
- Only SELECT (or WITH ... SELECT). Use SQLite syntax and functions.
- Return exactly the columns the question asks for, nothing extra.
- Round averages, percentages and money to 2 decimals when the question says so.
- Orders cover calendar year 2025. Timestamps are text like 'YYYY-MM-DD HH:MM:SS'.

Database schema:
{SCHEMA_SQL}"""


# ============================================================ 1. CALL + SCORE
class Throttle:
    """Waits `interval` seconds between the START of one call and the next, across all worker threads,
    so we stay under a requests-per-minute limit."""

    def __init__(self):
        self.interval, self.next_slot, self.lock = 0.0, 0.0, threading.Lock()

    def wait(self):
        if not self.interval:
            return
        with self.lock:
            now = time.monotonic()
            slot = max(now, self.next_slot)
            self.next_slot = slot + self.interval
        time.sleep(slot - now)


THROTTLE = Throttle()
MAX_RETRIES = 8  # for rate limits (429) and temporary network/server errors


def retry_wait(error, attempt):
    """Honour the server's Retry-After header if there is one, otherwise back off 5s, 10s, 20s, 40s, then 60s."""
    try:
        return float(error.response.headers["retry-after"])
    except Exception:
        return min(5 * 2 ** attempt, 60)


def ask_model(client, model, question):
    """One model call. Returns (text, latency_sec, prompt_tokens, completion_tokens, cost_usd)."""
    for attempt in range(MAX_RETRIES + 1):
        THROTTLE.wait()
        start = time.perf_counter()  # latency covers only the attempt that succeeded, not throttling or retry waits
        try:
            resp = client.chat.completions.create(
                model=model["id"],
                messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}],
                temperature=0,
                max_tokens=2000,
                extra_body={"usage": {"include": True}},  # ask OpenRouter to report the real $ cost
            )
            break
        except (RateLimitError, APIConnectionError, InternalServerError) as e:
            if attempt == MAX_RETRIES:
                raise
            wait = retry_wait(e, attempt)
            console.print(f"  [dim]{model['name']}: {type(e).__name__}, retrying in {wait:.1f}s (attempt {attempt + 1}/{MAX_RETRIES})[/]")
            time.sleep(wait)
    latency = time.perf_counter() - start
    p, c = resp.usage.prompt_tokens, resp.usage.completion_tokens
    cost = getattr(resp.usage, "cost", None)
    if cost is None:  # fall back to our own price table
        cost = (p * model["in_price"] + c * model["out_price"]) / 1_000_000
    return resp.choices[0].message.content or "", latency, p, c, cost


def evaluate_one(client, model, q):
    rec = {"model": model["id"], "qid": q["id"], "difficulty": q["difficulty"], "question": q["question"],
           "valid_sql": False, "correct": False, "error_type": None, "detail": None,
           "latency": None, "prompt_tokens": 0, "completion_tokens": 0, "cost": 0.0}
    try:
        text, rec["latency"], rec["prompt_tokens"], rec["completion_tokens"], rec["cost"] = ask_model(client, model, q["question"])
    except Exception as e:
        rec.update(error_type="api_error", detail=str(e)[:120])
        return rec

    sql = extract_sql(text)
    try:
        rows = run_query(connect_readonly(), sql)  # does the SQL even run?
        rec["valid_sql"] = True
        rec["correct"] = rows_match(rows, q["expected_rows"], q["ordered"])  # does it return the right data?
        if not rec["correct"]:
            rec["error_type"] = "wrong_result"
            got, want = normalise_rows(rows), q["expected_rows"]
            rec["detail"] = f"got {str(got)[:40]}, expected {str(want)[:40]}" if len(want) <= 2 else f"got {len(got)} rows, expected {len(want)}"
    except Exception as e:
        rec.update(error_type="invalid_sql", detail=str(e)[:100])
    return rec


def print_live(rec):
    """One line per model call, printed as soon as it is scored."""
    if rec["correct"]:
        verdict = "[green]✓ correct[/]"
    elif rec["error_type"] == "wrong_result":
        verdict = f"[red]✗ wrong result[/] [dim]({rec['detail']})[/]"
    elif rec["error_type"] == "invalid_sql":
        verdict = f"[yellow]⚠ invalid SQL[/] [dim]({rec['detail']})[/]"
    else:
        verdict = f"[magenta]! API error[/] [dim]({rec['detail']})[/]"
    lat = f"{rec['latency']:.2f}s" if rec["latency"] is not None else "  -  "
    console.print(f"  {rec['qid']} {rec['difficulty']:<6} {verdict}  [dim]{lat:>6}  ${rec['cost']:.5f}  {rec['question'][:50]}[/]", no_wrap=True, overflow="ellipsis")


# ============================================================ 2. REPORT
def percentile(values, p):
    s = sorted(values)
    return s[min(len(s) - 1, math.ceil(p / 100 * len(s)) - 1)] if s else float("nan")


def pct(n, d):
    return 100 * n / d if d else 0.0


def bar(value, max_value, width=28, color="cyan"):
    filled = int(round(width * value / max_value)) if max_value else 0
    return f"[{color}]{'█' * filled}[/]{'░' * (width - filled)}"


def ratio_to_best(best, value):
    """1.0 for the best model, smaller for worse. Used for 'lower is better' metrics."""
    return best / value if value > 0 else 1.0


def compute_stats(results):
    stats = []
    for m in MODELS:
        recs = [r for r in results if r["model"] == m["id"] and r["error_type"] != "api_error"]
        if not recs:
            continue
        lat = [r["latency"] for r in recs]
        stats.append({
            "name": m["name"], "n": len(recs),
            "accuracy": pct(sum(r["correct"] for r in recs), len(recs)),
            "valid": pct(sum(r["valid_sql"] for r in recs), len(recs)),
            "by_level": {lv: pct(sum(r["correct"] for r in recs if r["difficulty"] == lv),
                                 sum(1 for r in recs if r["difficulty"] == lv)) for lv in LEVELS},
            "p50": percentile(lat, 50), "p95": percentile(lat, 95),
            "cost_1k": 1000 * sum(r["cost"] for r in recs) / len(recs),
            "tokens": sum(r["prompt_tokens"] + r["completion_tokens"] for r in recs) / len(recs),
            "failed": {r["qid"]: r["error_type"] for r in recs if not r["correct"]},
        })
    return stats


def print_report(results, golden, args):
    stats = compute_stats(results)
    if not stats:
        console.print("[red]No successful model calls, nothing to report.[/]")
        return
    console.rule("[bold cyan]MODEL SELECTION REPORT")
    for m in MODELS:  # API errors are excluded from every statistic, so say so loudly instead of hiding it
        n_err = sum(r["model"] == m["id"] and r["error_type"] == "api_error" for r in results)
        if n_err:
            console.print(f"[yellow]⚠ {m['name']}: {n_err} of {len(golden)} calls failed with API errors and are NOT counted below. Its numbers cover fewer questions, so re-run before trusting them.[/]")

    # --- hard requirements eliminate models before ranking
    for s in stats:
        reasons = []
        if args.min_accuracy is not None and s["accuracy"] < args.min_accuracy:
            reasons.append(f"accuracy {s['accuracy']:.1f}% < {args.min_accuracy:g}%")
        if args.max_p95 is not None and s["p95"] > args.max_p95:
            reasons.append(f"p95 {s['p95']:.1f}s > {args.max_p95}s")
        if args.max_cost is not None and s["cost_1k"] > args.max_cost:
            reasons.append(f"${s['cost_1k']:.2f}/1k > ${args.max_cost}")
        s["eliminated"] = "; ".join(reasons)
    eligible = [s for s in stats if not s["eliminated"]]

    # --- weighted score (only among eligible models)
    if eligible:
        best_lat, best_cost = min(s["p50"] for s in eligible), min(s["cost_1k"] for s in eligible)
        for s in eligible:
            s["score"] = 100 * (WEIGHTS["accuracy"] * s["accuracy"] / 100
                                + WEIGHTS["latency"] * ratio_to_best(best_lat, s["p50"])
                                + WEIGHTS["cost"] * ratio_to_best(best_cost, s["cost_1k"]))

    # --- metrics table
    t = Table(title="Metrics per model", header_style="bold")
    for col in ["Model", "Accuracy", "Easy", "Medium", "Hard", "Valid SQL", "p50 latency", "p95 latency", "$ / 1k queries", "Avg tokens"]:
        t.add_column(col, justify="left" if col == "Model" else "right")
    for s in sorted(stats, key=lambda x: -x["accuracy"]):
        name = f"[strike red]{s['name']}[/]" if s["eliminated"] else s["name"]
        t.add_row(name, f"[bold]{s['accuracy']:.1f}%[/]", *(f"{s['by_level'][lv]:.0f}%" for lv in LEVELS),
                  f"{s['valid']:.1f}%", f"{s['p50']:.2f}s", f"{s['p95']:.2f}s", f"${s['cost_1k']:.3f}", f"{s['tokens']:.0f}")
    console.print(t)
    for s in stats:
        if s["eliminated"]:
            console.print(f"[red]Eliminated:[/] {s['name']}  ({s['eliminated']})")

    # --- bar charts
    console.print()
    for title, key, fmt, color, top in [("Accuracy (higher is better)", "accuracy", "{:.1f}%", "green", 100),
                                        ("Median latency (lower is better)", "p50", "{:.2f}s", "yellow", None),
                                        ("Cost per 1k queries (lower is better)", "cost_1k", "${:.3f}", "magenta", None)]:
        console.print(f"[bold]{title}[/]")
        mx = top or max(s[key] for s in stats)
        for s in stats:
            console.print(f"  {s['name']:<18} {bar(s[key], mx, color=color)} {fmt.format(s[key])}")
        console.print()

    if not eligible:
        console.print(Panel("[red]No model satisfies your hard requirements. Relax the constraints.[/]"))
        return

    # --- leaderboard
    w = WEIGHTS
    lb = Table(title=f"Leaderboard  (weights: accuracy {w['accuracy']:.0%} | latency {w['latency']:.0%} | cost {w['cost']:.0%})", header_style="bold")
    for col in ["#", "Model", "Score /100", "Accuracy", "p50", "$ / 1k"]:
        lb.add_column(col, justify="left" if col == "Model" else "right")
    ranked = sorted(eligible, key=lambda x: -x["score"])
    for i, s in enumerate(ranked, 1):
        lb.add_row(str(i), s["name"], f"[bold]{s['score']:.1f}[/]", f"{s['accuracy']:.1f}%", f"{s['p50']:.2f}s", f"${s['cost_1k']:.3f}")
    console.print(lb)

    # --- which questions tripped models up
    ft = Table(title="Questions that tripped up at least one model   (✗ wrong result, ⚠ SQL error)", header_style="bold")
    ft.add_column("ID"); ft.add_column("Level"); ft.add_column("Question", max_width=50, overflow="ellipsis", no_wrap=True)
    for s in stats:
        ft.add_column(s["name"], justify="center")
    failed_ids = sorted({qid for s in stats for qid in s["failed"]}, key=lambda x: -sum(x in s["failed"] for s in stats))
    for qid in failed_ids[:15]:
        marks = ["[green]✓[/]" if qid not in s["failed"] else ("[red]✗[/]" if s["failed"][qid] == "wrong_result" else "[yellow]⚠[/]") for s in stats]
        ft.add_row(qid, golden[qid]["difficulty"], golden[qid]["question"], *marks)
    console.print(ft)
    if len(failed_ids) > 15:
        console.print(f"[dim]... and {len(failed_ids) - 15} more (showing the 15 most-failed)[/]")

    # --- verdict
    acc = max(eligible, key=lambda s: s["accuracy"])
    fast = min(eligible, key=lambda s: s["p50"])
    cheap = min(eligible, key=lambda s: s["cost_1k"])
    console.print(Panel(
        f"[bold green]Best overall:[/]   {ranked[0]['name']}  (score {ranked[0]['score']:.1f})\n"
        f"[bold]Most accurate:[/]  {acc['name']}  ({acc['accuracy']:.1f}%)\n"
        f"[bold]Fastest:[/]        {fast['name']}  (p50 {fast['p50']:.2f}s)\n"
        f"[bold]Cheapest:[/]       {cheap['name']}  (${cheap['cost_1k']:.3f} per 1k queries)\n\n"
        f"[dim]Change WEIGHTS in config.py (or pass --min-accuracy / --max-p95 / --max-cost) to match your own priorities; the winner may change.[/]",
        title="Verdict", style="green"))


# ============================================================ 3. MAIN
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="only use the first N questions")
    parser.add_argument("--workers", type=int, default=4, help="parallel requests per model")
    parser.add_argument("--interval", type=float, default=config.CALL_INTERVAL_SEC, help="seconds between model calls (0 = no delay)")
    parser.add_argument("--min-accuracy", type=float, default=config.MIN_ACCURACY, help="min accuracy %%")
    parser.add_argument("--max-p95", type=float, default=config.MAX_P95_LATENCY_SEC, help="max p95 latency in seconds")
    parser.add_argument("--max-cost", type=float, default=config.MAX_COST_PER_1K_QUERIES, help="max $ per 1k queries")
    args = parser.parse_args()

    load_dotenv()
    if not os.getenv("OPENROUTER_API_KEY"):
        raise SystemExit("Set OPENROUTER_API_KEY in .env (see .env.example)")
    # max_retries=0: we do our own retries in ask_model() so waiting time never leaks into the latency numbers
    client = OpenAI(base_url=OPENROUTER_BASE_URL, api_key=os.environ["OPENROUTER_API_KEY"], max_retries=0)
    THROTTLE.interval = args.interval

    golden_list = json.loads(GOLDEN_PATH.read_text())[: args.limit]
    golden = {g["id"]: g for g in golden_list}

    # Expected answers are computed NOW by running each reference SQL on the current DB, never read from a file,
    # so changing the data can't make the golden answers stale.
    conn = connect_readonly()
    for g in golden_list:
        try:
            g["expected_rows"] = normalise_rows(run_query(conn, g["sql"]))
        except Exception as e:
            raise SystemExit(f"Reference SQL for {g['id']} failed on the current DB ({e}). Fix golden_questions.py and re-run 02_build_golden.py")

    console.print(Panel(f"[bold]Food Delivery Analyst: Text-to-SQL Model Evaluation[/]\n"
                        f"{len(golden_list)} questions x {len(MODELS)} models via OpenRouter  |  scoring: execution match "
                        f"(reference SQL vs model SQL, both run live on the current DB)", style="cyan"))

    results = []
    for m in MODELS:
        console.rule(f"[bold]{m['name']}[/]  [dim]{m['id']}")
        with ThreadPoolExecutor(args.workers) as pool:
            # map() runs calls in parallel but yields in question order, so the live output reads top to bottom
            model_results = []
            for rec in pool.map(lambda q: evaluate_one(client, m, q), golden_list):
                print_live(rec)
                model_results.append(rec)
        ok = sum(r["correct"] for r in model_results)
        api_err = sum(r["error_type"] == "api_error" for r in model_results)
        answered = len(model_results) - api_err
        note = f"  [yellow]({api_err} calls failed with API errors and are excluded)[/]" if api_err else ""
        console.print(f"  [bold]{m['name']}: {ok}/{answered} correct ({pct(ok, answered):.0f}%)[/]{note}\n")
        results += model_results

    print_report(results, golden, args)


if __name__ == "__main__":
    main()
