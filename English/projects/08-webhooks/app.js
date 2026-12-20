'use strict';
const assert = require('node:assert/strict');

// A receiver can apply a change and lose its reply. Remember the event ID
// with the effect to make that ambiguous outcome safe to retry.
class Recipient {
  constructor(outcomes = []) {
    this.outcomes = [...outcomes];
    this.applied = new Map();
    this.totalCents = 0;
  }

  receive(event) {
    if (this.applied.has(event.id)) {
      return this.applied.get(event.id) === event.cents ? 200 : 409;
    }
    const outcome = this.outcomes.shift() ?? 200;
    if (outcome === 200 || outcome === 'lost-reply') {
      this.applied.set(event.id, event.cents);
      this.totalCents += event.cents;
    }
    return outcome;
  }
}

class Dispatcher {
  constructor(recipients, maxAttempts = 3) {
    this.recipients = recipients;
    if (!Number.isInteger(maxAttempts) || maxAttempts < 1 || maxAttempts > 10) {
      throw new Error('Invalid attempt limit');
    }
    this.maxAttempts = maxAttempts;
    this.jobs = new Map();
    this.history = [];
    this.now = 0;
  }

  enqueue(target, id, cents) {
    if (!this.recipients.has(target)) throw new Error('Unknown target');
    if (typeof id !== 'string' || !/^[a-z0-9-]{1,40}$/.test(id)) throw new Error('Invalid ID');
    if (!Number.isSafeInteger(cents) || cents <= 0) throw new Error('Invalid cents');
    const key = JSON.stringify([target, id]);
    const existing = this.jobs.get(key);
    if (existing) {
      if (existing.event.cents !== cents) throw new Error('Key reused with different payload');
      return existing;
    }
    const job = {
      target, event: Object.freeze({ id, cents }),
      attempts: 0, due: this.now, state: 'ready'
    };
    this.jobs.set(key, job);
    return job;
  }

  next() {
    const ready = [...this.jobs.values()].filter(job => job.state === 'ready');
    ready.sort((a, b) => a.due - b.due);
    if (!ready.length) return false;
    const job = ready[0];
    this.now = Math.max(this.now, job.due);
    job.attempts++;
    const status = this.recipients.get(job.target).receive(job.event);
    const temporary = status === 'lost-reply' || status === 429 ||
      (status >= 500 && status < 600);
    if (status === 200) {
      job.state = 'sent';
    } else if (temporary && job.attempts < this.maxAttempts) {
      job.due = this.now + Math.min(30, 2 ** (job.attempts - 1));
    } else {
      job.state = 'dead';
    }
    job.lastStatus = status;
    this.history.push({
      time: this.now, target: job.target, id: job.event.id,
      attempt: job.attempts, status, state: job.state
    });
    return true;
  }

  run() {
    while (this.next()) { /* Advance logical time to the next due attempt. */ }
  }

  redrive(target, id) {
    const job = this.jobs.get(JSON.stringify([target, id]));
    if (job?.state !== 'dead') throw new Error('Only dead letters may be retried');
    job.attempts = 0;
    job.state = 'ready';
    job.due = this.now;
  }
}

function scenario() {
  const receivers = new Map([
    ['ledger', new Recipient(['lost-reply'])],
    ['report', new Recipient([503, 429, 503])],
    ['archive', new Recipient([400])]
  ]);
  const queue = new Dispatcher(receivers);
  for (const target of receivers.keys()) queue.enqueue(target, 'invoice-42', 12500);
  queue.run();
  return { queue, receivers };
}

function demo() {
  const { queue, receivers } = scenario();
  for (const line of queue.history) {
    console.log('t=' + line.time, line.target, 'attempt', line.attempt, line.status, line.state);
  }
  console.log('Ledger cents', receivers.get('ledger').totalCents);
  console.log('Dead letters', [...queue.jobs.values()].filter(j => j.state === 'dead').length);
  queue.redrive('report', 'invoice-42');
  queue.run();
  console.log('Recovered report cents', receivers.get('report').totalCents);
}

function test() {
  const { queue, receivers } = scenario();
  const times = name => queue.history.filter(h => h.target === name).map(h => h.time);
  assert.deepEqual(times('report'), [0, 1, 3]);
  assert.deepEqual(times('ledger'), [0, 1]);
  assert.equal(receivers.get('ledger').totalCents, 12500);
  assert.deepEqual(times('archive'), [0]);
  assert.equal(queue.enqueue('archive', 'invoice-42', 12500).state, 'dead');
  assert.equal(queue.enqueue('ledger', 'invoice-42', 12500).state, 'sent');
  assert.throws(() => queue.enqueue('ledger', 'invoice-42', 1), /different payload/);
  assert.throws(() => queue.enqueue('ledger', 'new', -10), /Invalid cents/);
  assert.throws(() => queue.enqueue('missing', 'new', 10), /Unknown target/);
  assert.throws(() => queue.redrive('ledger', 'invoice-42'), /Only dead/);
  queue.redrive('report', 'invoice-42');
  queue.run();
  assert.equal(receivers.get('report').totalCents, 12500);
  assert.equal(queue.history.at(-1).state, 'sent');
  console.log('PASS webhooks');
}

const mode = process.argv[2] || '--demo';
if (mode === '--demo') demo();
else if (mode === '--test') test();
else throw new Error('Use --demo or --test');
