"""Everything you might want to tweak lives here."""

from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "food_delivery.db"
GOLDEN_PATH = BASE_DIR / "golden.json"

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# ---------------------------------------------------------------------------
# The 5 shortlisted models (shortlisted from benchlm-leaderboard.csv, see model_shortlist.csv).  EDIT ME: pick yours from https://openrouter.ai/models
#   id        -> the OpenRouter slug
#   in_price  -> $ per 1M input tokens   (fallback only; OpenRouter also returns the real cost)
#   out_price -> $ per 1M output tokens
# ---------------------------------------------------------------------------
# --- REAL RUN: the 5 shortlisted models. Uncomment this block (and comment out the dry-run block below) for the final eval.
MODELS = [
    {"id": "deepseek/deepseek-v4.1-flash-1214", "name": "DeepSeek V4.1 Flash 1214", "in_price": 0.02, "out_price": 0.10},
    {"id": "minimax/minimax-m3.1-flash", "name": "MiniMax M3.1 Flash", "in_price": 0.075, "out_price": 0.30},
    {"id": "thinkingmachines/inkling-2-small", "name": "Inkling 2 Small", "in_price": 0.15, "out_price": 0.50},
    {"id": "meta/muse-ember-1.1", "name": "Muse Ember 1.1", "in_price": 0.07, "out_price": 0.35},
    {"id": "xiaomi/mimo-v2.6-pro", "name": "MiMo-V2.6-Pro", "in_price": 0.435, "out_price": 0.87},
]

# --- DRY RUN: very cheap models, only to test the pipeline end to end (a full run costs about a cent).
# MODELS = [
#     {"id": "mistralai/mistral-nemo", "name": "Mistral Nemo", "in_price": 0.029, "out_price": 0.030},
#     {"id": "meta-llama/llama-3.1-8b-instruct", "name": "Llama 3.1 8B", "in_price": 0.02, "out_price": 0.04},
#     {"id": "google/gemma-3-12b-it", "name": "Gemma 3 12B", "in_price": 0.05, "out_price": 0.15},
#     {"id": "amazon/nova-micro-v1", "name": "Nova Micro", "in_price": 0.035, "out_price": 0.14},
#     {"id": "thinkingmachines/inkling-2-mini", "name": "Inkling 2 Mini", "in_price": 0.025, "out_price": 0.099},
# ]

# ---------------------------------------------------------------------------
# What matters for YOUR product?  Weights must add up to 1.
# ---------------------------------------------------------------------------
WEIGHTS = {"accuracy": 0.50, "latency": 0.25, "cost": 0.25}

# Seconds to wait between model calls, to stay under OpenRouter's requests-per-minute limit
# (new accounts have a low per-model cap on paid models). 3s = at most 20 calls/min. 0 = no delay.
# Override per run with: python 03_run_eval.py --interval 5
CALL_INTERVAL_SEC = 0

# Optional hard requirements (None = no limit).  Can also be set via CLI flags.
MIN_ACCURACY = 70  # % of golden questions answered correctly
MAX_P95_LATENCY_SEC = None  # 8
MAX_COST_PER_1K_QUERIES = None  # in USD
