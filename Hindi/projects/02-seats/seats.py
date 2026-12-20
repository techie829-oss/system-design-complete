"""One local show. Time values are integer seconds on a controlled service clock."""
import argparse
import re
import sqlite3
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, closing
from pathlib import Path
from typing import NamedTuple


class Hold(NamedTuple):
    seat: str
    owner: str
    version: int
    expires: int


class Seats:
    def __init__(self, path, clock=lambda: int(time.time())):
        self.path, self.clock = path, clock
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS seats(
                    seat TEXT PRIMARY KEY,
                    state TEXT NOT NULL CHECK(state IN ('FREE','HELD','SOLD')),
                    owner TEXT, expires INTEGER, version INTEGER NOT NULL,
                    CHECK((state='FREE' AND owner IS NULL AND expires IS NULL)
                       OR (state='HELD' AND owner IS NOT NULL AND expires IS NOT NULL)
                       OR (state='SOLD' AND owner IS NOT NULL AND expires IS NULL))
                );
                CREATE TABLE IF NOT EXISTS tickets(
                    seat TEXT PRIMARY KEY REFERENCES seats(seat),
                    owner TEXT NOT NULL, hold_version INTEGER NOT NULL
                );
                INSERT OR IGNORE INTO seats VALUES
                    ('A12','FREE',NULL,NULL,0), ('A13','FREE',NULL,NULL,0);
            """)

    @contextmanager
    def transaction(self):
        # Each caller opens an independent connection. Read time after acquiring the lock.
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db, self.clock()

    def claim(self, seat, owner, ttl=120):
        if type(ttl) is not int or not 1 <= ttl <= 300:
            raise ValueError("TTL must be 1 to 300 whole seconds")
        if not isinstance(owner, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", owner):
            raise ValueError("Invalid owner")
        with self.transaction() as (db, now):
            changed = db.execute("""
                UPDATE seats SET state='HELD', owner=?, expires=?, version=version+1
                WHERE seat=? AND (state='FREE' OR (state='HELD' AND expires<=?))
                """, (owner, now + ttl, seat, now)).rowcount
            if not changed:
                return None
            version = db.execute("SELECT version FROM seats WHERE seat=?", (seat,)).fetchone()[0]
            return Hold(seat, owner, version, now + ttl)

    def expire(self, hold):
        with self.transaction() as (db, now):
            return db.execute("""
                UPDATE seats SET state='FREE', owner=NULL, expires=NULL, version=version+1
                WHERE seat=? AND owner=? AND version=? AND state='HELD' AND expires<=?
                """, (hold.seat, hold.owner, hold.version, now)).rowcount == 1

    def confirm(self, hold):
        with self.transaction() as (db, now):
            key = (hold.seat, hold.owner, hold.version)
            sold = db.execute("SELECT owner, hold_version FROM tickets WHERE seat=?",
                              (hold.seat,)).fetchone()
            if sold:
                return "REPLAY" if sold == key[1:] else "REJECTED"
            changed = db.execute("""
                UPDATE seats SET state='SOLD', expires=NULL, version=version+1
                WHERE seat=? AND owner=? AND version=? AND state='HELD' AND expires>?
                """, (*key, now)).rowcount
            if not changed:
                return "REJECTED"
            db.execute("INSERT INTO tickets VALUES(?,?,?)", key)
            return "SOLD"


def race(store):
    contenders = ["naina", "imran", "ravi", "lata"]
    gate = threading.Barrier(len(contenders), timeout=5)

    def compete(user):
        gate.wait()
        return store.claim("A12", user, ttl=15)

    with ThreadPoolExecutor(max_workers=len(contenders)) as pool:
        return [hold for hold in pool.map(compete, contenders) if hold]


def run(path, testing):
    now = 100
    store = Seats(path, clock=lambda: now)
    winners = race(store)
    assert len(winners) == 1
    first = winners[0]
    print("1 winner out of 4", first)
    assert store.expire(first) is False
    assert store.confirm(first._replace(owner="stranger")) == "REJECTED"
    now = 115
    assert store.confirm(first) == "REJECTED"  # Exact boundary belongs to the next claimant.
    # Use the same owner again to prove the version is essential.
    second = store.claim("A12", first.owner, ttl=15)
    assert second and second.version > first.version
    print("Replacement", second)
    stale = store.confirm(first)
    sold = store.confirm(second)
    replay = store.confirm(second)
    print("Old confirmation, new confirmation, retry", stale, sold, replay)
    assert (stale, sold, replay) == ("REJECTED", "SOLD", "REPLAY")
    assert store.claim("A12", "guest") is None
    if testing:
        for owner, ttl in [("", 10), ("x", 0), ("x", True), ("x", 301)]:
            try:
                store.claim("A13", owner, ttl)
            except ValueError:
                continue
            raise AssertionError("invalid input accepted")
        old = store.claim("A13", "dev", 5)
        now = 120
        current = store.claim("A13", "dev", 5)
        now = 125
        # Even after the replacement expires, its predecessor cannot release it.
        assert not store.expire(old)
        assert store.expire(current)
        assert not store.expire(current)
        assert Seats(path).confirm(second) == "REPLAY"
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("SELECT count(*) FROM tickets").fetchone() == (1,)
        print("PASS  concurrency, expiry, stale workers, duplicate confirmation and restart")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--demo", action="store_true")
    modes.add_argument("--test", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        run(Path(folder) / "seats.db", args.test)
