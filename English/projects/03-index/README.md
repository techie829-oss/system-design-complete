# Make the second page cheap

Investigate how a composite index serves a tenant’s newest open orders. Compare SQLite’s execution plans before and after a migration, then verify that tied timestamps do not hide rows.

## Run locally

Use Python 3.10+ with its standard SQLite module. Open this folder in a terminal. The program builds an in-memory database of 12,000 orders on each run.

```sh
python3 paging.py --demo
python3 paging.py --test
```

Look for a table scan and a temporary sort before the index. Afterward, expect a search using orders_by_scope. Plan wording and optimizer choices can vary with SQLite versions. Page 1 ends at order 11976. Page 2 starts at 11972 with the same timestamp. The automated checks must cover all 2,400 open orders for tenant A exactly once and print PASS.

## Read the design

In migrations, file 001 creates orders. File 002 indexes tenant, state, descending creation time and descending ID. Each script commits its change and PRAGMA user_version together. A repeated migration to the current version does nothing. Use one migration runner.

In paging.py, page() accepts a tenant, state, optional cursor and size from 1 to 100. It fetches one extra row to detect another page. The cursor stores both filters and the last returned time and ID. A strict tuple comparison seeks past that boundary, even if the last row has since been deleted.

This index consumes storage and adds write work. Readers see changes between pages. Stable sort keys help pagination, while a reproducible report requires a snapshot. A production API should authorize the tenant and protect cursor integrity independently.

## Extend it

1. Add a covering index including amount_paise. Inspect the plan and compare index size against the existing design.
2. Add reverse navigation. From page 2, reconstruct page 1 in its original order.
3. Switch a DONE order to OPEN between pages. Show when a refresh is needed to see the new match.
