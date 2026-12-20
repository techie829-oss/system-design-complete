"""A local transfer API using integer paise. There is no authentication in this lab."""
import argparse
import json
import os
import re
import sqlite3
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


@contextmanager
def connect(path):
    with closing(sqlite3.connect(path, timeout=5)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        with db:  # Commit on normal exit, roll back on exceptions.
            yield db


def initialize(path):
    with connect(path) as db:
        db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))


def transfer(path, body):
    if not isinstance(body, dict) or set(body) != {"sender", "recipient", "key", "amount_paise"}:
        return 400, {"error": "expected sender, recipient, key and amount_paise"}
    sender, recipient, key, amount = (body[k] for k in ("sender", "recipient", "key", "amount_paise"))
    if (any(not isinstance(v, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", v)
            for v in (sender, recipient, key)) or sender == recipient
            or type(amount) is not int or not 0 < amount <= 10**12):
        return 400, {"error": "invalid account, key or amount"}

    with connect(path) as db:
        # Serialize the decision before checking the key or either balance.
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT id, recipient, amount, status FROM transfers WHERE sender=? AND request_key=?",
            (sender, key)).fetchone()
        if existing:
            tid, target, value, status = existing
            if (target, value) != (recipient, amount):
                return 409, {"error": "key already used for different input"}
            return (200 if status == "posted" else 422), {"id": tid, "status": status}

        balances = dict(db.execute("SELECT id, balance FROM accounts WHERE id IN (?, ?)",
                                   (sender, recipient)))
        if len(balances) != 2:
            return 404, {"error": "unknown account"}
        status = "posted" if balances[sender] >= amount else "declined"
        tid = db.execute(
            "INSERT INTO transfers(sender,request_key,recipient,amount,status) VALUES(?,?,?,?,?)",
            (sender, key, recipient, amount, status)).lastrowid
        if status == "posted":
            for account, delta in ((sender, -amount), (recipient, amount)):
                db.execute("INSERT INTO entries VALUES(?,?,?)", (tid, account, delta))
                db.execute("UPDATE accounts SET balance=balance+? WHERE id=?", (delta, account))
        return (201 if status == "posted" else 422), {"id": tid, "status": status}


def make_server(path, host, port):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, result):
            data = json.dumps(result).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path != "/health":
                return self.reply(404, {"error": "unknown endpoint"})
            try:
                with connect(path) as db:
                    db.execute("SELECT id FROM accounts LIMIT 1").fetchone()
                self.reply(200, {"status": "ok"})
            except sqlite3.Error:
                self.reply(503, {"error": "database unavailable"})

        def do_POST(self):
            if self.path != "/transfers":
                return self.reply(404, {"error": "unknown endpoint"})
            if self.headers.get_content_type() != "application/json":
                return self.reply(415, {"error": "expected application/json"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4096:
                    return self.reply(400, {"error": "expected 1 to 4096 bytes"})
                body = json.loads(self.rfile.read(length))
                self.reply(*transfer(path, body))
            except (ValueError, RecursionError):
                self.reply(400, {"error": "invalid JSON or length"})
            except sqlite3.Error:
                self.reply(503, {"error": "database unavailable, retry with same key"})

    return ThreadingHTTPServer((host, port), Handler)


sample = dict(key="k1", sender="asha", recipient="kabir", amount_paise=25000)


def test(path):
    with make_server(path, "127.0.0.1", 0) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            def request(body=None):
                with closing(HTTPConnection(*server.server_address, timeout=4)) as client:
                    if body is None:
                        client.request("GET", "/health")
                    else:
                        client.request("POST", "/transfers", json.dumps(body),
                                       {"Content-Type": "application/json"})
                    res = client.getresponse()
                    return res.status, json.loads(res.read())
            assert request() == (200, {"status": "ok"})
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(request, [sample] * 4))
            assert sorted(status for status, _ in results) == [200, 200, 200, 201]
            assert all(data == {"id": 1, "status": "posted"} for _, data in results)
            assert request(dict(sample, amount_paise=1))[0] == 409
            assert request(dict(sample, amount_paise=True))[0] == 400
            assert request(dict(sample, key="x", recipient="unknown"))[0] == 404
            declined = dict(sample, key="k2", amount_paise=50000)
            assert request(declined) == request(declined) == (422, {"id": 2, "status": "declined"})
        finally:
            server.shutdown()
            thread.join()
    initialize(path)  # Simulated restart must not reseed balances.
    assert transfer(path, sample)[0] == 200
    with connect(path) as db:
        assert dict(db.execute("SELECT id, balance FROM accounts")) == {"asha": 45000, "kabir": 37000}
        assert db.execute("SELECT COUNT(*), SUM(delta) FROM entries").fetchone() == (2, 0)
    print("PASS  wallet HTTP, concurrent retries, declines, restart and balanced ledger")


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("serve", "test", "demo"):
        modes.add_argument("--" + mode, action="store_true")
    args = parser.parse_args()
    if args.serve:
        path = os.getenv("DB_PATH", "wallet.db")
        initialize(path)
        with make_server(path, os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", 8080))) as server:
            print("Wallet lab listening on", server.server_address, flush=True)
            server.serve_forever()
    else:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wallet.db"
            initialize(path)
            if args.test:
                test(path)
            else:
                for payload in (sample, sample, dict(sample, amount_paise=30000)):
                    print(*transfer(path, payload))
                with connect(path) as db:
                    print("Balances in paise", dict(db.execute("SELECT id, balance FROM accounts")))
                    print("Ledger", list(db.execute("SELECT account, delta FROM entries")))


if __name__ == "__main__":
    main()
