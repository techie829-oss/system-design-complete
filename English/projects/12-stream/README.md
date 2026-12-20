# Repair late sales totals

A Pune shop sends receipts out of order as connectivity returns. Group revenue by purchase time, publish an initial total promptly and allow a short correction period. Replaying the same receipt should never add money twice.

## Run the stream

Use Python 3.10 or newer and a terminal in this folder. The code uses standard libraries and keeps all records in memory. It needs no network connection.

```sh
python3 app.py --demo
python3 app.py --test
```

Watch the first window change from `(1, 20000)` to `(2, 23500)`. These pairs contain the revision number and total paise. The second window ends at 10,000 paise. Only F appears in manual review. Five tests should finish with `OK`.

## Trace the rules

`Receipt` holds a shop, sale ID, event minute and positive integer amount in paise. The identity is the shop and sale ID together. An exact replay is ignored. Reusing an identity with altered data raises an error.

A five-minute window includes its first minute and excludes its end. The single input advances its watermark to the greatest observed minute minus one, unless a trusted progress signal has already gone further. A watermark of 5 publishes minutes 0 through 4. Receipt D arrives for minute 3 while the watermark is still 5. It revises that window. At watermark 7 the two-minute correction period ends and working state is discarded. Later arrivals for that window enter manual review.

Consumers should replace a shop-window total with the latest revision. Adding revisions would inflate revenue.

## Production boundaries and exercises

The demo retains all receipt IDs and published totals. Real deployments need durable checkpoints, bounded replay history and protection against clocks far in the future.

1. Set grace to zero. Confirm D and F both require review and duplicate D appears only once.
2. Change the window size to ten. Predict the new total after the final progress signal, then verify 34,400 paise.
3. Support two input partitions. With latest times 18 and 12 and a one-minute allowance, the shared watermark should reach 11. Explain how a quiet input affects progress.
