"""Single-input event-time aggregation with versioned replacement totals."""
import argparse
import unittest
from dataclasses import dataclass


@dataclass(frozen=True)
class Receipt:
    shop: str
    sale_id: str
    minute: int
    paise: int


class SalesWindows:
    def __init__(self, size=5, disorder=1, grace=2):
        if any(type(x) is not int or x < 0 for x in (size, disorder, grace)) or size == 0:
            raise ValueError("use a positive width and nonnegative time allowances")
        self.size, self.disorder, self.grace = size, disorder, grace
        self.watermark = -1
        self.seen = {}
        self.open = {}
        self.output = {}
        self.rejected = []

    def _emit(self, key):
        version = self.output.get(key, (0, 0))[0] + 1
        self.output[key] = (version, self.open[key])

    def advance(self, minute):
        """Explicit progress, for example a trusted input heartbeat."""
        if type(minute) is not int or minute < self.watermark:
            raise ValueError("watermarks never move backward")
        self.watermark = minute
        for key in list(self.open):
            end = key[1] + self.size
            if end <= minute and key not in self.output:
                self._emit(key)
            if end + self.grace <= minute:
                del self.open[key]

    def ingest(self, sale):
        if not all(isinstance(x, str) and x.strip() for x in (sale.shop, sale.sale_id)):
            raise ValueError("missing sale identity")
        if type(sale.minute) is not int or sale.minute < 0:
            raise ValueError("invalid time")
        if type(sale.paise) is not int or sale.paise <= 0:
            raise ValueError("amount must be a positive integer in paise")
        uid = sale.shop, sale.sale_id
        if uid in self.seen:
            if self.seen[uid] != sale:
                raise ValueError("conflicting sale ID")
            return "duplicate"
        self.seen[uid] = sale
        start = sale.minute // self.size * self.size
        end = start + self.size
        key = sale.shop, start
        if self.watermark >= end + self.grace:
            self.rejected.append(sale)
            return "too late"
        self.open[key] = self.open.get(key, 0) + sale.paise
        if self.watermark >= end:
            self._emit(key)
            return "late update"
        self.advance(max(self.watermark, sale.minute - self.disorder))
        return "accepted"


def demo():
    stream = SalesWindows()
    arrivals = [
        Receipt("Pune", "A", 1, 12500), Receipt("Pune", "B", 4, 7500),
        Receipt("Pune", "C", 6, 6000), Receipt("Pune", "D", 3, 3500),
        Receipt("Pune", "D", 3, 3500), Receipt("Pune", "E", 8, 4000),
        Receipt("Pune", "F", 2, 900),
    ]
    for receipt in arrivals:
        event = stream.ingest(receipt)
        print(receipt.sale_id, event, "watermark", stream.watermark,
              "first window", stream.output.get(("Pune", 0)))
    stream.advance(12)
    print("final replacements", stream.output)
    print("manual review", [r.sale_id for r in stream.rejected])


class Tests(unittest.TestCase):
    def setUp(self):
        self.w = SalesWindows()

    def test_end_exclusive(self):
        self.w.ingest(Receipt("A", "1", 4, 100))
        self.w.ingest(Receipt("A", "2", 5, 200))
        self.w.advance(5)
        self.assertEqual(self.w.output, {("A", 0): (1, 100)})
        self.w.advance(10)
        self.assertEqual(self.w.output["A", 5], (1, 200))

    def test_late_and_replay(self):
        self.w.ingest(Receipt("A", "1", 4, 100))
        self.w.advance(6)
        late = Receipt("A", "2", 3, 10)
        self.assertEqual(self.w.ingest(late), "late update")
        self.assertEqual(self.w.ingest(late), "duplicate")
        self.assertEqual(self.w.output["A", 0], (2, 110))
        self.w.advance(7)
        self.assertFalse(self.w.open)
        old = Receipt("A", "3", 2, 50)
        self.assertEqual(self.w.ingest(old), "too late")
        self.assertEqual(self.w.ingest(old), "duplicate")
        self.assertEqual(self.w.rejected, [old])

    def test_distinct_shops_and_first_late(self):
        self.w.advance(5)
        for shop in ("A", "B"):
            self.w.ingest(Receipt(shop, "1", 3, 100))
        self.assertEqual(len(self.w.output), 2)
        self.assertEqual(self.w.output["B", 0], (1, 100))

    def test_out_of_order(self):
        self.w.ingest(Receipt("A", "1", 8, 100))
        self.w.ingest(Receipt("A", "2", 6, 200))
        self.assertEqual(self.w.watermark, 7)
        self.w.advance(99)
        self.assertEqual(self.w.output["A", 5], (1, 300))
        self.assertFalse(self.w.open)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            SalesWindows(size=0)
        with self.assertRaises(ValueError):
            self.w.ingest(Receipt("A", "1", 6, -20))
        self.w.ingest(Receipt("A", "1", 6, 20))
        with self.assertRaises(ValueError):
            self.w.ingest(Receipt("A", "1", 6, 99))
        with self.assertRaises(ValueError):
            self.w.advance(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--demo", action="store_true")
    action.add_argument("--test", action="store_true")
    if parser.parse_args().demo:
        demo()
    else:
        unittest.main(argv=["app.py"])
