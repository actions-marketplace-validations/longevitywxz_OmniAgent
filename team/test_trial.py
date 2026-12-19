from datetime import date
import unittest
from .trial import COLUMNS, summarize


class Trial(unittest.TestCase):
    def test_pairs(self):
        a=dict(zip(COLUMNS,'p1,developer,BA,workflow,manual,80,10,1,0,0,0,,2026-12-30'.split(',')))
        b=dict(a,method='assisted',elapsed_s='60')
        now=date(2026,12,19)
        self.assertEqual(summarize([a,b],now)['median_saved_seconds'],20)
        self.assertIsNone(summarize([a],now)['median_saved_seconds'])
        bad=dict(b,correct='0',false_accept='1')
        score=summarize([a,bad],now)
        self.assertEqual(score['groups']['developer']['assisted']['false_accept'],1)
        self.assertIsNone(score['median_saved_seconds'])
        for rows in ([a,a],[dict(a,consent_expires='2025-12-31')],[dict(a,note='extra')]):
            with self.assertRaises(ValueError):
                summarize(rows,now)
