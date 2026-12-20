"""Shortest paths on a directed road network with frozen traffic per query."""
import argparse
from dataclasses import dataclass
import heapq
import json
from pathlib import Path
import unittest


@dataclass(frozen=True)
class Route:
    minutes: int
    stops: tuple
    roads: tuple


class City:
    def __init__(self, records):
        self.outgoing = {}
        self.roads = set()
        for name, start, end, minutes in records:
            if (name in self.roads or not all(isinstance(x, str) and x.strip()
                                              for x in (name, start, end))
                    or type(minutes) is not int or minutes <= 0):
                raise ValueError("Invalid or duplicate road")
            self.roads.add(name)
            self.outgoing.setdefault(start, []).append((name, end, minutes))
            self.outgoing.setdefault(end, [])
        for edges in self.outgoing.values():
            edges.sort()

    def route(self, start, end, closed=(), delays=None):
        if start not in self.outgoing or end not in self.outgoing:
            raise ValueError("Unknown location")
        blocked = frozenset(closed)
        extra = dict(delays or {})
        if (blocked | set(extra)) - self.roads:
            raise ValueError("Unknown road")
        if any(type(d) is not int or d < 0 for d in extra.values()):
            raise ValueError("Delays must be nonnegative integer minutes")
        cost = {start: 0}
        parent = {}
        heap = [(0, start)]
        while heap:
            elapsed, here = heapq.heappop(heap)
            if elapsed != cost[here]:
                continue  # A faster route superseded this queued candidate.
            if here == end:
                stops, roads = [end], []
                while stops[-1] != start:
                    prev, road = parent[stops[-1]]
                    stops.append(prev)
                    roads.append(road)
                return Route(elapsed, tuple(reversed(stops)), tuple(reversed(roads)))
            for road, there, base in self.outgoing[here]:
                if road in blocked:
                    continue
                candidate = elapsed + base + extra.get(road, 0)
                if candidate < cost.get(there, float("inf")):
                    cost[there] = candidate
                    parent[there] = here, road
                    heapq.heappush(heap, (candidate, there))
        return None


CITY = City(json.loads(Path(__file__).with_name("roads.json").read_text(encoding="utf-8")))


def describe(route):
    if route is None:
        return "No open route"
    return (f"{route.minutes} min  " + " -> ".join(route.stops)
            + "  [" + ", ".join(route.roads) + "]")


def demo():
    for name, closed, delays in [
        ("Normal", (), {}),
        ("Rush hour", (), {"R2": 5}),
        ("Lake exit closed", ("R4",), {"R2": 8}),
        ("All approaches closed", ("R2", "R4", "R6"), {})
    ]:
        route = CITY.route("Station", "Hospital", closed, delays)
        print(name, "=", describe(route))


class Tests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(CITY.route("Station", "Hospital").roads, ("R1", "R2"))
        self.assertEqual(CITY.route("Station", "Hospital", delays={"R2": 5}).minutes, 9)
        self.assertEqual(CITY.route("Station", "Hospital", ["R2", "R4"]).minutes, 12)

    def test_isolation(self):
        self.assertIsNone(CITY.route("Station", "Hospital", ["R2", "R4", "R6"]))
        self.assertEqual(CITY.route("Station", "Hospital").minutes, 7)

    def test_direction(self):
        self.assertEqual(CITY.route("Hospital", "Station").minutes, 15)
        self.assertEqual(CITY.route("Lake", "Lake"), Route(0, ("Lake",), ()))

    def test_ties_and_cycles(self):
        city = City([("e1", "A", "B", 4), ("e2", "A", "B", 4), ("e3", "B", "A", 1)])
        self.assertEqual(city.route("A", "B").roads, ("e1",))
        self.assertEqual(city.route("A", "B", ["e1"]).roads, ("e2",))

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            City([("a", "A", "B", 0)])
        with self.assertRaises(ValueError):
            CITY.route("Lake", "Unknown")
        with self.assertRaises(ValueError):
            CITY.route("Station", "Lake", ["R404"])
        with self.assertRaises(ValueError):
            CITY.route("Station", "Lake", delays={"R2": -3})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--test", action="store_true")
    modes.add_argument("--demo", action="store_true")
    modes.add_argument("--route", nargs=2, metavar=("START", "END"))
    parser.add_argument("--close", action="append", default=[])
    parser.add_argument("--delay", nargs=2, action="append", default=[],
                        metavar=("ROAD", "MINUTES"))
    args = parser.parse_args()
    if args.test:
        unittest.main(argv=["app.py"])
    elif args.demo:
        demo()
    else:
        try:
            delays = {road: int(delay) for road, delay in args.delay}
            print(describe(CITY.route(*args.route, closed=args.close, delays=delays)))
        except ValueError as exc:
            parser.error(str(exc))
