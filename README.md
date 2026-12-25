# Choosing the right LLM: custom evals for a Food Delivery SQL Analyst

A business user asks a question in English ("which restaurant earned the most in each city?"). The model writes **one SQLite query**. We run it and compare the data it returns with what the hand-written reference query returns on the same DB, then rank 5 models on **accuracy, latency and cost**.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # add your OPENROUTER_API_KEY
```

Edit `MODELS` in `config.py` with your 5 shortlisted OpenRouter slugs (https://openrouter.ai/models).

## Run (one script per video chapter)

| Step | Command                     | What it does                                                                                                                                                                                                                                |
| ---- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1    | `python 01_prepare_db.py`   | Creates `food_delivery.db`: 7 tables, ~6k orders (seeded, reproducible)                                                                                                                                                                     |
| 2    | `python 02_build_golden.py` | Validates 48 hand-written reference queries (15 easy / 20 medium / 13 hard) and saves question + reference SQL to `golden.json`. Expected rows are NOT stored: step 3 re-runs the reference SQL live, so changing the data never makes answers stale |
| 3    | `python 03_run_eval.py`     | Asks all models all questions via OpenRouter. Prints ✓/✗/⚠ for every call as it happens, then the full report (metrics table, bar charts, weighted leaderboard, failure matrix, verdict). Nothing is written to disk. Try `--limit 3` first |

## Shortlisting models (optional, before the eval)

`python shortlist_models.py` filters `benchlm-leaderboard.csv` down to 5 models using your monthly budget, expected load, a latency proxy and OpenRouter availability. It writes `model_shortlist.csv` (the 5 picks first, then every other model with the reason it was dropped). Tune the assumptions at the top of the script (or use `--budget-inr` and `--queries-per-day`), then copy the 5 OpenRouter slugs into `MODELS` in `config.py`.

Shortlist costs are estimates from list prices and assumed token counts. Treat them as a first filter and use the measured `$ / 1k queries` from step 3 for the final budget.

## Quick start

```bash
python 01_prepare_db.py
python 02_build_golden.py
python 03_run_eval.py --limit 3    # smoke test
python 03_run_eval.py              # full run
```

Scoring is execution match: the model's SQL and the reference SQL are both run on the DB and the returned rows are compared (column names are ignored; row order only matters for questions marked `ordered`). Weights, thresholds and the delay between calls are in `config.py`.
