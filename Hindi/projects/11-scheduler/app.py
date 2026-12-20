"""SQLite jobs with a simulated clock. Lease deadlines are exclusive."""
import argparse
import sqlite3
import unittest
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

LIMIT = 3


def connect(path):
    db = sqlite3.connect(path, timeout=3)
    db.execute("""CREATE TABLE IF NOT EXISTS jobs(
        job TEXT PRIMARY KEY, due INTEGER, ready INTEGER, state TEXT,
        owner TEXT, deadline INTEGER, generation INTEGER DEFAULT 0, result TEXT)""")
    db.execute("CREATE INDEX IF NOT EXISTS waiting ON jobs(state, ready)")
    return db


def timestamp(value):
    if type(value) is not int or value < 0:
        raise ValueError("expected nonnegative integer seconds")
    return value


def submit(db, job, due):
    timestamp(due)
    if not isinstance(job, str) or not job.strip():
        raise ValueError("missing job ID")
    with db:
        db.execute("""INSERT INTO jobs(job,due,ready,state) VALUES (?,?,?,'ready')
                      ON CONFLICT(job) DO NOTHING""", (job, due, due))
        if db.execute("SELECT due FROM jobs WHERE job=?", (job,)).fetchone()[0] != due:
            raise ValueError("same ID submitted with a different due time")


@dataclass(frozen=True)
class Lease:
    job: str
    owner: str
    generation: int
    deadline: int


def claim(db, owner, now, ttl=10):
    timestamp(now)
    if not isinstance(owner, str) or not owner.strip() or timestamp(ttl) == 0:
        raise ValueError("expected worker name and positive lease duration")
    with db:
        # Serialize expiry handling, selection and grant across connections.
        db.execute("BEGIN IMMEDIATE")
        db.execute("""UPDATE jobs SET state=CASE WHEN generation>=? THEN 'dead'
                      ELSE 'ready' END, ready=deadline, owner=NULL, deadline=NULL
                      WHERE state='running' AND deadline<=?""", (LIMIT, now))
        row = db.execute("""SELECT job,generation FROM jobs WHERE state='ready'
                         AND ready<=? ORDER BY ready,job LIMIT 1""", (now,)).fetchone()
        if not row:
            return None
        job, old = row
        db.execute("""UPDATE jobs SET state='running',owner=?,generation=?,
                      deadline=? WHERE job=?""", (owner, old + 1, now + ttl, job))
        return Lease(job, owner, old + 1, now + ttl)


def finish(db, lease, now, result=None):
    """A missing result is an explicit failure. Only a current lease may publish."""
    timestamp(now)
    if result is not None and (not isinstance(result, str) or not result.strip()):
        raise ValueError("result must be a nonempty string")
    state = "done" if result is not None else ("dead" if lease.generation >= LIMIT else "ready")
    retry_at = now + 2 ** lease.generation if state == "ready" else now
    with db:
        updated = db.execute("""UPDATE jobs SET state=?,ready=?,result=?,owner=NULL,
                     deadline=NULL WHERE job=? AND owner=? AND generation=?
                     AND state='running' AND deadline>?""",
                     (state, retry_at, result, lease.job, lease.owner, lease.generation, now))
        return updated.rowcount == 1


def status(db, job):
    return db.execute("SELECT state,generation,result FROM jobs WHERE job=?", (job,)).fetchone()


def demo():
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "reports.db"
        with closing(connect(path)) as db:
            submit(db, "sales-june", 100)
            original = claim(db, "worker-A", 100)
            print("before restart", original)
        with closing(connect(path)) as db:
            replacement = claim(db, "worker-B", 110)
            print("after expiry", replacement)
            print("stale write accepted", finish(db, original, 111, "stale.csv"))
            finish(db, replacement, 112)  # transient failure
            print("before retry", claim(db, "worker-C", 115))
            last = claim(db, "worker-C", 116)
            finish(db, last, 117, "verified.csv")
            print("result", status(db, "sales-june"))


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "test.db"
        self.db, self.other = connect(path), connect(path)
        self.addCleanup(self.db.close)
        self.addCleanup(self.other.close)
        submit(self.db, "A", 1)

    def test_replay(self):
        submit(self.other, "A", 1)
        self.assertIsNone(claim(self.db, "W", 0))
        self.assertEqual(claim(self.db, "W", 1).generation, 1)
        self.assertIsNone(claim(self.other, "X", 1))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            submit(self.db, "A", 2)
        with self.assertRaises(ValueError):
            claim(self.db, "W", 1, 0)
        with self.assertRaises(ValueError):
            submit(self.db, "B", -1)

    def test_fencing_with_same_owner(self):
        first = claim(self.db, "W", 1)
        self.assertFalse(finish(self.db, first, 11, "late"))
        second = claim(self.other, "W", 11)
        self.assertFalse(finish(self.db, first, 12, "stale"))
        self.assertTrue(finish(self.other, second, 12, "current"))
        self.assertFalse(finish(self.db, second, 13, "duplicate"))
        self.assertEqual(status(self.db, "A"), ("done", 2, "current"))

    def test_backoff(self):
        for t in (1, 3, 7):
            lease = claim(self.db, "W", t)
            self.assertTrue(finish(self.db, lease, t))
            self.assertIsNone(claim(self.other, "X", t + 1))
        self.assertEqual(status(self.db, "A"), ("dead", 3, None))

    def test_repeated_crashes(self):
        for t in (1, 11, 21):
            self.assertIsNotNone(claim(self.db, "W", t))
        self.assertIsNone(claim(self.other, "X", 31))
        self.assertEqual(status(self.db, "A")[0], "dead")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--demo", action="store_true")
    action.add_argument("--test", action="store_true")
    if parser.parse_args().demo:
        demo()
    else:
        unittest.main(argv=["app.py"])
