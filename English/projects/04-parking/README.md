# Parking lot and tariff policies

A second exit request for an old ticket arrives after another driver takes the same bay. Can the second request accidentally release it? Run the scenario, follow the IDs, then change a rate without touching the state transitions.

## Run locally

Use a Java 17 or newer JDK with source-file execution. Open a terminal in this folder. Everything runs in memory with no downloads or network access.

```sh
java Main.java --demo
java Main.java --test
```

The car gets C01 and the bike gets B01. After 61 minutes the car owes 6000 paise and ticket 1 closes. The replay returns that receipt while ticket 3 remains active. A 500-minute bike stay hits the 7500-paise cap. Tests print `PASS 14 checks`.

## Trace the design

Each Bay has one vehicle kind. The synchronized Lot.enter method selects the first compatible free bay and creates an immutable Ticket. Indexes by plate, bay and ticket ID describe active stays. A separate receipt map stores closed tickets. Enter and exit times are whole minutes on the same nondecreasing clock. Invalid entries, full capacity and backwards transitions are rejected.

PricePolicy is the Strategy interface. Hourly charges 3000 paise per started car hour and 1000 for a bike. A zero-minute stay costs zero. Capped wraps that policy and limits the total per stay. Lot.exit calculates and checks the price before freeing the bay. A repeated exit returns the original receipt.

## Limits and practice

One monitor serializes changes inside a single process. Restarting loses the data. Real gates need durable transactions, payment reconciliation and a receipt retention policy. The layout favors simple inspection over fast searches.

1. Add a 10-minute grace period. Verify zero at minute 10 and one billable hour at minute 11.
2. Add an electric-car bay. Check that an ordinary car cannot take the reserved space while all ordinary bays are full.
3. Run two threads against the last car bay. Assert exactly one successful entry and one capacity error after both finish.
