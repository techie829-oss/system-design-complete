'use strict';
const http = require('node:http');
const { randomBytes } = require('node:crypto');
const assert = require('node:assert/strict');

const aliasPattern = /^[a-z0-9_-]{3,32}$/;
const failure = (status, message) => Object.assign(new Error(message), { status });

function createService(now = Date.now) {
  const links = new Map();

  function create(body) {
    if (!body || typeof body.url !== 'string' || body.url.length > 2048) {
      throw failure(400, 'Provide a destination URL of at most 2048 characters');
    }
    let url;
    try { url = new URL(body.url); }
    catch { throw failure(400, 'Invalid destination'); }
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password) {
      throw failure(400, 'Use HTTP or HTTPS without credentials');
    }
    const { ttlSeconds = 3600 } = body;
    if (!Number.isInteger(ttlSeconds) || ttlSeconds < 1 || ttlSeconds > 604800) {
      throw failure(400, 'TTL must be 1 to 604800 whole seconds');
    }
    let alias = body.alias;
    if (alias === undefined) {
      do { alias = randomBytes(6).toString('hex'); } while (links.has(alias));
    } else if (typeof alias !== 'string' || !aliasPattern.test(alias)) {
      throw failure(400, 'Invalid alias');
    }
    // No await between the check and the insert in this single process.
    if (links.has(alias)) throw failure(409, 'Alias reserved');
    const expiresAt = now() + ttlSeconds * 1000;
    links.set(alias, { destination: url.href, expiresAt });
    return { path: '/r/' + alias, expiresAt };
  }

  return http.createServer(async (req, res) => {
    function send(status, data, headers = {}) {
      res.writeHead(status, {
        'Content-Type': 'application/json',
        'Cache-Control': 'no-store',
        ...headers
      });
      res.end(JSON.stringify(data));
    }
    try {
      const path = req.url.split('?')[0];
      if (req.method === 'POST' && path === '/links') {
        if (req.headers['content-type']?.split(';')[0].trim() !== 'application/json') {
          throw failure(415, 'Expected application/json');
        }
        const chunks = [];
        let size = 0;
        for await (const chunk of req) {
          size += chunk.length;
          if (size > 16384) throw failure(413, 'Body too large');
          chunks.push(chunk);
        }
        let body;
        try { body = JSON.parse(Buffer.concat(chunks).toString('utf8')); }
        catch { throw failure(400, 'Invalid JSON'); }
        return send(201, create(body));
      }
      if (req.method === 'GET' && path.startsWith('/r/')) {
        const link = links.get(path.slice(3));
        if (!link) throw failure(404, 'Unknown alias');
        if (now() >= link.expiresAt) throw failure(410, 'Link expired');
        // Never contact the stored destination.
        return send(302, { redirect: true }, { Location: link.destination });
      }
      throw failure(404, 'Unknown route');
    } catch (error) {
      send(error.status || 500, { error: error.status ? error.message : 'Server error' });
    }
  });
}

// This client only talks to the temporary loopback server and never follows redirects.
function request(port, path, body) {
  return new Promise((resolve, reject) => {
    const req = http.request({
      hostname: '127.0.0.1', port, path, method: body ? 'POST' : 'GET',
      headers: { 'Content-Type': 'application/json' }, agent: false
    }, res => {
      let result = '';
      res.setEncoding('utf8');
      res.on('data', part => { result += part; });
      res.on('end', () => resolve({
        status: res.statusCode, headers: res.headers, body: JSON.parse(result)
      }));
    });
    req.on('error', reject);
    req.end(body && JSON.stringify(body));
  });
}

async function run(mode) {
  let clock = 1700000000000;
  const server = createService(mode === '--serve' ? Date.now : () => clock);
  await new Promise((resolve, reject) => {
    server.on('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  const port = server.address().port;
  if (mode === '--serve') {
    console.log('Local API at http://127.0.0.1:' + port);
    return;
  }
  const call = (path, body) => request(port, path, body);
  const create = body => call('/links', body);
  const data = { url: 'https://example.org/library', alias: 'books', ttlSeconds: 5 };
  try {
    const created = await create(data);
    const conflict = await create(data);
    const before = await call(created.body.path);
    clock += 5000;
    const expired = await call(created.body.path);
    if (mode === '--demo') {
      console.log('Created', created.status, created.body.path);
      console.log('Duplicate', conflict.status);
      console.log('Redirect', before.status, before.headers.location);
      console.log('After 5 seconds', expired.status);
      return;
    }
    assert.equal(created.status, 201);
    assert.equal(conflict.status, 409);
    assert.equal(before.status, 302);
    assert.equal(before.headers.location, data.url);
    assert.equal(before.headers['cache-control'], 'no-store');
    assert.equal(expired.status, 410);
    assert.equal((await create(data)).status, 409);
    assert.equal((await call('/r/missing')).status, 404);
    for (const change of [{ url: 'file:///invalid' }, { ttlSeconds: 0 }, { alias: 'x' }]) {
      assert.equal((await create({ ...data, ...change })).status, 400);
    }
    const auto = await create({ url: data.url });
    assert.match(auto.body.path, /^\/r\/[a-f0-9]{12}$/);
    const race = await Promise.all([1, 2].map(() => create({ ...data, alias: 'maps' })));
    assert.deepEqual(race.map(r => r.status).sort(), [201, 409]);
    console.log('PASS links');
  } finally {
    server.close();
  }
}

const mode = process.argv[2] || '--demo';
if (!['--demo', '--test', '--serve'].includes(mode)) throw Error('Use --demo, --test or --serve');
run(mode).catch(error => { console.error(error); process.exitCode = 1; });
