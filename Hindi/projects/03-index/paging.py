"""An offline SQLite lab for a newest-first order feed."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import NamedTuple


def migrate(db, target):
    """Each numbered file and its version marker commit together. One migration runner."""
    if db.in_transaction:
        raise RuntimeError("finish pending work before migrating")
    current = db.execute("PRAGMA user_version").fetchone()[0]
    if not current <= target <= 2:
        raise ValueError("unsupported target or downgrade")
    directory = Path(__file__).with_name("migrations")
    for version in range(current + 1, target + 1):
        file, = directory.glob(f"{version:03}-*.sql")
        sql = file.read_text(encoding="utf-8")
        with db:
            db.executescript(f"BEGIN IMMEDIATE;\n{sql}\nPRAGMA user_version={version};\nCOMMIT;")


def seed(db):
    with db:
        # All four tenants have timestamp ties. The amounts are integer paise.
        db.executemany("INSERT INTO orders VALUES(?,?,?,?,?)", (
            (i, "ABCD"[i % 4], "DONE" if i % 5 == 0 else "OPEN",
             1_700_000_000 + i // 20, 100 + i % 700) for i in range(1, 12_001)))


class Cursor(NamedTuple):
    tenant: str
    state: str
    created_at: int
    order_id: int


def query(tenant, state="OPEN", after=None, size=5):
    if not isinstance(tenant, str) or not tenant or state not in ("OPEN", "DONE"):
        raise ValueError("missing tenant or unsupported state")
    if type(size) is not int or not 1 <= size <= 100:
        raise ValueError("size must be an integer from 1 to 100")
    sql = "SELECT id, created_at, amount_paise FROM orders WHERE tenant=? AND state=?"
    params = [tenant, state]
    if after is not None:
        if not isinstance(after, Cursor) or after[:2] != (tenant, state):
            raise ValueError("cursor must belong to the same tenant and filter")
        if type(after.created_at) is not int or type(after.order_id) is not int:
            raise ValueError("cursor keys must be integers")
        sql += " AND (created_at, id) < (?, ?)"
        params.extend(after[2:])
    sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
    params.append(size + 1)  # Look ahead one row to detect the final page.
    return sql, params


def page(db, tenant, state="OPEN", after=None, size=5):
    rows = db.execute(*query(tenant, state, after, size)).fetchall()
    if len(rows) <= size:
        return rows, None
    end_id, end_time, _ = rows[size - 1]
    return rows[:size], Cursor(tenant, state, end_time, end_id)


def plan(db):
    sql, params = query("A")
    return [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + sql, params)]


def check(db, old_first, cursor):
    migrate(db, 2)
    assert db.execute("PRAGMA user_version").fetchone() == (2,)
    assert page(db, "A") == (old_first, cursor)
    assert page(db, "absent") == ([], None)
    for options in (dict(size=0), dict(size=101), dict(size=True), dict(state="X"),
                    dict(after=cursor._replace(tenant="B")), dict(state="DONE", after=cursor)):
        try:
            page(db, "A", **options)
        except ValueError:
            continue
        raise AssertionError("invalid query accepted")

    expected = db.execute("""SELECT id,created_at,amount_paise FROM orders
        WHERE tenant='A' AND state='OPEN' ORDER BY created_at DESC,id DESC""").fetchall()
    actual, token = [], None
    while True:
        rows, token = page(db, "A", after=token, size=17)
        actual.extend(rows)
        if token is None:
            break
        assert len(actual) <= len(expected)
    assert actual == expected
    assert len({row[0] for row in actual}) == len(actual)
    assert len(actual) == 2400

    # A newer insert would shift an offset. A deleted anchor still leaves a usable cursor.
    with db:
        db.execute("INSERT INTO orders VALUES(12001,'A','OPEN',1800000000,1250)")
    assert page(db, "A")[0][0][0] == 12001
    assert page(db, "A", after=cursor)[0] == expected[5:10]
    with db:
        db.execute("DELETE FROM orders WHERE id=?", (cursor.order_id,))
    assert page(db, "A", after=cursor)[0] == expected[5:10]
    print("PASS  migrations, scoped cursors, 2400 rows, timestamp ties, insert and delete")


def run(db, testing):
    migrate(db, 1)
    seed(db)
    before = plan(db)
    first, token = page(db, "A")
    migrate(db, 2)
    print("Before index", before)
    print("After index ", plan(db))
    second, _ = page(db, "A", after=token)
    print("Page 1 IDs", [row[0] for row in first])
    print("After", token)
    print("Page 2 IDs", [row[0] for row in second])
    if testing:
        check(db, first, token)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--demo", action="store_true")
    modes.add_argument("--test", action="store_true")
    args = parser.parse_args()
    with closing(sqlite3.connect(":memory:", cached_statements=0)) as conn:
        run(conn, args.test)
