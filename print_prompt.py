"""Print the exact system prompt sent to every model, so you can paste it into an online token counter
(e.g. https://platform.openai.com/tokenizer) and estimate input tokens per query.

    python print_prompt.py            # system prompt only
    python print_prompt.py Q36        # system prompt + that golden question = one full query's input
"""
import importlib
import json
import sys

from config import GOLDEN_PATH

SYSTEM_PROMPT = importlib.import_module("03_run_eval").SYSTEM_PROMPT  # file name starts with a digit, so no plain import

text = SYSTEM_PROMPT
if len(sys.argv) > 1:
    golden = {g["id"]: g for g in json.loads(GOLDEN_PATH.read_text())}
    text += "\n\n" + golden[sys.argv[1].upper()]["question"]

print(text)
print("\n" + "-" * 60)
print(f"{len(text)} characters  ->  roughly {len(text) // 4} tokens (rule of thumb: 1 token ~ 4 characters)", file=sys.stderr)
