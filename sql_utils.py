"""Small helpers shared by the golden-set builder and the evaluator."""
import re
import sqlite3
import time

from config import DB_PATH


def connect_readonly() -> sqlite3.Connection:
    """Read-only connection: even a model that writes DROP TABLE can't hurt us."""
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)


def extract_sql(text: str) -> str:
    """Models love wrapping SQL in ```sql fences. Strip them."""
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    sql = match.group(1) if match else text
    return sql.strip().rstrip(";").strip()


def run_query(conn: sqlite3.Connection, sql: str, timeout_sec: float = 5.0) -> list[tuple]:
    if not re.match(r"^\s*(select|with)\b", sql, re.I):
        raise ValueError("only SELECT queries are allowed")
    deadline = time.time() + timeout_sec  # kill runaway queries (e.g. accidental cross joins)
    conn.set_progress_handler(lambda: int(time.time() > deadline), 10_000)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.set_progress_handler(None, 0)


def _norm(value):
    """Make 5 == 5.0 == '5' and round floats to 2 decimals, so formatting doesn't fail a correct answer."""
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    if isinstance(value, str):
        try:
            return round(float(value), 2)
        except ValueError:
            return value.strip().lower()
    return value


def normalise_rows(rows) -> list[list]:
    return [[_norm(v) for v in row] for row in rows]


def rows_match(actual, expected, ordered: bool) -> bool:
    """Execution accuracy: do the two queries return the same data?
    Column names are ignored. Row order only matters when the question asks for a ranking."""
    a, e = normalise_rows(actual), normalise_rows(expected)
    if not ordered:
        a, e = sorted(a, key=repr), sorted(e, key=repr)
    return a == e
