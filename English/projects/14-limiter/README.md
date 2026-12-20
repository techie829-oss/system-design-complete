# 14 · Token bucket simulator

**Lesson 15** · Protect a shared API from sudden bursts while giving each tenant its own quota. Use a virtual clock to reproduce the same arrivals without sleeping or calling a real service.

## Run and verify

Open this folder in a terminal with Python 3.10 or later. Only the standard library is required.

```sh
python3 app.py --demo
python3 app.py --csv traffic.csv
python3 app.py --test
```

Both runs finish with `bakery accepted=2 rejected=1` and `clinic accepted=5 rejected=4`. The tests report `OK`. Status 200 means admission and 429 means rejection. These codes describe simulated decisions.

## Trace the first burst

Each row in `traffic.csv` contains an arrival time in milliseconds, a tenant and a positive integer token cost. Times must never move backward for a given tenant. Copy this file before editing so the original tests remain reproducible.

The clinic begins with four tokens and refills at four per second. Two requests costing two each empty it at time zero. The next request needs one token and must wait 250 ms. At 125 ms, half a token is available. A rejected attempt keeps it. The bakery has a separate capacity of two and earns one token per second.

The implementation stores thousandths of a token as integers. It rounds retry delay upward and caps idle credit. Another request can consume that credit before a retry arrives. An unknown tenant or impossible cost produces a validation error. A distributed service needs atomic shared updates or explicit quota allocation across instances. This one-process simulator resets when it exits.

## Practice

1. Create a new CSV with arrivals at 0, 249 and 250 ms costing 4, 1 and 1 for the clinic. Expect 200, 429 and 200.
2. Add a tenant with capacity 1 and refill 3. Confirm a second simultaneous request must wait 334 ms.
3. Add a summary by tenant showing tokens admitted. Verify the clinic consumes 11 tokens in the original trace.
