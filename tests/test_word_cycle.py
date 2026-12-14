"""Keep a real Word base through changes in the underlying spreadsheet."""
from base64 import b64encode, b64decode
from io import BytesIO
import unittest
from zipfile import ZipFile
from docx import Document
from studio import revision

class WordCycle(unittest.TestCase):
    def setUp(self):
        doc=Document()
        doc.add_paragraph('华东一季度销售额为120万元[R3]。')
        doc.add_paragraph().add_run('华南一季度销售额为90万元[R2]。').bold=True
        doc.add_paragraph('增长主要来自新客户。')
        buf=BytesIO()
        doc.save(buf)
        self.original=buf.getvalue()
        self.text=revision.read_docx(self.original)

    def carry(self, base, old, text):
        return revision.word_base(dict(docx=b64encode(base).decode(), text=old, revised=text, carry=True))

    def test_three_periods_keep_style_without_stacking_audit_footers(self):
        body=self.text
        data=self.original
        for number in ('80','85','76'):
            newbody=self.text.replace('R3','R1').replace('90',number)
            status=self.carry(data,body,newbody)
            self.assertEqual(status['mode'],'preserved')
            self.assertTrue(status['verified'])
            base=b64decode(status['docx'])
            self.assertEqual(revision.read_docx(base),newbody)
            doc=Document(BytesIO(base))
            self.assertTrue(doc.paragraphs[1].runs[0].bold)
            self.assertFalse(doc.sections[0].footer.paragraphs[0].text)
            data,body=base,newbody
        self.assertEqual(revision.read_docx(self.original),self.text)
        raw=revision.bundle(body,body,[],docx=data,metadata={'complete':False})
        with ZipFile(BytesIO(raw)) as z:
            self.assertEqual(z.read('原始报告.docx'),data)
            footer=Document(BytesIO(z.read('修订后报告.docx'))).sections[0].footer
            self.assertEqual(sum('需复核' in p.text for p in footer.paragraphs),1)

    def test_unaligned_rebuild_never_supplied_as_preserved(self):
        r=self.carry(self.original,self.text,self.text+'\nextra')
        self.assertEqual(r['mode'],'rebuilt')
        self.assertNotIn('docx',r)
        with self.assertRaises(ValueError):self.carry(self.original,'different',self.text)

    def test_preview_only_and_unchanged(self):
        r=revision.word_base(dict(docx=b64encode(self.original).decode(),text=self.text,revised=self.text))
        self.assertTrue(r['verified'])
        self.assertNotIn('docx',r)
        self.assertEqual(self.original,b64decode(self.carry(self.original,self.text,self.text)['docx']))
        with self.assertRaises(ValueError):
            revision.word_base(dict(docx='x',text=self.text,revised=self.text))
