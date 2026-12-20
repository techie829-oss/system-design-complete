# Price-time order matching

Build a paper order book for one fictional instrument. Find out why S2 trades before the older S1, then explain why S3 receives only part of an incoming order. No money, external accounts or market connections are involved.

## Run locally

Open a terminal in this folder with a Java 17 or newer JDK that supports source-file execution. Each command starts with fresh data.

```sh
java Main.java --demo
java Main.java --test
```

The first two fills each trade 3 units at 103, with S2 before S3. Cancelling S3 removes 1 remaining unit. Repeating the cancellation removes 0. The final line is `Best bid 104, best ask 105`. Tests print `PASS 15 checks`.

## Trace the design

Book.submit accepts a unique ID, side, positive integer limit in ticks and positive whole quantity. A buy limit is the highest acceptable price. A sell limit is the lowest. A TreeMap places the highest bid and lowest ask first on their respective sides. Each level uses LinkedHashMap to preserve arrival order. One monitor serializes commands.

A matching order trades at the resting maker’s price. The quantity is the smaller remaining amount. Each Fill records maker, taker, price and quantity. A remainder joins its own price level. Book.cancel removes only unmatched units. A separate set rejects reused IDs, including after cancellation. Invalid inputs leave the book unchanged.

## Limits and practice

This simulation has no persistence, fees, balances, user permissions or market rules beyond simple limit orders. Its ID history grows in memory. Rebuilding after a crash would require a durable command log with deterministic ordering.

1. Submit a buy for 9 units at 105 against the initial book. Expect 3 from S2, 4 from S3 and 2 from S1.
2. Add an immediate-or-cancel option. A buy at 102 against the seed must leave zero resting units.
3. Add a depth report. On the seed, group the asks into 7 units at 103 and 5 at 105. Verify the report changes after cancellation.
