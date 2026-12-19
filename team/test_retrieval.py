import math
import unittest

from team.retrieval import search


def doc(text, key="x", title="手册"):
    return {"id": key, "title": title, "text": text}


class RetrievalTests(unittest.TestCase):
    def test_chinese_and_offsets(self):
        rows = [doc("🗓️ 前言。\n　东区2025年销售额为125万元。\r\n年度结算。")]
        result = search(rows, "请问东区2025年的销售额是多少？")
        hit = result["hits"][0]
        self.assertEqual(hit["text"], "东区2025年销售额为125万元。")
        self.assertIn(hit["text"], result["answer"])
        self.assertEqual(rows[0]["text"][hit["start"]:hit["end"]], hit["text"])

    def test_english(self):
        rows = [doc("Returns are on hold.", "old"), doc("Return requests accepted. Returns expire in 14 days.", "new")]
        result = search(rows, "When do returns expire?")
        self.assertEqual(result["hits"][0]["text"], "Returns expire in 14 days.")
        self.assertEqual(result["hits"][0]["id"], "new")
        self.assertTrue(math.isfinite(result["hits"][0]["score"]))

    def test_refusal(self):
        for question in ("北区2024年净利润", "东区2023年销售额", "是什么？", "What is the refund amount?", "v3.5"):
            self.assertFalse(search([doc("东区2024年销售额100万元。版本 v3.51。")], question)["hits"], question)
        self.assertFalse(search([], "销售")["hits"])
        self.assertFalse(search([doc("无关正文", title="保修期")], "保修期")["hits"])

    def test_identity_and_conflicting_sources(self):
        rows = [doc("A 公司销售额为 10。"), doc("B 公司销售额为 20。", "y"), doc("A 公司销售额为 30。", "z")]
        hits = search(rows, "A 公司销售额")["hits"]
        self.assertEqual({h["id"] for h in hits}, {"x", "z"})

    def test_no_stale_cache(self):
        q = "项目预算"
        self.assertIn("200", search([doc("项目预算200万元。")], q)["answer"])
        self.assertNotIn("200", search([doc("项目预算700万元。")], q)["answer"])
        self.assertEqual(search([], q)["hits"], [])

    def test_overlap_and_replay(self):
        row = doc("前" * 378 + "。海外团队办公津贴是15元。" + "后" * 300)
        got = search([row], "办公津贴")
        self.assertEqual(len(got["hits"]), 1)
        self.assertEqual(got["hits"][0]["text"], "海外团队办公津贴是15元。")
        self.assertEqual(got, search([row], "办公津贴"))

    def test_numbers_at_window_boundary(self):
        row = doc("前" * 378 + "。销售额12000万元。")
        result = search([row], "销售额")
        self.assertEqual([h["text"] for h in result["hits"]], ["销售额12000万元。"])

    def test_reject_changing_subject(self):
        row = doc("东区2024年第二季度财务营业收入达20亿元。")
        self.assertFalse(search([row], "西区2024年第二季度财务营业收入")["hits"])

    def test_dont_answer_with_repeated_question(self):
        self.assertFalse(search([doc("销售目标是多少？")], "销售目标是多少？")["hits"])

    def test_bounds(self):
        for rows, q in [([doc("x", str(i)) for i in range(31)], "foo"),
                        ([doc("x" * 32001)], "foo"), ([doc("a"), doc("b")], "x"),
                        ([], " "), ([], "x" * 257), ([doc(None)], "foo")]:
            with self.assertRaises(ValueError):
                search(rows, q)

    def test_offline_embedder(self):
        calls = []

        def embed(batch):
            calls.append(len(batch))
            return [[1.0, float("green" in x or "forest" in x)] for x in batch]

        result = search([doc("The forest is green.")], "forest", embed=embed)
        self.assertTrue(calls)
        self.assertIn("green", result["answer"])
        with self.assertRaises(ValueError):
            search([doc("hello")], "hello", embed=lambda texts: [[float("nan")]] * len(texts))
