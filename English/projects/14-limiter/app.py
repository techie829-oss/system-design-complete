"""A single-process token bucket with a deterministic virtual clock."""
import argparse
from collections import Counter
import csv
from dataclasses import dataclass
from pathlib import Path
import unittest


@dataclass(frozen=True)
class Decision:
    allowed: bool
    available_milli: int
    retry_ms: int


class Bucket:
    def __init__(self, capacity, rate):
        if any(type(n) is not int or n <= 0 for n in (capacity, rate)):
            raise ValueError("Capacity and refill rate must be positive integers")
        self.ceiling = capacity * 1000  # thousandths of a token
        self.rate = rate  # tokens per second, also millitokens per millisecond
        self.balance = self.ceiling
        self.last_ms = 0

    def take(self, time_ms, cost=1):
        if type(time_ms) is not int or time_ms < self.last_ms:
            raise ValueError("Time must be nonnegative and monotonic per tenant")
        if type(cost) is not int or not 0 < cost * 1000 <= self.ceiling:
            raise ValueError("Cost must be a positive integer within capacity")
        elapsed = time_ms - self.last_ms
        self.balance = min(self.ceiling, self.balance + elapsed * self.rate)
        self.last_ms = time_ms
        required = cost * 1000
        if required > self.balance:
            deficit = required - self.balance
            # Round up, or a retry might arrive a millisecond too early.
            delay = (deficit + self.rate - 1) // self.rate
            return Decision(False, self.balance, delay)
        self.balance -= required
        return Decision(True, self.balance, 0)


class Limiter:
    def __init__(self):
        self.tenants = {"clinic": Bucket(4, 4), "bakery": Bucket(2, 1)}

    def admit(self, time_ms, tenant, cost):
        if tenant not in self.tenants:
            raise ValueError("Unregistered tenant")
        return self.tenants[tenant].take(time_ms, cost)


def read_events(path):
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["time_ms", "tenant", "cost"]:
            raise ValueError("Expected time_ms,tenant,cost")
        for row in reader:
            try:
                if None in row or not row["tenant"]:
                    raise ValueError
                yield int(row["time_ms"]), row["tenant"], int(row["cost"])
            except (ValueError, TypeError) as exc:
                raise ValueError(f"Malformed row {reader.line_num}") from exc


def simulate(events, verbose=False):
    limiter = Limiter()
    stats = Counter()
    for when, tenant, cost in events:
        result = limiter.admit(when, tenant, cost)
        status = 200 if result.allowed else 429
        stats[tenant, status] += 1
        if verbose:
            print(f"{when:5} ms  {tenant:6}  cost={cost}  status={status}  "
                  f"left={result.available_milli / 1000:.3f}  retry_ms={result.retry_ms}")
    return stats


SAMPLE = Path(__file__).with_name("traffic.csv")


class Tests(unittest.TestCase):
    def test_burst(self):
        bucket = Bucket(4, 4)
        self.assertTrue(bucket.take(0, 4).allowed)
        self.assertEqual(bucket.take(0), Decision(False, 0, 250))
        self.assertEqual(bucket.take(125), Decision(False, 500, 125))
        self.assertTrue(bucket.take(250).allowed)

    def test_rounding(self):
        bucket = Bucket(1, 3)
        bucket.take(0)
        self.assertEqual(bucket.take(0).retry_ms, 334)
        self.assertFalse(bucket.take(333).allowed)
        self.assertTrue(bucket.take(334).allowed)

    def test_isolation_and_idle_cap(self):
        api = Limiter()
        api.admit(0, "clinic", 4)
        self.assertTrue(api.admit(0, "bakery", 2).allowed)
        self.assertEqual(api.admit(100000, "clinic", 1).available_milli, 3000)
        with self.assertRaises(ValueError):
            api.admit(1, "stranger", 1)

    def test_invalid_input_does_not_mutate(self):
        bucket = Bucket(2, 1)
        bucket.take(100)
        for args in [(99, 1), (200, -1), (150, 3), (300, 0), (500, True)]:
            with self.assertRaises(ValueError):
                bucket.take(*args)
        self.assertTrue(bucket.take(100).allowed)
        with self.assertRaises(ValueError):
            Bucket(1, 0)

    def test_replay(self):
        first = simulate(read_events(SAMPLE))
        self.assertEqual(first, simulate(read_events(SAMPLE)))
        self.assertEqual(first["clinic", 429], 4)
        self.assertEqual(first["bakery", 429], 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--demo", action="store_const", const=SAMPLE, dest="path")
    modes.add_argument("--csv", type=Path, dest="path")
    modes.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.test:
        unittest.main(argv=["app.py"])
    else:
        try:
            stats = simulate(read_events(args.path), verbose=True)
            for tenant in sorted({name for name, _ in stats}):
                print(f"{tenant} accepted={stats[tenant, 200]} rejected={stats[tenant, 429]}")
        except (ValueError, OSError, csv.Error) as exc:
            parser.error(str(exc))
