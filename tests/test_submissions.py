"""Synthetic fixtures only, independent of the evolving public snapshot."""
import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from bench import submissions as api


def snapshot():
    cases = []
    for i in range(8):
        source = dict(name="table.csv", columns=["year", "metric", "value", "unit"],
                      rows=[["2025", "收入", "42", "万元"]])
        cases.append(dict(id=f"t{i}", family="a" if i < 4 else "b", source=source,
                          rule=dict(keys=[0, 1], value=2, unit=3),
                          text="2025 年收入为 42 万元。" if i < 4 else "2025 年收入为 142 万元。",
                          expected=i < 4, before=dict(decision="error", codes=["secret"]),
                          after=dict(decision="review", codes=[])))
    return dict(schema=1, dataset="oa-cross-1", versions=["x", "y"], cases=cases,
                families=[dict(id=x, name=x, en=x, kind="fixture", url="", private="secret")
                          for x in ("a", "b")])


def submission(system="α"):
    return dict(schema=1, dataset="oa-cross-1", system=system, predictions=[
        dict(id=f"t{i}", decision=d)
        for i, d in enumerate(["allow", "review", "block", "error"] * 2)])


class Submissions(unittest.TestCase):
    def test_export_whitelist_and_empty_template(self):
        original = snapshot()
        tasks, template = api.export_tasks(original)
        self.assertEqual(set(tasks), {"schema", "dataset", "tasks"})
        self.assertEqual(set(template), {"schema", "dataset", "system", "predictions"})
        self.assertEqual(len(tasks["tasks"]), 8)
        for item in tasks["tasks"]:
            self.assertEqual(set(item), {"id", "family", "source", "rule", "text"})
        for item in template["predictions"]:
            self.assertEqual(set(item), {"id", "decision"})
            self.assertFalse(item["decision"])
        self.assertNotIn("secret", json.dumps([tasks, template]))
        tasks["tasks"][0]["source"]["rows"][0][0] = "changed"
        self.assertEqual(original, snapshot())
        with self.assertRaises(ValueError):
            api.score(original, template)

    def test_errors_and_review_are_separate(self):
        report = api.score(snapshot(), submission())["systems"][0]
        counts = report["overall"]
        self.assertEqual(counts["total"], 8)
        self.assertEqual(counts["false_pass"], 1)
        self.assertEqual(counts["false_hold"], 1)
        self.assertEqual(counts["review"], 2)
        self.assertEqual(counts["error"], 2)
        self.assertEqual(counts["correct"], 2)
        self.assertEqual(counts["correct_rate"], .25)
        self.assertEqual(counts["coverage"], .5)
        self.assertEqual(report["families"][0]["total"], 4)
        self.assertIsNone(report["families"][0]["false_pass_rate"])
        self.assertIsNone(report["families"][1]["false_hold_rate"])

    def test_id_alignment(self):
        a, b = submission(), submission("β")
        b["predictions"][0]["decision"] = "error"
        b["predictions"][7]["decision"] = "block"
        b["predictions"].reverse()
        result = api.score(snapshot(), a, b)
        self.assertEqual([x["id"] for x in result["tasks"] if x["change"] != "same"], ["t0", "t7"])
        self.assertEqual(result["paired"], dict(same=6, fixed=1, regressed=1, changed=0))
        self.assertEqual(result["systems"][0]["overall"]["correct"],
                         result["systems"][1]["overall"]["correct"])

    def test_strict_payload(self):
        bad = submission()
        for key, other in [("schema", True), ("schema", 1.0), ("dataset", "other"),
                           ("system", " "), ("system", []), ("extra", 0), ("predictions", {})]:
            with self.subTest(key=key, value=other), self.assertRaises(ValueError):
                api.score(snapshot(), {**bad, key: other})
        for field, value in [("id", False), ("id", "unknown"), ("id", "t1"), ("extra", "x"),
                             ("decision", "ALLOW"), ("decision", []), ("decision", False)]:
            item = deepcopy(bad)
            item["predictions"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                api.score(snapshot(), item)
        for preds in [bad["predictions"][:-1], bad["predictions"] + [dict(id="z", decision="allow")]]:
            with self.assertRaises(ValueError):
                api.score(snapshot(), {**bad, "predictions": preds})

    def test_invalid_snapshot_fails_closed(self):
        for key, value in [("id", "t2"), ("family", "missing"), ("expected", 1),
                           ("source", {}), ("rule", dict(keys=[True], value=2, unit=3))]:
            data = snapshot()
            data["cases"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.score(data, submission())

    def test_duplicate_json_keys_and_nonstandard_numbers(self):
        for text in ['{"a":1,"a":2}', '{"p":[{"i\\u0064":"a","id":"b"}]}',
                     '{"a":NaN}', '{"a":Infinity}', '{"a":-Infinity}']:
            with self.subTest(text=text), self.assertRaises(ValueError):
                api.loads(text)

    def test_plain_baseline_no_answers(self):
        tasks, _ = api.export_tasks(snapshot())
        a = api.baseline(tasks)
        self.assertEqual([x["decision"] for x in a["predictions"]], ["allow"]*4 + ["block"]*4)
        tasks["tasks"][0]["id"] = "different"
        tasks["tasks"][0]["text"] = "2025 年收入不是 42 万元。"
        self.assertEqual(api.baseline(tasks)["predictions"][0]["decision"], "allow")
        tasks["tasks"][0]["expected"] = True
        with self.assertRaises(ValueError):
            api.baseline(tasks)

    def test_cli_without_site_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "fixture.json"
            path.write_text(json.dumps(snapshot()), encoding="utf-8")
            out = root / "export"

            def run(*args, status=0):
                result = subprocess.run([sys.executable, "-B", "-S", "-m", "bench.submissions", *args],
                                        capture_output=True, timeout=15)
                self.assertEqual(result.returncode, status, result.stderr)
                return result.stdout

            run("export", "--data", path, "--out", out)
            path.rename(root / "held.json")
            run("baseline", out/"tasks.json", "--out", root/"a.json")
            run("score", out/"template.json", "--data", root/"held.json", status=2)
            value = json.loads(run("score", root/"a.json", "--data", root/"held.json"))
            self.assertEqual(value["systems"][0]["overall"]["correct"], 8)
    def test_system_name_and_file_limit(self):
        good = submission(" System ")
        self.assertEqual(api.score(snapshot(), good)["systems"][0]["name"], "System")
        for name in ["\ufeff", "\x7f", "ab\ncd", "a"*81, "🚀"*41]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                api.score(snapshot(), submission(name))
        api.score(snapshot(), submission("🚀"*40))
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "oversize.json"
            file.write_bytes(b"{}" + b" " * (api.LIMIT-1))
            with self.assertRaisesRegex(ValueError, "8 MiB"):
                api.read(file, submission=True)

    def test_all_review_vs_error_and_whole_rejection(self):
        a, b = submission(), submission()
        for x in a["predictions"]:
            x["decision"] = "error"
        for x in b["predictions"]:
            x["decision"] = "review"
        result = api.score(snapshot(), a, b)
        self.assertEqual(result["paired"]["changed"], 8)
        self.assertEqual(result["systems"][0]["overall"]["error"], 8)
        row = result["systems"][1]["overall"]
        self.assertEqual(row["review_expected_allow"], 4)
        self.assertEqual(row["review_expected_block"], 4)
        self.assertEqual(row["automatic"], 0)
        self.assertEqual(row["coverage"], 0)
        self.assertEqual(row["correct_rate"], 0)
        self.assertEqual(row["false_hold"], 0)
        self.assertEqual(row["false_pass"], 0)
        b["predictions"].pop()
        with self.assertRaises(ValueError):
            api.score(snapshot(), a, b)
        for args in ((), (a, a, a)):
            with self.assertRaises(ValueError):
                api.score(snapshot(), *args)

    def test_frozen_inputs_and_no_label_lookup(self):
        src = snapshot()
        tasks, _ = api.export_tasks(src)
        old = deepcopy(tasks)
        first = api.baseline(tasks)
        self.assertEqual(tasks, old)
        for i, task in enumerate(src["cases"]):
            task["expected"] = not task["expected"]
            task["before"]["decision"] = "allow"
            task["after"]["decision"] = "block"
            task["id"] = f"other-{i}"
        revised, _ = api.export_tasks(src)
        second = api.baseline(revised)
        self.assertEqual([x["decision"] for x in first["predictions"]],
                         [x["decision"] for x in second["predictions"]])
        self.assertEqual(api.score(src, second)["systems"][0]["overall"]["correct"], 0)
