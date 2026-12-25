"""Manual shortlisting: filter a leaderboard CSV down to 5 models using budget, latency and availability constraints.
Writes model_shortlist.csv: the 5 shortlisted models first, then every other model with the reason it was not picked.

    python shortlist_models.py
    python shortlist_models.py --queries-per-day 10000 --budget-inr 50000
"""
import argparse
import csv
import json
import urllib.request

# ---------------------------------------------------------------- assumptions (change me)
BUDGET_INR = 50_000         # monthly budget
QUERIES_PER_DAY = 20_000     # expected load
INPUT_TOKENS = 716           # system prompt (~730) + question, see print_prompt.py
OUTPUT_TOKENS = 262          # a SQL query. Reasoning models may emit more, so treat cost as a floor
USD_TO_INR = 90
TOP_N = 5
LATENCY_LIMIT_SEC = "5-8s"   # only used for the label; the leaderboard has no latency data, see latency_risk()


def num(x):
    return float(x) if x not in ("", None) else None


def latency_risk(out_price):
    """The CSV has NO latency data, so this is a rough proxy: pricier output usually means a bigger / reasoning-heavy
    model with slower responses. It is a flag to verify in the eval, not a measurement."""
    if out_price is None:
        return "unknown"
    return "low" if out_price <= 5 else "medium" if out_price <= 15 else "high"


def openrouter_catalog():
    """slug -> (input $/1M, output $/1M). Returns {} if offline."""
    try:
        data = json.load(urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=15))["data"]
        return {m["id"]: (float(m["pricing"]["prompt"]) * 1e6, float(m["pricing"]["completion"]) * 1e6) for m in data
                if not m["id"].startswith("~") and ":" not in m["id"]}
    except Exception:
        return {}


def find_slug(name, catalog):
    """'DeepSeek V4.1 Flash 1214' -> 'deepseek/deepseek-v4.1-flash-1214'"""
    key = name.lower().replace(" ", "-")
    return next((s for s in catalog if s.split("/", 1)[1] == key), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="benchlm-leaderboard.csv")
    ap.add_argument("--out", default="model_shortlist.csv")
    ap.add_argument("--budget-inr", type=float, default=BUDGET_INR)
    ap.add_argument("--queries-per-day", type=int, default=QUERIES_PER_DAY)
    args = ap.parse_args()

    catalog = openrouter_catalog()
    print(f"OpenRouter catalog: {len(catalog)} models" if catalog else "OpenRouter unreachable: availability not checked")
    queries_month = args.queries_per_day * 30

    rows = []
    for r in csv.DictReader(open(args.csv)):
        slug = find_slug(r["model"], catalog)
        in_p, out_p = num(r["inputPrice"]), num(r["outputPrice"])
        source = "leaderboard CSV"
        if slug:  # what you will actually pay on OpenRouter beats the CSV's list price
            in_p, out_p, source = *catalog[slug], "OpenRouter live"
        has_price = in_p is not None and out_p is not None and (in_p + out_p) > 0
        cost_q = (INPUT_TOKENS * in_p + OUTPUT_TOKENS * out_p) / 1e6 * USD_TO_INR if has_price else None
        rows.append({
            "leaderboard_rank": int(r["rank"]), "model": r["model"], "creator": r["creator"], "license": r["sourceType"],
            "score": num(r["overallScore"]), "score_90pct_low": num(r["interval90Lower"]), "score_90pct_high": num(r["interval90Upper"]),
            "evidence": r["evidenceStatus"], "reasoning": num(r["reasoning"]), "instruction_following": num(r["instructionFollowing"]),
            "input_usd_per_1M": in_p, "output_usd_per_1M": out_p, "price_source": source if has_price else "none",
            "cost_per_1k_queries_inr": round(cost_q * 1000, 1) if has_price else None,
            "monthly_cost_inr": round(cost_q * queries_month) if has_price else None,
            "max_queries_per_day_in_budget": int(args.budget_inr / (cost_q * 30)) if has_price else None,
            "latency_risk": latency_risk(out_p) if has_price else "unknown",
            "openrouter_slug": slug or "", "_has_price": has_price, "_cost_q": cost_q,
        })

    # ---- hard filters: every failed filter is recorded, so discarded models explain themselves
    for m in rows:
        why = []
        if not m["_has_price"]:
            why.append("no hosted price in data (cannot budget)")
        elif m["monthly_cost_inr"] > args.budget_inr:
            why.append(f"over budget: ~Rs {m['monthly_cost_inr']:,}/month > Rs {args.budget_inr:,.0f} at {args.queries_per_day:,} queries/day")
        if m["latency_risk"] == "high":
            why.append(f"latency risk high (output ${m['output_usd_per_1M']}/1M suggests a slow frontier/reasoning model; target {LATENCY_LIMIT_SEC})")
        if catalog and not m["openrouter_slug"]:
            why.append("not found on OpenRouter")
        m["_why"] = why

    # ---- among models that pass: best score first, one model per creator (so the 5 are genuinely different)
    passing = sorted((m for m in rows if not m["_why"]), key=lambda m: -m["score"])
    shortlist, seen = [], {}
    for m in passing:
        if m["creator"] in seen:
            m["_why"] = [f"same creator as higher-scored {seen[m['creator']]} (kept one per creator for variety)"]
        elif len(shortlist) < TOP_N:
            shortlist.append(m)
            seen[m["creator"]] = m["model"]
        else:
            m["_why"] = [f"passes all filters but outside top {TOP_N} (reserve)"]

    for m in rows:
        if m in shortlist:
            m["status"], m["shortlist_position"] = "SHORTLISTED", shortlist.index(m) + 1
            notes = ["passes budget, latency-risk and availability filters"]
            if m["evidence"] != "supported":
                notes.append("score is ESTIMATED (fewer sources): confirm in eval")
            m["decision_reason"] = "; ".join(notes)
        else:
            reserve = m["_why"] and m["_why"][0].startswith("passes all")
            m["status"], m["shortlist_position"] = ("RESERVE" if reserve else "DISCARDED"), ""
            m["decision_reason"] = "; ".join(m["_why"])

    order = {"SHORTLISTED": 0, "RESERVE": 1, "DISCARDED": 2}
    rows.sort(key=lambda m: (order[m["status"]], m["shortlist_position"] or 0, m["leaderboard_rank"]))
    cols = ["status", "shortlist_position", "model", "creator", "license", "leaderboard_rank", "score", "score_90pct_low", "score_90pct_high",
            "evidence", "reasoning", "instruction_following", "input_usd_per_1M", "output_usd_per_1M", "price_source",
            "cost_per_1k_queries_inr", "monthly_cost_inr", "max_queries_per_day_in_budget", "latency_risk", "openrouter_slug", "decision_reason"]
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    print(f"\nAssumptions: Rs {args.budget_inr:,.0f}/month, {args.queries_per_day:,} queries/day, {INPUT_TOKENS} in + {OUTPUT_TOKENS} out tokens, Rs {USD_TO_INR}/USD")
    print(f"Wrote {args.out}: {len(shortlist)} shortlisted, {sum(m['status'] == 'RESERVE' for m in rows)} reserve, {sum(m['status'] == 'DISCARDED' for m in rows)} discarded\n")
    for m in shortlist:
        print(f"  {m['shortlist_position']}. {m['model']:<26} score {m['score']:<5} ~Rs {m['monthly_cost_inr']:>6,}/month  {m['openrouter_slug']}  [{m['evidence']}]")


if __name__ == "__main__":
    main()
