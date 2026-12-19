"""Independent fixture and scorer regressions, no product import."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from bench import delivery_suite as s


class DeliveryPairs(unittest.TestCase):
    def test_frozen_and_control(self):
        cases, gold = zip(*s.data())
        self.assertEqual(len({t["id"] for t in cases}),288)
        self.assertEqual(s.sha(s.encode_lines(cases)), "256e484927438d63f92bf1aca5af3756ffde887377e1a9949201f9c289da57b8")
        self.assertEqual(s.sha(s.encode_lines(gold)), "07f26e74fbaf7b069c0f53d54ffa9eab4350ff29f20b24265143eb2102ec4338")
        for case in cases:
            self.assertEqual(set(case),{"version","policy","sources","files","id"})
        for method, missed in [("last_tool",144),("numeric",96),("strict",0)]:
            reports = s.metrics(gold,s.predict(cases,method)[0])
            self.assertEqual(reports["all"]["false_allow"], missed)
            self.assertEqual(reports["all"]["correct"], 288-missed)
            for domain in s.DOMAINS:
                self.assertEqual(reports["domain/"+domain]["total"],48)
            for fault in s.FAULTS:
                self.assertEqual(reports["fault/"+fault]["negative"],6)

    def test_pairs_have_one_positive_and_one_negative(self):
        for d in s.DOMAINS:
            for i in range(len(s.FAULTS)):
                a, pos = s.fixture(d,i,False)
                b, neg = s.fixture(d,i,True)
                self.assertTrue(pos["expected"])
                self.assertFalse(neg["expected"])
                self.assertEqual(pos["pair"], neg["pair"])
                self.assertNotEqual(a["id"], b["id"])

    def test_missing_duplicate_extra_and_malformed(self):
        gold = [dict(id=str(i),expected=i==0,fault="x",domain="d") for i in range(2)]
        good = dict(id="0",allowed=True)
        other = dict(id="1",allowed=False)
        for predictions in ([good],[good,good],[good,other,other],[good,dict(other,id="3")],
                            [good,dict(other,allowed=0)],[good,dict(other,extra=True)]):
            with self.assertRaises(ValueError):
                s.metrics(gold,predictions)
        results=s.metrics(gold,[dict(other,allowed=None),dict(good,allowed=False)])["all"]
        self.assertEqual((results["correct"],results["errors"],results["false_block"]),(0,1,1))

    def test_freeze_export_and_lock(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            s.freeze(root)
            tasks, gold = s.load(root)
            entries=s.predict(tasks,"strict")[0][::-1]
            submission=root/"predictions.jsonl"
            submission.write_bytes(s.encode_lines(entries))
            self.assertEqual(s.metrics(gold,s.read_lines(submission))["all"]["correct"],288)
            submission.write_bytes(b'{"id":"0","allowed":true,"allowed":false}\n')
            with self.assertRaises(ValueError):
                s.read_lines(submission)
            (root/"tasks.jsonl").write_bytes(b"")
            with self.assertRaises(ValueError):
                s.load(root)
