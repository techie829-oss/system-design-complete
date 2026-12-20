# Four buyers, one seat

Can an old confirmation sell a replacement hold belonging to the same customer? Use two seat records, four independent database connections and a controlled clock to test the race without sleeping.

## Run locally

Use Python 3.10+ with the standard SQLite module. Open this folder in a terminal. The database lives in a temporary directory and disappears at the end of each run.

```sh
python3 seats.py --demo
python3 seats.py --test
```

Expect one winner for A12. The name may change across runs. The first hold ends at second 115. A replacement lasts through the interval starting at 115 and ending just before 130. Look for REJECTED, SOLD and REPLAY in order. The test also verifies an expired replacement cannot be cleared by its predecessor and finishes with PASS.

## Trace the contract

In seats.py, claim(seat, owner, ttl) returns a Hold or None. Valid lifetimes are 1 to 300 whole seconds. FREE seats and expired holds can be claimed. Each transition advances a version. confirm(hold) checks seat, owner, version, HELD state and an unexpired database record. The version acts as a fence against delayed work. A unique ticket and the SOLD state commit together. Retrying the winning confirmation returns REPLAY. expire(hold) releases only its matching expired version.

BEGIN IMMEDIATE serializes writers across this SQLite database. Read the service clock after acquiring that lock. A real deployment needs a trusted time source, authenticated users and a plan for delayed payments. This example has no payment processor. It handles confirmation retries, while a lost claim response needs a separate request-key mechanism.

## Extend it

1. Claim A12 and A13 as one group. Pre-sell A13 and prove that failure leaves A12 untouched.
2. Introduce a unique request key for claim retries. An identical request should return the original deadline without extending it.
3. Race expiry against confirmation at the exact deadline. Verify that no ticket can be issued for the expired version.
