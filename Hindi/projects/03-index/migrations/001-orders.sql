CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    tenant TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('OPEN', 'DONE')),
    created_at INTEGER NOT NULL,
    amount_paise INTEGER NOT NULL CHECK(amount_paise > 0)
);
