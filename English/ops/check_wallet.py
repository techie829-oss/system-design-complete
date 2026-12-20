"""Exercise the local training wallet. The first run transfers 1 paisa once."""
import json
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler

BASE = "http://127.0.0.1:18080"
http = build_opener(ProxyHandler({}))


def request(path, statuses, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = Request(BASE + path, body, headers={"Content-Type": "application/json"})
    try:
        response = http.open(req, timeout=5)
    except HTTPError as error:
        response = error
    with response:
        status, payload = response.status, response.read()
    if status not in statuses:
        raise SystemExit(f"{path} got {status}, expected {statuses}. {payload[:240]!r}")
    print(req.get_method(), path, status)
    return json.loads(payload)


def main():
    if request("/health", (200,)).get("status") != "ok":
        raise SystemExit("Unexpected health payload")
    transfer = dict(key="ops-smoke-v1", sender="asha", recipient="kabir", amount_paise=1)
    first = request("/transfers", (201, 200), transfer)
    replay = request("/transfers", (200,), transfer)
    if first != replay or first.get("status") != "posted" or "id" not in first:
        raise SystemExit("Mismatched replay result")
    request("/transfers", (409,), dict(transfer, amount_paise=2))
    print("PASS  health, idempotent replay and conflicting request")


if __name__ == "__main__":
    main()
