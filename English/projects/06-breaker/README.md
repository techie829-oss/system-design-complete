# Circuit breaker and bulkheads

When courier lookups stall, students should still find books. Advance a simulated clock to see how an isolated capacity limit and a circuit breaker protect different parts of this system. No real waiting or network access is involved.

## Run locally

Use a Java 17 or newer JDK with source-file execution. Open a terminal in this folder.

```sh
java Main.java --demo
java Main.java --test
```

At 0 ms both courier slots are occupied, so the third call returns BUSY. One error at 30 ms and one timeout at 100 ms open the circuit. Search succeeds using a separate pool. The next courier request returns SHORT_CIRCUIT. At 600 ms one probe enters HALF_OPEN. At 640 ms its success returns the circuit to CLOSED. Tests print `PASS 14 checks`.

## Trace the design

Breaker takes a capacity, consecutive failure threshold, timeout and cooldown. Each instance has its own fake clock. Call start with a positive duration and a success flag. A returned Call initially reports RUNNING or immediate rejection. Call advance to finish operations in due-time order. Ties use arrival order. Finishing exactly on the deadline is allowed.

A full pool rejects excess demand without counting a dependency failure. While open, the breaker skips calls until the cooldown ends. One probe then decides recovery. A failed probe starts another cooldown. An epoch number prevents old completions from resetting the latest circuit state.

## Limits and practice

The simulator assumes timeout cancellation frees a slot immediately. Real network clients may keep working. Track outstanding resources until released and enforce deadlines downstream. Real multi-threaded state changes require synchronization.

1. Set the threshold to 3. Confirm the initial two failures leave the circuit closed.
2. Make the probe take 101 ms. Verify reopening at 700 ms and refusal until 1200 ms.
3. Add counters for BUSY, SHORT_CIRCUIT and TIMEOUT. The original demo should produce counts of 1, 2 and 1 respectively.
