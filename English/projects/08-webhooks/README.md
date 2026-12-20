# Deliver a webhook after a lost reply

One invoice event has three local recipients. The ledger applies it but loses the reply. The reporting service stays busy. The archive rejects the request. Observe how one dispatcher handles those outcomes without applying an invoice twice.

## Run the simulation

Open this folder in a terminal with Node.js 18 or newer. Everything runs in memory. No package install, internet access or background worker is needed.

```sh
node app.js --demo
node app.js --test
```

Watch the report attempts at simulated seconds 0, 1 and 3. The increasing delays come from exponential backoff. The final lines should read as follows.

```text
Ledger cents 12500
Dead letters 2
Recovered report cents 12500
PASS webhooks
```

## Follow an event

`enqueue(target, id, cents)` stores one job per recipient and event ID. An identical submission returns its existing state. Reusing that key with a different amount fails. Each simulated recipient also stores an ID alongside the amount applied.

A 200 finishes a job. A lost reply, 429 or server error permits another attempt up to the configured total. Other responses in this simulation move straight to the dead-letter state. After correcting a problem, `redrive(target, id)` grants a new attempt budget while preserving event identity. The history retains earlier attempts.

## Production limits and exercises

A restart loses both maps. A deployment needs durable jobs, a transactional receiver, authenticated requests, bounded timeouts and randomized retry delays. Sorting all jobs is convenient for inspecting a small queue.

1. Replace the first ledger response with 503. Verify that no money is applied until the second attempt.
2. Set the attempt limit to one. Redrive the lost ledger reply and confirm its total stays at 12,500 cents.
3. Add a retry-after hint of five seconds for 429. Confirm that a response at second 1 schedules the next attempt no earlier than second 6.
