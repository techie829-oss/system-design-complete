// Run only against the learner's own loopback wallet.
import http from 'k6/http';
import { check } from 'k6';

const mode = __ENV.MODE || 'health';
if (!['health', 'replay'].includes(mode)) throw new Error('MODE must be health or replay');
const base = 'http://127.0.0.1:18080';
const body = JSON.stringify({
  key: 'ops-load-v1', sender: 'asha', recipient: 'kabir', amount_paise: 1,
});
const params = { headers: { 'Content-Type': 'application/json' }, timeout: '3s' };

export const options = {
  scenarios: {
    steady: {
      executor: 'constant-arrival-rate',
      rate: 10,
      timeUnit: '1s',
      duration: '30s',
      preAllocatedVUs: 5,
      maxVUs: 20,
      gracefulStop: '5s',
    },
  },
  thresholds: {
    iterations: ['count>0'],
    dropped_iterations: ['count==0'],
    http_req_duration: ['p(95)<300'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
};

export function setup() {
  if (mode === 'replay') {
    const seed = http.post(base + '/transfers', body, params);
    if (![200, 201].includes(seed.status)) throw new Error('Could not seed the local replay fixture');
  }
}

export default function () {
  if (mode === 'health') {
    const r = http.get(base + '/health', { timeout: '3s' });
    check(r, { 'healthy JSON response': x => x.status === 200 && x.json('status') === 'ok' });
  } else {
    const r = http.post(base + '/transfers', body, params);
    check(r, { 'replay returned 200': x => x.status === 200 });
  }
}
