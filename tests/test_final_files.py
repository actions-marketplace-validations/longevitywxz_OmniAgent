from importlib.util import find_spec
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from omniagent import delivery, final_files as ff

EXAMPLE = Path(__file__).resolve().parents[1]/"examples"/"delivery"
POLICY = EXAMPLE/"policy.json"
BUNDLE = EXAMPLE/"bundle"
STUDIO = all(find_spec(m) for m in ("openpyxl", "docx", "pypdfium2", "PIL"))


class StandaloneSummary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = POLICY.read_bytes()
        cls.sources = {
            "orders": "sku,version,region,qty\nA,v1,华东,2\nA,v2,华南,1\n".encode(),
            "rates": "sku,version,price,currency\nA,v2,2.70000001,元\nA,v1,1.35,元\n".encode(),
        }

    def check(self, text, **kwargs):
        return ff.inspect_summary(self.policy, self.sources, text.encode(), **kwargs)

    def test_chinese_and_reordered_groups(self):
        pin = delivery.bind_task(self.policy, self.sources)
        receipt = self.check("华南 共计2.70000001元，华东合计为 2.70 元。", expected_task_sha=pin)
        self.assertTrue(receipt["allowed"])
        self.assertEqual(receipt["scope"], "summary_only")
        self.assertEqual([r["source_group"] for r in receipt["clauses"]], [2, 1])
        self.assertEqual(self.check("华南共计2.70000001元", expected_task_sha="moved")["code"],
                         "TASK_CHANGED")

    def test_no_rounded_totals_fuzzy_group_or_forecast(self):
        for clause in ("华南共计2.7元", "华南共计2.70000001万元", "华东共计2.7元",
                       "华南预计共计2.70000001元", "华南共计2.70000001元，预计继续增长",
                       "华南共计2.70000001元且同比增长10%", "华南共计2.70000001元但未核实", ""):
            with self.subTest(clause=clause):
                self.assertFalse(self.check("华东合计2.7元，" + clause)["allowed"])

    def test_host_missing_or_invalid_summary(self):
        self.assertFalse(ff.inspect_summary(self.policy, {}, b"East totaled 2 CNY.")["allowed"])
        self.assertFalse(ff.inspect_summary(self.policy, self.sources, b"\xff")["allowed"])


@unittest.skipUnless(STUDIO, "Studio extra required")
class FinalFiles(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)/"companions"
        ff.create_example(POLICY, self.folder)

    def check(self, **kwargs):
        return ff.inspect_files(POLICY, BUNDLE, self.folder, **kwargs)

    def test_cli_round_trip_and_hash_linkage(self):
        result = subprocess.run([sys.executable, "-B", "-m", "omniagent.final_files",
                                 "--policy", str(POLICY), "--bundle", str(BUNDLE),
                                 "--final", str(self.folder)], check=True, capture_output=True)
        receipt = json.loads(result.stdout)
        self.assertTrue(receipt["allowed"])
        self.assertEqual(len(receipt["page_rgb_sha"]), 64)
        self.assertEqual(len(receipt["files_sha"]) + len(receipt["final_sha"]), 7)
        self.assertEqual(self.check(expected_task_sha="stale")["code"], "TASK_CHANGED")
        with self.assertRaises(FileExistsError):
            ff.create_example(POLICY, self.folder)

    def test_original_bundle_still_required(self):
        copy = self.folder.parent / "bundle"
        shutil.copytree(BUNDLE, copy)
        (copy/"report.csv").write_text("Nothing to see", encoding="utf8")
        receipt = ff.inspect_files(POLICY, copy, self.folder)
        self.assertFalse(receipt["allowed"])
        self.assertEqual(receipt["issues"][0]["file"], "report.csv")

    def test_extra_and_missing_files(self):
        (self.folder/"revised.csv").write_bytes(b"Final")
        self.assertFalse(self.check()["allowed"])
        (self.folder/"revised.csv").unlink()
        (self.folder/"report.xlsx").unlink()
        self.assertFalse(self.check()["allowed"])

    def test_read_back_reports_independent_mistakes(self):
        from openpyxl import load_workbook
        from docx import Document
        path = self.folder/"report.xlsx"
        book = load_workbook(path)
        book.active["B2"] = "=2.7"
        book.save(path)
        path = self.folder/"report.docx"
        doc = Document(path)
        doc.add_paragraph("North totaled 1 USD.")
        doc.save(path)
        path = self.folder/"report.pdf"
        path.write_bytes(path.read_bytes().replace(b"East", b"West"))
        path = self.folder/"summary.txt"
        path.write_bytes(b"East totaled 2.7 CNY.")
        receipt = self.check()
        self.assertFalse(receipt["allowed"])
        self.assertEqual({issue["file"] for issue in receipt["issues"]}, set(ff._NAMES))

    def test_pdf_occlusion_despite_correct_text(self):
        from examples.final_files.evaluate import overlay
        path = self.folder/"report.pdf"
        path.write_bytes(overlay(path.read_bytes()))
        self.assertEqual(self.check()["code"], "PDF_RENDER_MISMATCH")

    def test_visible_layout_required(self):
        from openpyxl import load_workbook
        from docx import Document
        path = self.folder/"report.xlsx"
        book = load_workbook(BytesIO(path.read_bytes()))
        book.active.column_dimensions["B"].hidden = True
        book.save(path)
        path = self.folder/"report.docx"
        doc = Document(path)
        doc.paragraphs[1].runs[0].font.hidden = True
        doc.save(path)
        self.assertEqual([issue["code"] for issue in self.check()["issues"]],
                         ["OFFICE_PROFILE", "OFFICE_PROFILE"])

    def test_double_snapshot_and_dependency_unavailable(self):
        first = ff._final_snapshot(self.folder)
        with patch.object(ff, "_final_snapshot", side_effect=[first, {}]):
            self.assertEqual(self.check()["code"], "CHANGED_DURING_CHECK")
        with patch.object(ff, "_check_pdf", side_effect=ImportError):
            self.assertEqual(self.check()["code"], "MISSING_DEPENDENCY")
        (self.folder/"report.pdf").write_bytes(b"broken")
        (self.folder/"report.xlsx").write_bytes(b"broken")
        self.assertFalse(self.check()["allowed"])
