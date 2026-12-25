"""Step 2: validate every reference SQL against the DB and save question + reference SQL to golden.json.
Entries that error out or return nothing are rejected: a golden query must be trustworthy.

We deliberately do NOT store the expected rows. 03_run_eval.py runs the reference SQL fresh against the
current DB each time, so if your data changes the golden answers can never go stale.
Re-run this script after changing data to confirm every reference query still returns something.

    python 02_build_golden.py
"""
import json
import sys

from rich.console import Console
from rich.table import Table

from config import GOLDEN_PATH
from golden_questions import GOLDEN
from sql_utils import connect_readonly, run_query

console = Console()


def main():
    conn = connect_readonly()
    table = Table(title="Golden dataset verification")
    for col in ["ID", "Level", "Rows", "Status", "Question"]:
        table.add_column(col, overflow="fold")

    verified, rejected = [], 0
    for item in GOLDEN:
        try:
            rows = run_query(conn, item["sql"])
            if not rows or all(v is None for v in rows[0]):
                raise ValueError("empty result")
            verified.append(item)
            rows_n, status = len(rows), "[green]ok"
        except Exception as e:
            rejected += 1
            rows_n, status = 0, f"[red]REJECTED: {e}"
        table.add_row(item["id"], item["difficulty"], str(rows_n), status, item["question"][:80])

    console.print(table)
    GOLDEN_PATH.write_text(json.dumps(verified, indent=2))
    by_level = {lvl: sum(1 for v in verified if v["difficulty"] == lvl) for lvl in ["easy", "medium", "hard"]}
    console.print(f"\nSaved {len(verified)} verified questions to {GOLDEN_PATH.name}  {by_level}  |  rejected: {rejected}")
    sys.exit(1 if rejected else 0)


if __name__ == "__main__":
    main()
