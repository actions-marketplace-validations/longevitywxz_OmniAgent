from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from studio.revision import bundle, read_docx

try:
    from docx import Document
    from docx.oxml.ns import qn
    from openpyxl import load_workbook
except ImportError:
    Document = None


def save(doc):
    data = BytesIO()
    doc.save(data)
    return data.getvalue()


def inspect_tracking(raw, accept):
    # Independent WordprocessingML projection for this test fixture.
    doc = Document(BytesIO(raw))
    lines=[]
    for p in doc.element.body.iter(qn('w:p')):
        pieces=[]
        for n in p.iter():
            if any(a.tag==qn('w:del' if accept else 'w:ins') for a in n.iterancestors()):
                continue
            if n.tag in [qn('w:t'),qn('w:delText')]:
                pieces.append(n.text or '')
            if n.tag==qn('w:tab'):
                pieces.append('\t')
            if n.tag==qn('w:br'):
                pieces.append('\n')
        lines.append(''.join(pieces))
    return '\n'.join(lines)


ORIGINAL='华东一季度 120 万元 [R2]。'
REVISED=ORIGINAL.replace('R2','R1')
ENTRIES=[dict(original=ORIGINAL,revised=REVISED,changed=True,code='CITATION_KEY_MISMATCH',
              status='SEMANTIC_REVIEW',recheck='SEMANTIC_REVIEW')]
META=dict(complete=False, numbersOnly=True, unparsed=[{'text':'趋势判断'}],
          insights=dict(calculations=[dict(status='MISMATCH',formula='(120-100)/100',result=20,unit='%')],
                        conflicts=[dict(metric='销售额',reason='报告互相冲突')]))


@unittest.skipUnless(Document,'Studio extra required')
class ExportFormats(unittest.TestCase):
    def export(self, fmt):
        return bundle(ORIGINAL,REVISED,ENTRIES,metadata=META,format=fmt)

    def test_tracked_run_styles_footers_and_table(self):
        doc=Document()
        p=doc.add_paragraph('华东\t')
        p.add_run('120').bold=True
        p.add_run('万元 [R2]。').italic=True
        doc.add_table(1,1).cell(0,0).text='90'
        doc.sections[0].footer.paragraphs[0].text='Confidential'
        source=save(doc)
        old=read_docx(source)
        new=old.replace('120','110').replace('90','80').replace('R2','R1')
        data=bundle(old,new,[],docx=source,metadata=META,format='tracked')
        tracked=Document(BytesIO(data))
        self.assertEqual(read_docx(data),new)
        self.assertEqual(inspect_tracking(data,True),new)
        self.assertEqual(inspect_tracking(data,False),old)
        self.assertEqual(len(tracked.tables),1)
        body=tracked.element.body
        ins=list(body.iter(qn('w:ins')))
        deleted=list(body.iter(qn('w:del')))
        self.assertEqual(len(ins),3)
        self.assertEqual(len(deleted),3)
        self.assertEqual(len({a.get(qn('w:id')) for a in ins+deleted}),6)
        self.assertTrue(all(a.get(qn('w:author'))=='OmniAgent' for a in ins+deleted))
        self.assertTrue(list(ins[0].iter(qn('w:b'))))
        self.assertTrue(list(ins[1].iter(qn('w:i'))))
        self.assertTrue(list(deleted[0].iter(qn('w:delText'))))
        footer='\n'.join(p.text for p in tracked.sections[0].footer.paragraphs)
        for label in ('Confidential','需复核','仅核数值','冲突提示'):
            self.assertIn(label,footer)
        forwarded=bundle(new,new+'！',[],docx=data,format='tracked')
        self.assertEqual(read_docx(forwarded),new+'！')
        self.assertEqual(inspect_tracking(forwarded,False),new)
        clean=bundle(new,new,[],docx=data,format='docx')
        self.assertEqual(read_docx(clean),new)
        self.assertFalse(list(Document(BytesIO(clean)).element.body.iter(qn('w:ins'),qn('w:del'))))

    def test_insert_delete_and_structural_fallback(self):
        for old,new in [('','新稿'),('原稿',''),('报告A','报告A\n新增段落'),('甲\n乙','乙'),('未改','未改')]:
            with self.subTest(old=old,new=new):
                raw=bundle(old,new,[],format='tracked')
                self.assertEqual(read_docx(raw),new)
                self.assertEqual(inspect_tracking(raw,False),old)
                self.assertEqual(inspect_tracking(raw,True),new)

    def test_single_outputs_retain_scope_and_insights(self):
        self.assertEqual(read_docx(self.export('docx')),REVISED)
        doc=Document(BytesIO(self.export('docx')))
        self.assertIn('仅核数值',doc.sections[0].footer.paragraphs[-1].text)
        data=json.loads(self.export('json'))
        self.assertEqual(data['metadata'],META)
        self.assertIn('引用错误 0 项',data['export']['summary'][1])
        self.assertTrue(data['export']['text_verified'])
        book=load_workbook(BytesIO(self.export('xlsx')))
        self.assertEqual(book['计算复核']['D2'].value,'(120-100)/100')
        self.assertEqual(book['冲突提示']['A2'].value,'销售额')
        with ZipFile(BytesIO(self.export('zip'))) as z:
            self.assertEqual(len(z.namelist()),5)
            self.assertEqual(json.loads(z.read('核验结果.json'))['metadata'],META)

    def test_chinese_pdf_readback(self):
        try:
            import pdfplumber
            import pypdfium2
        except ImportError:
            self.skipTest('PDF readers required')
        data=self.export('pdf')
        self.assertTrue(data.startswith(b'%PDF'))
        with pdfplumber.open(BytesIO(data)) as doc:
            self.assertEqual(len(doc.pages),1)
            text=doc.pages[0].extract_text()
        with pypdfium2.PdfDocument(data) as doc:
            page=doc[0]
            self.assertTrue(page.render().width>500)
            alternate=page.get_textpage().get_text_range()
        for content in (text,alternate):
            for label in ('核验摘要','需复核','仅核数值','未覆盖','趋势判断','计算复核','销售额','20'):
                self.assertIn(label,content)

    def test_coordinates_use_physical_rows_and_formulas_remain_text(self):
        rows=[dict(name='销售.xlsx',sheet='表1',primary=True,line=4,formula='=SUM(C1:C3)'),
              dict(name='other.xlsx',primary=False,line=5),dict(name='sales.csv',primary=True,line=2)]
        entries=[dict(value_col=2,metric='销售额',dependencies=rows)]
        data=bundle('A','A',entries,format='xlsx')
        cells=load_workbook(BytesIO(data))['来源关联']
        self.assertEqual(cells['K2'].value,'C4')
        self.assertIsNone(cells['K3'].value)
        self.assertIsNone(cells['K4'].value)
        self.assertEqual(cells['L2'].value,'=SUM(C1:C3)')
        self.assertEqual(cells['L2'].data_type,'s')

    def test_reject_invalid_input(self):
        for fmt in ('zip','docx','tracked','json','pdf','xlsx'):
            with self.assertRaises(ValueError):
                bundle('different','new',[],docx=self.export('docx'),format=fmt)
        with self.assertRaises(ValueError):
            self.export('png')
