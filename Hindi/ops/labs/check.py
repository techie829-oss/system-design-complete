"""Small repeatable exercises for an already-running, disposable local Compose lab."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

HERE = Path(__file__).resolve().parent
RUN = uuid4().hex[:12]


def expect(condition, message):
    if not condition:
        raise RuntimeError(message)


def inside(service, *args, stdin=None):
    cmd = ["docker", "compose", "-f", str(HERE / (service + ".yaml")), "exec", "-T"]
    if service == "kafka":
        cmd += ["-e", "KAFKA_HEAP_OPTS=-Xms32m -Xmx128m"]
    cmd.extend([service, *args])
    proc = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=60)
    expect(proc.returncode == 0, proc.stderr[-1400:] or proc.stdout[-1400:])
    return proc.stdout.strip()


def redis():
    key = "lab:book:" + RUN

    def call(*args):
        result = inside("redis", "redis-cli", "--raw", *args)
        print(*args, "=>", result or "(nil)")
        return result

    expect(call("GET", key) == "", "Expected a cache miss")
    expect(call("SET", key, "125", "EX", "60", "NX") == "OK", "Could not cache")
    expect(call("GET", key) == "125", "Expected a cache hit")
    expect(0 <= int(call("TTL", key)) <= 60, "Missing expiry")
    expect(call("SET", key, "150", "NX") == "", "Unexpected overwrite")
    expect(call("DEL", key) == "1", "Invalidation failed")
    expect(call("GET", key) == "", "Expected a miss after invalidation")
    print("PASS redis: miss, hit, expiry metadata, conditional write, invalidation")


def kafka():
    topic = "sales-" + RUN

    def tool(name, *args, stdin=None):
        return inside("kafka", "/opt/kafka/bin/kafka-" + name + ".sh",
                      "--bootstrap-server", "kafka:9092", *args, stdin=stdin)

    print(tool("topics", "--create", "--topic", topic, "--partitions", "1",
               "--replication-factor", "1"))
    messages = ["P7,stock=10", "P7,stock=8"]
    tool("console-producer", "--topic", topic, "--property", "parse.key=true",
         "--property", "key.separator=,", stdin="\n".join(messages) + "\n")
    for group in ("billing", "audit"):
        result = tool("console-consumer", "--topic", topic, "--from-beginning",
                      "--group", group + "-" + RUN, "--max-messages", "2",
                      "--timeout-ms", "20000", "--property", "print.key=true",
                      "--property", "key.separator=,")
        lines = [line for line in result.splitlines() if line.startswith("P7,")]
        print(group, lines)
        expect(lines == messages, "Check broker readiness, topic and group offsets")
    print("PASS kafka: both groups observed the ordered pair on", topic)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


opener = build_opener(ProxyHandler({}), NoRedirect())


def local(port, method, path, data=None):
    headers = {"Content-Type": "application/json"}
    if port == 15683:
        auth = base64.b64encode(b"student:local-training-only").decode()
        headers["Authorization"] = "Basic " + auth
    request = Request(f"http://127.0.0.1:{port}{path}",
                      None if data is None else json.dumps(data).encode(),
                      method=method, headers=headers)
    try:
        with opener.open(request, timeout=12) as response:
            raw = response.read()
    except HTTPError as error:
        raise RuntimeError(f"{method} {path} HTTP {error.code} {error.read()[:300]!r}") from error
    return json.loads(raw) if raw else None


def elasticsearch():
    index = "/catalog-" + RUN
    print("Index", index)
    local(19200, "PUT", index, {
        "settings": {"number_of_shards": 1, "number_of_replicas": 0},
        "mappings": {"properties": {"title": {"type": "text"}, "lang": {"type": "keyword"}}},
    })
    for doc_id, lang, title in [("A", "hi", "Kafka basics"), ("B", "en", "Kafka streams"),
                               ("C", "hi", "Database basics")]:
        local(19200, "PUT", index + "/_doc/" + doc_id, {"lang": lang, "title": title})
    local(19200, "POST", index + "/_refresh")
    query = {"bool": {"must": [{"match": {"title": "kafka"}}]}}
    for filtered, expected in [(False, ["A", "B"]), (True, ["A"])]:
        if filtered:
            query["bool"]["filter"] = [{"term": {"lang": "hi"}}]
        hits = local(19200, "POST", index + "/_search", {"query": query})["hits"]["hits"]
        matches = sorted(hit["_id"] for hit in hits)
        print("query", query, "=>", matches)
        expect(matches == expected, "Unexpected catalog results")
    print("PASS elasticsearch: full-text search and exact language filter")


def rabbitmq():
    def api(method, path, data=None):
        return local(15683, method, "/api/" + path, data)

    # The broker can answer its ping shortly before the management listener is ready.
    for attempt in range(15):
        try:
            api("GET", "overview")
            break
        except (URLError, TimeoutError):
            if attempt == 14:
                raise
            time.sleep(2)
    exchange = "orders-" + RUN
    billing, audit = "bill-" + RUN, "audit-" + RUN
    print("Direct exchange", exchange, "queues", billing, audit)
    api("PUT", "exchanges/%2F/" + exchange, dict(type="direct", durable=False,
                                                auto_delete=False, internal=False, arguments={}))
    for queue in (billing, audit):
        api("PUT", "queues/%2F/" + queue, dict(durable=False, auto_delete=False, arguments={}))
        api("POST", f"bindings/%2F/e/{exchange}/q/{queue}",
            dict(routing_key="invoice.paid", arguments={}))
    for key, expected in [("invoice.paid", True), ("invoice.void", False)]:
        response = api("POST", f"exchanges/%2F/{exchange}/publish", {
            "properties": {}, "routing_key": key, "payload": "invoice-7", "payload_encoding": "string",
        })
        print(key, "routed =", response["routed"])
        expect(response["routed"] is expected, "Unexpected exchange match")
    for queue in (billing, audit):
        records = api("POST", f"queues/%2F/{queue}/get",
                      dict(count=2, ackmode="ack_requeue_false", encoding="auto", truncate=5000))
        messages = [record["payload"] for record in records]
        print(queue, messages)
        expect(messages == ["invoice-7"], "Expected a single matching invoice per queue")
    print("PASS rabbitmq: two matching queues and one unroutable event")


if __name__ == "__main__":
    exercises = {"redis": redis, "kafka": kafka, "elasticsearch": elasticsearch, "rabbitmq": rabbitmq}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", choices=exercises)
    selected = parser.parse_args().service
    try:
        exercises[selected]()
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"Lab failed: {exc}\nTry: docker compose -f labs/{selected}.yaml logs --tail=60")
