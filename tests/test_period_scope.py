import json
import unittest
from io import BytesIO
from zipfile import ZipFile
from docx import Document
from studio.desk import process


class CoverageTests(unittest.TestCase):
    def check(self,text,**extra):
        return process(dict(source=dict(name='s.csv',columns=['区域','销量','单位'],
                   rows=[['华南','80','件'],['华东','90','件']]),
                   rule=dict(keys=[0],value=1,unit=2),text=text,**extra))

    a='华南销量为80件[R1]。'
    b='华东销量为90件[R2]。'

    def test_reordering_preserves_scope_but_removing_a_claim_does_not(self):
        first=self.check(self.a+self.b)['inventory']
        same=self.check(self.b+self.a,priorInventory=first)
        self.assertTrue(same['complete'])
        partial=self.check(self.a,priorInventory=first)
        self.assertEqual(partial['verified'],1)
        self.assertFalse(partial['complete'])
        self.assertEqual(partial['unresolved_count'],1)
        self.assertEqual(partial['scopeGap'],{'claims':1,'uncovered':0})
        self.assertNotIn('华南',json.dumps(first,ensure_ascii=False))

    def test_deleted_unverified_sentence_is_not_a_pass_in_zip(self):
        first=self.check(self.b+'增长主要依靠广告。')['inventory']
        result=self.check(self.b,priorInventory=first,action='bundle')
        with ZipFile(BytesIO(result)) as z:
            m=json.loads(z.read('核验结果.json'))['metadata']
            self.assertFalse(m['complete'])
            self.assertEqual(m['scopeGap']['uncovered'],1)
            footer=Document(BytesIO(z.read('修订后报告.docx'))).sections[0].footer
            self.assertTrue(any('上期' in p.text and '需复核' in p.text for p in footer.paragraphs))

    def test_duplicate_counts_are_conserved(self):
        first=self.check(self.b+self.b)['inventory']
        self.assertEqual(self.check(self.b,priorInventory=first)['scopeGap']['claims'],1)
        with self.assertRaises(ValueError):self.check(self.b,priorInventory={'claims':[]})
