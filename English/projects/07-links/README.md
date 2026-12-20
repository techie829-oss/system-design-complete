# Build a short link API

A school library wants one memorable link for a five-second demonstration. Follow the alias from registration through redirect and expiry, then test what happens when two clients compete for it.

## Run locally

Use Node.js 18 or newer. Open this folder in a terminal. No installation or internet connection is required.

```sh
node app.js --demo
node app.js --test
```

Expect the following output. The demo advances an injected clock, so it finishes without sleeping.

```text
Created 201 /r/books
Duplicate 409
Redirect 302 https://example.org/library
After 5 seconds 410
PASS links
```

To experiment interactively, run `node app.js --serve` and use the printed loopback address in a local HTTP client. Stop with Ctrl+C. This mode uses real time.

## Read the contract

Send JSON to `POST /links` with the `application/json` content type.

```json
{"url":"https://example.org/library","alias":"books","ttlSeconds":5}
```

The 201 response supplies a relative path and expiry in Unix milliseconds. Omit the alias for a random code or omit the lifetime for one hour. Custom aliases allow 3–32 lowercase letters, digits, underscores and hyphens. An in-memory map stores destination and deadline per alias.

A live `GET /r/books` returns 302 with a Location header. Turn off automatic redirects in your client to inspect it. The service never fetches the destination. Unknown links return 404 and expired ones return 410. Expired names stay reserved to protect old bookmarks.

## Design limits and practice

A restart loses all data. A shared deployment needs durable storage, a unique alias constraint, abuse controls and a retention policy.

1. Add a test at 4,999 milliseconds. Expect 302 there and 410 one millisecond later.
2. Reject destinations outside an approved hostname list. Verify an unrelated name containing an approved substring fails.
3. Count successful reads per alias. Confirm duplicates during creation and expired reads leave the counter unchanged.
