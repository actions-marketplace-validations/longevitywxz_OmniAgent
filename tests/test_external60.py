import unittest

from bench.external60.adapter import Adapter, strict_compare
from bench.external60.run import evaluate, unique


class External60(unittest.TestCase):
    def setUp(self):
        self.chart = Adapter("name#city#score\namy#paris#20\nbob#rome#30\ndave#paris#40")

    def test_pair_and_false_location(self):
        for text, expected in (("amy live in paris", 1), ("bob live in paris", 0),
                               ("amy score be 20.00", 1), ("amy score be 23", 0)):
            with self.subTest(text=text):
                row = self.chart.predict(text)
                self.assertEqual((expected, expected), (row["component"], row["strict"]))
                self.assertEqual(len(row["projected_sha"]), 64)
                self.assertEqual(row["hits"], [1 if "bob" in text else 0])

    def test_count(self):
        for n, truth in [(2, 1), (9, 0)]:
            row = self.chart.predict(f"there be {n} person in paris")
            self.assertEqual((row["component"], row["strict"]), (truth, truth))
            self.assertEqual(row["hits"], [0, 2])
            self.assertEqual(row["kind"], "count")

    def test_abstentions_stay_distinct(self):
        for text in ("amy do not live in paris", "amy have more than 22",
                     "amy and bob", "amy", "amy live in paris in 1963"):
            self.assertIsNone(self.chart.predict(text)["component"])
        self.assertIsNone(Adapter("name#score\namy#1\namy#2").predict("amy score be 1")["component"])
        self.assertIsNone(Adapter("name#score\namy#2#3").predict("amy score be 1")["component"])
        self.assertIsNone(strict_compare(["1", "2"], "1"))

    def test_denominator_and_alignment(self):
        gold = dict(a=0, b=1, c=0, d=1)
        pred = {k: {"x": v} for k, v in zip("abcd", [1, 1, None, 0])}
        score = evaluate(gold, pred, "x")
        for field in ("false_allow", "false_block", "correct", "abstained"):
            self.assertEqual(score[field], 1)
        self.assertEqual(score["coverage"], .75)
        self.assertEqual(score["correct_per_input"], .25)
        with self.assertRaises(ValueError):
            unique([{"id": 1}, {"id": 1}])
        pred.pop("a")
        with self.assertRaises(ValueError):
            evaluate(gold, pred, "x")
