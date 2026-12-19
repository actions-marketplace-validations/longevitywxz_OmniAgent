"""Controlled fixtures only. No web records or human annotation."""
import json
from pathlib import Path
import tempfile
import unittest

from team.feedback import audit


def stamp(day):
    return f"2026-01-{day:02}T00:00:00Z"


def sample(i, **changes):
    row = dict(family=f"group-{i}", at=stamp(i), prompt=f"Total {i}?", candidate=str(i),
               score_bp=9500, reviews={"r1": True, "r2": True}, grant="fixture-only",
               redacted=True, audit_ok=True, train_ok=True)
    return dict(row, **changes)


class FeedbackAudit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "batch.jsonl"
        self.export = Path(tmp.name) / "private.jsonl"

    def check(self, *rows, export=None):
        self.path.write_text("".join(json.dumps(row)+"\n" for row in rows), encoding="utf8")
        return audit(self.path, stamp(10), stamp(20), export=export)

    def test_splits_and_risk(self):
        rows = [sample(1), sample(1), sample(10), sample(20),
                sample(21, score_bp=7000, reviews={"a": False, "b": False})]
        report = self.check(*rows)
        self.assertEqual([s["rows"] for s in report["splits"].values()], [1, 1, 2])
        self.assertEqual(report["duplicate_rows"], 1)
        self.assertFalse(self.export.exists())
        self.assertEqual(report["exported"], 0)
        self.assertEqual(report["curves"]["evaluation"][0]["observed_risk"], .5)
        self.assertEqual(report["curves"]["evaluation"][2]["coverage"], .5)
        self.assertIsNone(report["curves"]["evaluation"][-1]["observed_risk"])
        self.assertFalse(report["auto_approval"] or report["training_enabled"])
        self.assertNotIn("Total 1?", json.dumps(report))
        self.assertEqual(self.check(*rows, export=self.export)["exported"], 1)
        self.assertEqual(json.loads(self.export.read_text("utf8"))["completion"], "1")
        with self.assertRaises(FileExistsError):
            self.check(*rows, export=self.export)

    def test_withdrawal_and_missing_rights(self):
        r = self.check(sample(1), sample(1, train_ok=False), sample(2, redacted=False),
                       sample(3, grant=None), sample(4, audit_ok=False),
                       sample(5, reviews={"a": False, "b": False}), export=self.export)
        self.assertEqual(r["excluded"]["withheld"], 3)
        self.assertEqual(r["splits"]["train"]["rows"], 2)
        self.assertEqual(self.export.read_bytes(), b"")

    def test_no_vote_pooling_or_disagreements(self):
        report = self.check(sample(1), sample(1, reviews={"a": False, "b": False}),
                            sample(2, reviews={"a": True}), sample(2, reviews={"b": True}),
                            sample(3, reviews={"a": False, "b": True}))
        self.assertEqual(report["excluded"], {"disagreement": 2, "insufficient_reviews": 1})
        self.assertEqual(report["training_candidates"], 0)

    def test_separation(self):
        r = self.check(sample(1), sample(10, family="group-1"), sample(2),
                       sample(2, family="other"), sample(3), sample(3, score_bp=123))
        self.assertEqual(r["excluded"], {"family_crosses_cutoff": 2, "inconsistent_source": 2})
        self.assertEqual(r["training_candidates"], 0)
        self.assertIsNone(r["curves"]["calibration"][0]["coverage"])

    def test_no_web_opinion_or_implicit_rights(self):
        for row in ({"verdict": "agree", "note": "yes"}, sample(1, train_ok="yes"),
                    sample(2, score_bp=True), sample(3, reviews={"a": 1}),
                    sample(4, score_bp=10001), sample(5, at="yesterday")):
            with self.assertRaises(ValueError):
                self.check(sample(6), row, export=self.export)
            self.assertFalse(self.export.exists())

    def test_holdout_labels_do_not_tune_curve(self):
        before = self.check(sample(10), sample(20))
        after = self.check(sample(10), sample(20, reviews={"a": False, "b": False}))
        self.assertEqual(before["curves"]["calibration"], after["curves"]["calibration"])
        self.assertNotEqual(before["curves"]["evaluation"], after["curves"]["evaluation"])

    def test_duplicate_key_is_invalid(self):
        self.path.write_text('{"a":false,"a":true}\n', encoding="utf8")
        with self.assertRaisesRegex(ValueError, "line 1"):
            audit(self.path, stamp(10), stamp(20))
