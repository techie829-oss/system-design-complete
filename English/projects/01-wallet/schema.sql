PRAGMA journal_mode = WAL;
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY NOT NULL,
    opening INTEGER NOT NULL CHECK(opening >= 0),
    balance INTEGER NOT NULL CHECK(balance >= 0)
);
CREATE TABLE IF NOT EXISTS transfers (
    id INTEGER PRIMARY KEY,
    sender TEXT NOT NULL REFERENCES accounts(id),
    request_key TEXT NOT NULL,
    recipient TEXT NOT NULL REFERENCES accounts(id),
    amount INTEGER NOT NULL CHECK(amount > 0),
    status TEXT NOT NULL CHECK(status IN ('posted', 'declined')),
    CHECK(sender != recipient),
    UNIQUE(sender, request_key)
);
CREATE TABLE IF NOT EXISTS entries (
    transfer_id INTEGER NOT NULL REFERENCES transfers(id),
    account TEXT NOT NULL REFERENCES accounts(id),
    delta INTEGER NOT NULL CHECK(delta != 0),
    PRIMARY KEY(transfer_id, account)
);
INSERT OR IGNORE INTO accounts VALUES ('asha', 70000, 70000), ('kabir', 12000, 12000);
COMMIT;
