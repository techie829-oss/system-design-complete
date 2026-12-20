# A retry-safe wallet API

Asha sends ₹250 to Kabir. The phone loses the response. This lab shows how an application can retry and still book one transfer.

## Run locally

Open this folder in a terminal. Use Python 3.10+ with its standard SQLite module. Both commands create a temporary database. The automated check also starts a temporary loopback HTTP server.

```sh
python3 app.py --demo
python3 app.py --test
```

The demo starts with 70,000 and 12,000 paise. Expect 201 for the transfer, 200 for the replay and 409 for a changed amount under the same key. Final balances are 45,000 and 37,000. Check that the two ledger entries sum to zero and tests print PASS.

## Try the API

```sh
python3 app.py --serve
```

Keep that terminal open. In another terminal with curl, run these requests. Repeat the POST to check replay.

```sh
curl -i http://127.0.0.1:8080/health
curl -i -H 'Content-Type: application/json' -d '{"key":"demo250","sender":"asha","recipient":"kabir","amount_paise":25000}' http://127.0.0.1:8080/transfers
```

Use Ctrl+C to stop. The live server retains wallet.db. HOST, PORT and DB_PATH override defaults. Use only a private lab network. This training server trusts the supplied sender and lacks authentication and TLS.

## Follow the decision

Read schema.sql beside transfer() in app.py. BEGIN IMMEDIATE takes the SQLite writer lock before checking the unique sender and request key. An unchanged retry returns its recorded outcome. Positive integer paise prevent rounding errors. A successful transaction commits the request, two signed entries and balance updates together. A 422 decline remains recorded even after funds arrive. On a timeout or 503, retry with the same input and key. One writer limits throughput.

## Extend it

1. Add a reconciliation query. Each balance must equal its opening value plus signed entries.
2. Inject an exception after the debit. Verify that neither entry nor the request survives rollback.
3. Race two different ₹500 debits against a fresh Asha account. Exactly one must succeed, leaving ₹200.
