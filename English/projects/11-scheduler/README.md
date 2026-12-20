# Durable report jobs

A sales report worker stops responding while it holds a job. Give another worker a chance to finish without letting the original worker overwrite the result when it returns. A lease grants temporary ownership. A generation number identifies the current attempt.

## Run locally

Use Python 3.10 or newer with the standard SQLite module. Open a terminal in this folder. Both commands use temporary databases that disappear on exit. No network or extra packages are needed.

```sh
python3 app.py --demo
python3 app.py --test
```

Look for `stale write accepted False`, `before retry None` and `result ('done', 3, 'verified.csv')`. All five tests should pass. The result is a stored filename only.

## Follow the contract

Each job row holds an immutable ID and due time plus a mutable ready time, state, worker, deadline, generation and result. Repeating `submit` with the same ID and due time is safe. Changing the due time under that ID raises an error.

`claim` uses a SQLite write transaction to recover expired attempts and select one ready job. The demo closes and reopens the database to simulate a restart. At second 110 the old ten-second lease expires. The new worker gets generation 2. The conditional update inside `finish` rejects an expired or superseded lease, even when the same worker name is reused. This is fencing.

Calling `finish` without a result signals failure. Generation 2 waits four seconds before another worker can claim it. A third unsuccessful attempt leaves a dead job for investigation.

## Limits and exercises

A simulated clock keeps the test repeatable. Production workers need a trusted clock, monitoring and explicit protection for external effects. SQLite serializes writers. A database update cannot prevent a duplicate email.

1. Add lease renewal. Prove only the current unexpired owner can extend a deadline.
2. Submit jobs A and B at the same second. Verify alphabetical tie-breaking and exclusive assignment from separate connections.
3. Add an audit table. Record each accepted transition in the same transaction and prove a stale result creates no success entry.
