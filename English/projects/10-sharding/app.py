"""Trace shard placement, movement and skew. All input data stays in memory."""
import argparse
import hashlib
import unittest
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass


def digest(text):
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest(), "big")


def require_name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected a nonempty name")


class Ring:
    """Virtual points belong to physical nodes. A key goes clockwise to one point."""

    def __init__(self, nodes, replicas=128):
        if isinstance(nodes, str):
            raise ValueError("pass a collection of nodes")
        nodes = tuple(nodes)
        for node in nodes:
            require_name(node)
        if not nodes or len(set(nodes)) != len(nodes):
            raise ValueError("expected distinct physical nodes")
        if type(replicas) is not int or not 1 <= replicas <= 4096:
            raise ValueError("expected 1 to 4096 virtual points per node")
        self.nodes = tuple(sorted(nodes))
        pairs = sorted((digest(f"node/{node}/{v}"), node)
                       for node in self.nodes for v in range(replicas))
        self.points, self.owners = zip(*pairs)

    def successor(self, point):
        index = bisect_left(self.points, point)
        return self.owners[index % len(self.points)]

    def route(self, key):
        require_name(key)
        return self.successor(digest("key/" + key))


@dataclass
class Comparison:
    keys: Counter
    requests: Counter
    moved: int
    moved_requests: int

    def peak_ratio(self):
        return max(self.requests.values()) * len(self.requests) / self.requests.total()


def compare(before, after, traffic):
    """Traffic maps distinct logical keys to request counts over one minute."""
    if not traffic:
        raise ValueError("supply traffic")
    keys = Counter(dict.fromkeys(after.nodes, 0))
    requests = keys.copy()
    moved = moved_requests = 0
    for key, count in traffic.items():
        if type(count) is not int or count < 1:
            raise ValueError("traffic counts must be positive integers")
        old, new = before.route(key), after.route(key)
        keys[new] += 1
        requests[new] += count
        if old != new:
            moved += 1
            moved_requests += count
    return Comparison(keys, requests, moved, moved_requests)


FLEET = ["delhi-a", "delhi-b", "delhi-c", "delhi-d"]


def demo():
    traffic = {f"catalog/{i}": 1 for i in range(20_000)}
    for points in (1, 128):
        old = Ring(FLEET, points)
        new = Ring(FLEET + ["delhi-e"], points)
        stats = compare(old, new, traffic)
        print(f"points/node={points} moved={stats.moved}/{len(traffic)} "
              f"peak/mean={stats.peak_ratio():.2f}")
    popular = "live/final"
    traffic[popular] = 80_000
    overloaded = compare(old, new, traffic)
    print(f"hot shard={new.route(popular)} peak/mean={overloaded.peak_ratio():.2f}")
    print(f"requests changing owner={overloaded.moved_requests}/{sum(traffic.values())}")
    for name in new.nodes:
        print(name, "keys", overloaded.keys[name], "requests", overloaded.requests[name])


class RingTests(unittest.TestCase):
    def setUp(self):
        self.old = Ring(FLEET)
        self.new = Ring(FLEET + ["delhi-e"])
        self.keys = [f"item/{i}" for i in range(1000)]

    def test_reproducible(self):
        reordered = Ring(reversed(FLEET))
        self.assertEqual(list(map(self.old.route, self.keys)),
                         list(map(reordered.route, self.keys)))

    def test_add_and_remove(self):
        moved = [(self.old.route(k), self.new.route(k)) for k in self.keys
                 if self.old.route(k) != self.new.route(k)]
        self.assertGreater(len(moved), 0)
        self.assertTrue(all(new == "delhi-e" for old, new in moved))
        reduced = Ring(FLEET[1:])
        for key in self.keys:
            if self.old.route(key) != "delhi-a":
                self.assertEqual(self.old.route(key), reduced.route(key))

    def test_wrap_and_exact_boundary(self):
        self.assertEqual(self.old.successor(2**256 - 1), self.old.owners[0])
        self.assertEqual(self.old.successor(self.old.points[3]), self.old.owners[3])

    def test_hot_key(self):
        traffic = {k: 1 for k in self.keys}
        traffic["final"] = 49_000
        stats = compare(self.new, self.new, traffic)
        self.assertEqual((stats.moved, stats.moved_requests), (0, 0))
        self.assertEqual(stats.requests.total(), 50_000)
        self.assertGreaterEqual(stats.peak_ratio(), 4.9)

    def test_reject_invalid(self):
        for nodes, count in [([], 2), (["x", "x"], 2), ([""], 1), (["a"], 0)]:
            with self.assertRaises(ValueError):
                Ring(nodes, count)
        with self.assertRaises(ValueError):
            compare(self.old, self.new, {"oops": -1})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--demo", action="store_true")
    action.add_argument("--test", action="store_true")
    if parser.parse_args().demo:
        demo()
    else:
        unittest.main(argv=["app.py"])
