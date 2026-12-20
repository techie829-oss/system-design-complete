"""Offline extractive document search. Run python3 app.py --demo or --test."""
import argparse
from collections import Counter
from dataclasses import dataclass
import json
from math import log
from pathlib import Path
import unicodedata
import unittest

STOP = set("a an the in is what how do i to for of and per where when at on does "
           "का की के में कब क्या कैसे हैं है को पर एक कितने से लिए और".split())


def terms(text):
    # Unicode combining marks carry vowels in Devanagari.
    chars = unicodedata.normalize("NFC", text.casefold())
    cleaned = "".join(c if c.isalnum() or unicodedata.category(c).startswith("M")
                      else " " for c in chars)
    return set(cleaned.split()) - STOP


@dataclass(frozen=True)
class Hit:
    source: str
    quote: str
    score: float


class Handbook:
    def __init__(self, docs):
        self.docs = {}
        for doc in docs:
            if (not doc["id"] or doc["id"] in self.docs
                    or doc["audience"] not in {"all", "finance"}
                    or not all(doc[key].strip() for key in ("en", "hi"))):
                raise ValueError("Invalid or duplicate passage")
            self.docs[doc["id"]] = dict(doc)

    def visible(self, role):
        if role not in ("staff", "finance"):
            raise ValueError("Unknown role")
        return [d for d in self.docs.values() if d["audience"] in {"all", role}]

    def rank(self, question, role="staff", lang="en"):
        if lang not in ("en", "hi"):
            raise ValueError("Unknown language")
        query = terms(question)
        if not query:
            raise ValueError("Supply a meaningful question")
        corpus = self.visible(role)
        words = [terms(d[lang]) for d in corpus]
        frequency = Counter(word for group in words for word in group)
        weight = {w: 1 + log((len(corpus) + 1) / (frequency[w] + 1)) for w in sorted(query)}
        total = sum(weight.values())
        hits = []
        for doc, group in zip(corpus, words):
            # Rare query terms count more. Unseen words reduce coverage.
            coverage = sum(weight[w] for w in sorted(query & group)) / total
            if coverage >= 0.6:
                hits.append(Hit(doc["id"], doc[lang], coverage))
        return sorted(hits, key=lambda h: (-h.score, h.source))

    def answer(self, question, role="staff", lang="en"):
        hits = self.rank(question, role, lang)
        return hits[0] if hits else None

    def verify(self, hit, role, lang):
        # Recheck access and exact text before exposing the quote.
        return any(d["id"] == hit.source and d[lang] == hit.quote
                   for d in self.visible(role))


BOOK = Handbook(json.loads(Path(__file__).with_name("handbook.json").read_text(encoding="utf-8")))
CASES = [
    ("hotel Jaipur", "staff", "en", "T4"),
    ("meal receipt", "staff", "en", "T5"),
    ("लैपटॉप सुरक्षा", "staff", "hi", "S2"),
    ("छुट्टी अर्ज़ी", "staff", "hi", "L6"),
    ("audit committee", "finance", "en", "F7"),
    ("audit committee", "staff", "en", None),
    ("parking subsidy", "staff", "en", None)
]


def show(question, role, lang):
    hit = BOOK.answer(question, role, lang)
    if not hit:
        print("No supporting passage" if lang == "en" else "प्रमाण नहीं मिला")
        return None
    if not BOOK.verify(hit, role, lang):
        raise ValueError("Citation unavailable")
    print(f"[{hit.source}] {hit.quote}")
    return hit.source


class Tests(unittest.TestCase):
    def test_relevance_and_abstention(self):
        for question, role, lang, expected in CASES:
            with self.subTest(question=question, role=role):
                hit = BOOK.answer(question, role, lang)
                self.assertEqual(hit.source if hit else None, expected)

    def test_citation(self):
        hit = BOOK.answer("hotel Jaipur")
        self.assertTrue(BOOK.verify(hit, "staff", "en"))
        self.assertFalse(BOOK.verify(Hit("T4", "Different amount", 1), "staff", "en"))

    def test_revocation(self):
        hit = BOOK.answer("audit committee", "finance")
        self.assertFalse(BOOK.verify(hit, "staff", "en"))

    def test_validation(self):
        for args in [("?!",), ("audit", "unknown"), ("meal", "staff", "xx")]:
            with self.assertRaises(ValueError):
                BOOK.answer(*args)
        with self.assertRaises(ValueError):
            Handbook([BOOK.docs["T4"]] * 2)

    def test_tie(self):
        self.assertEqual([h.source for h in BOOK.rank("audit", "finance")], ["F3", "F7"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--demo", action="store_true")
    action.add_argument("--test", action="store_true")
    action.add_argument("--ask")
    parser.add_argument("--role", choices=["staff", "finance"], default="staff")
    parser.add_argument("--lang", choices=["en", "hi"], default="en")
    args = parser.parse_args()
    if args.test:
        unittest.main(argv=["app.py"])
    elif args.demo:
        matched = 0
        for question, role, lang, expected in CASES:
            print(f"{role} / {question}")
            matched += show(question, role, lang) == expected
        print(f"Correct decisions = {matched}/{len(CASES)}")
    else:
        try:
            show(args.ask, args.role, args.lang)
        except ValueError as exc:
            parser.error(str(exc))
