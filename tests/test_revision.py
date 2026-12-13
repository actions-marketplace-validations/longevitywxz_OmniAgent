import hashlib
import json
import unittest
from io import BytesIO
from zipfile import ZipFile

from studio.revision import bundle, read_docx

try:
    import openpyxl
    from docx import Document
except ImportError:
    Document = None


def raw(doc):
    f = BytesIO()
    doc.save(f)
    return f.getvalue()


def unpack(data):
    with ZipFile(BytesIO(data)) as z:
        return {k: z.read(k) for k in z.namelist()}


@unittest.skipUnless(Document, 'Install the studio extra')
class RevisionTests(unittest.TestCase):
    def test_review_notice_survives_forwarding_and_refreshes(self):
        doc = Document()
        doc.add_paragraph('原文')
        doc.sections[0].footer.paragraphs[0].text = 'Keep me'
        doc.sections[0].different_first_page_header_footer = True
        source = raw(doc)
        def export(raw_doc, done):
            return unpack(bundle('原文','原文',[],docx=raw_doc,
                metadata={'complete':done,'pending':int(not done),'human':0,'unparsed':[]}))
        first = export(source,False)
        self.assertEqual(source,first['原始报告.docx'])
        info = json.loads(first['核验结果.json'])
        self.assertTrue({'code','status','recheck'} <= info['export']['fields'].keys())
        for done in [False,False,True]:
            first = export(first['修订后报告.docx'],done)
            self.assertEqual(read_docx(first['修订后报告.docx']),'原文')
            section = Document(BytesIO(first['修订后报告.docx'])).sections[0]
            self.assertEqual(section.footer.paragraphs[0].text,'Keep me')
            for footer in (section.footer,section.first_page_footer):
                text = ' '.join(p.text for p in footer.paragraphs)
                self.assertEqual(text.count('OmniAgent'),1)
                self.assertEqual('需复核' in text,not done)

    def test_preserve_document(self):
        doc = Document()
        doc.add_heading('销售分析',1)
        p = doc.add_paragraph()
        p.add_run('华东销售额')
        p.add_run('120').bold = True
        p.add_run('万元 [R2]。').italic = True
        table = doc.add_table(1,2)
        table.cell(0,0).text = '华南'
        table.cell(0,1).text = '90'
        doc.add_paragraph('未覆盖。')
        doc.sections[0].header.paragraphs[0].text = 'Confidential'
        source = raw(doc)
        old = read_docx(source)
        self.assertEqual(old,'销售分析\n华东销售额120万元 [R2]。\n华南\n90\n未覆盖。')
        new = old.replace('R2','R1').replace('90','80')
        data = unpack(bundle(old,new,[],docx=source,metadata={'rechecked':False}))
        self.assertEqual(set(data),{'原始报告.docx','修订后报告.docx','修改记录.html','证据明细.xlsx','核验结果.json'})
        self.assertEqual(source,data['原始报告.docx'])
        revised = data['修订后报告.docx']
        self.assertEqual(read_docx(revised),new)
        fixed = Document(BytesIO(revised))
        self.assertTrue(fixed.paragraphs[1].runs[1].bold)
        self.assertTrue(fixed.paragraphs[1].runs[2].italic)
        self.assertEqual(fixed.tables[0].cell(0,1).text,'80')
        self.assertEqual(fixed.sections[0].header.paragraphs[0].text,'Confidential')
        result = json.loads(data['核验结果.json'])
        self.assertEqual(result['metadata'],{'rechecked':False})
        info = result['export']
        self.assertEqual(info['mode'],'preserved')
        self.assertTrue(info['text_verified'])
        self.assertEqual(info['original_sha256'], hashlib.sha256(source).hexdigest())
        self.assertEqual(info['revised_sha256'], hashlib.sha256(revised).hexdigest())

    def test_plain_and_escaped(self):
        old = '=4+2\n<script>problem()</script>\n主体'
        new = old.replace('主体','修订')
        row = dict(original='=4+2',revised='=6',status='REVIEW',reason='<script>1</script>',
                   ref='R1', source='中文.csv', reviewer='王',note='未确认',custom={'a':2})
        data = unpack(bundle(old,new,[row],metadata={'recheck':'MISMATCH'}))
        self.assertEqual(read_docx(data['原始报告.docx']),old)
        self.assertEqual(read_docx(data['修订后报告.docx']),new)
        page = data['修改记录.html'].decode()
        self.assertNotIn('<script>',page)
        self.assertIn('&lt;script&gt;',page)
        self.assertIn('REVIEW',page)
        self.assertIn('MISMATCH',page)
        book = openpyxl.load_workbook(BytesIO(data['证据明细.xlsx']))
        cells = [c for r in book.active for c in r]
        self.assertNotIn('f',[c.data_type for c in cells])
        self.assertIn('=4+2',[c.value for c in cells])
        self.assertIn('未确认',[c.value for c in cells])
        result = json.loads(data['核验结果.json'])
        self.assertEqual(result['entries'],[row])
        self.assertEqual(result['export']['mode'],'plain')

    def test_changed_paragraph_structure(self):
        doc = Document()
        doc.add_heading('标题',1)
        source = raw(doc)
        data = unpack(bundle('标题','标题\n第二段',[],docx=source))
        self.assertEqual(read_docx(data['修订后报告.docx']),'标题\n第二段')
        info = json.loads(data['核验结果.json'])['export']
        self.assertEqual(info['mode'],'rebuilt')
        self.assertTrue(info['notice'])
        self.assertIn(info['notice'],data['修改记录.html'].decode())

    def test_split_run_and_line_break(self):
        doc = Document()
        p = doc.add_paragraph('  Sales\tA\n')
        p.add_run('1').italic = True
        p.add_run('2.45').bold = True
        p.add_run(' [R').italic = True
        p.add_run('1]  ')
        source = raw(doc)
        old = '  Sales\tA\n12.45 [R1]  '
        new = '  Sales\tA\n9.842 [R112]  '
        self.assertEqual(read_docx(source),old)
        data = unpack(bundle(old,new,[],docx=source))
        self.assertEqual(read_docx(data['修订后报告.docx']),new)
        self.assertEqual(json.loads(data['核验结果.json'])['export']['mode'],'preserved')

    def test_workbook_keeps_structured_evidence_and_uncovered_text(self):
        row = dict(original='A 20 [R2]',revised='A 20 [R1]',status='SEMANTIC_REVIEW',
                   recheck='SEMANTIC_REVIEW',unit_state='UNRESOLVED',before_ref='R2',ref='R1',
                   fields=[dict(column='amount',claim='20',raw='20',state='MATCH')],
                   dependencies=[dict(name='Data.csv',ref='R1',line=2,sha='source digest',relation='SELECTED')])
        meta = dict(complete=False,verified=0,human=0,pending=1,
                    unparsed=[dict(line=2,text='Overall good',reason='unverified')])
        data=unpack(bundle('A 20 [R2]\nOverall good','A 20 [R1]\nOverall good',[row],metadata=meta))
        wb = openpyxl.load_workbook(BytesIO(data['证据明细.xlsx']))
        for name, value in (('逐字段核对','amount'),('来源关联','source digest'),('未覆盖','Overall good')):
            self.assertIn(value,[c.value for r in wb[name] for c in r])
        html = data['修改记录.html'].decode()
        self.assertIn('UNRESOLVED',html)
        self.assertIn('未覆盖 1',html)

    def test_same_text_preserves_bytes_and_long_values(self):
        doc = Document()
        doc.add_paragraph('Same')
        source = raw(doc)
        note = '=ERROR'+('X'*34000)
        data = unpack(bundle('Same','Same',[dict(note=note)],docx=source))
        self.assertEqual(data['修订后报告.docx'],source)
        wb = openpyxl.load_workbook(BytesIO(data['证据明细.xlsx']))
        chunks = [r[2] for r in list(wb['长字段'].values)[1:]]
        self.assertEqual(''.join(chunks),note)

    def test_preserve_page_break_and_merged_table(self):
        from docx.enum.text import WD_BREAK
        doc = Document()
        a = doc.add_paragraph('Before').add_run()
        a.add_break(WD_BREAK.PAGE)
        a.add_text(' on next page')
        table = doc.add_table(1,2)
        table.cell(0,0).merge(table.cell(0,1)).text='One'
        source = raw(doc)
        self.assertEqual(read_docx(source),'Before on next page\nOne')
        data = unpack(bundle(read_docx(source),'After on next page\nTwo',[],docx=source))
        self.assertEqual(json.loads(data['核验结果.json'])['export']['mode'],'preserved')
        self.assertIn(b'w:type="page"',unpack(data['修订后报告.docx'])['word/document.xml'])

    def test_reject_mismatched_or_invalid_input(self):
        doc = Document()
        doc.add_paragraph('right')
        source=raw(doc)
        with self.assertRaises(ValueError):
            bundle('wrong','wrong',[],docx=source)
        for bad in (b'', b'INVALID', None):
            with self.assertRaises(ValueError):
                read_docx(bad)
        for bad in ([1],None, [{'x':float('nan')}]):
            with self.assertRaises(ValueError):
                bundle('right','right',bad)
        with self.assertRaises(ValueError):
            bundle('A','A\x00',[])
