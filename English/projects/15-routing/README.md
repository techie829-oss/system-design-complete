# 15 · Routing with traffic and closures

**Lesson 80** · Find the fastest route across a small fictional city. Compare a quiet morning, a congested road and a closure without contacting a map service.

## Run and verify

Use Python 3.10 or later in this folder. All dependencies come with Python.

```sh
python3 app.py --demo
python3 app.py --test
python3 app.py --route Station Hospital --delay R2 5
python3 app.py --route Station Hospital --close R4 --delay R2 8
```

The demo first selects Market in 7 minutes, then Lake in 9 and Bypass in 12. With all hospital approaches closed, it prints `No open route`. The tests report `OK`.

## Trace the route

In `roads.json`, each record holds a unique road ID, a start, a destination and positive minutes. Roads are directional. Names are case sensitive. Repeat `--close` for multiple closures. Each `--delay` adds whole minutes to one road for this query. A repeated delay for the same road replaces the earlier value.

Dijkstra’s algorithm keeps the cheapest known time to each place. A priority queue returns the next cheapest candidate. Closed roads are skipped. A quicker arrival replaces the previous cost and parent road. Once the destination is removed from the queue with its best time, following parent links reconstructs the itinerary.

Unknown locations, invalid roads and negative delays fail validation. A known destination with no open path returns a separate result. Each calculation uses one traffic snapshot. A real navigation service must handle changing conditions during a trip, vehicle restrictions and turn costs. These times are purely illustrative.

## Practice

1. Reverse the trip. Hospital to Station takes 15 minutes via R9. Close R9 and verify the return journey becomes impossible.
2. Add a parallel road R10 from Station to Hospital taking 6 minutes. Confirm the new winner and close R10 to restore 7 minutes. Use a copy to preserve the original tests.
3. Run a new search from Market after closing R2. Verify the remaining route via Lake takes 7 minutes.
