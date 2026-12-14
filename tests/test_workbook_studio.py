"""Verify that suggested spreadsheet evidence points to actual observed cells."""
from hashlib import sha256
from io import BytesIO
import unittest

from studio.workbook import read_source
from studio.desk import process

try:
    import openpyxl
except ImportError:
    openpyxl = None


@unittest.skipUnless(openpyxl, 'Studio Excel extra')
class WorkbookEvidenceTests(unittest.TestCase):
    def book(self, *, header='利润'):
        wb = openpyxl.Workbook()
        sheet = wb.active
        sheet.title = '经营'
        sheet.append([])
        sheet.append(['地区', '季度', '销售额', header, '单位', '占比'])
        sheet.append([])
        sheet.append(['华东', '一季度', 120, '=C4/6', '万元', 0.125])
        sheet['F4'].number_format = '0.0%'
        sheet.append(['华南', '一季度', 80, '#DIV/0!', '万元', None])
        hidden = wb.create_sheet('旧表')
        hidden.append(['地区','季度','销售额','利润','单位'])
        hidden.append(['华东','一季度',150,21,'万元'])
        hidden.sheet_state = 'hidden'
        wb.create_sheet('空表')
        raw = BytesIO()
        wb.save(raw)
        wb.close()
        return raw.getvalue()

    def test_worksheet_digest_lines_and_errors(self):
        raw = self.book()
        source, = read_source(raw, '报告.xlsx')
        self.assertEqual(source['sha'], sha256(raw).hexdigest())
        self.assertEqual(source['lines'], [4,5])
        self.assertEqual(source['rows'][0][3:], ['N/A','万元','12.5%'])
        self.assertEqual(source['rows'][1][3], 'N/A')
        self.assertEqual(source['formulas'], {'D4':'=C4/6','D5':'#DIV/0!'})
        self.assertEqual(len(source['warnings']), 2)

    def test_nonliteral_never_verifies(self):
        source, = read_source(self.book(), '报告.xlsx')
        data = dict(source=source, rule=dict(keys=[0,1], value=2, values=[2,3], unit=4),
                    text='华东一季度销售额为120万元 [R1]。华东一季度利润为20万元 [R1]。')
        result = process(data)
        self.assertFalse(result['complete'])
        sales, profit = result['entries']
        self.assertEqual(sales['status'], 'MATCH')
        self.assertEqual(sales['dependencies'][0]['cell'], 'C4')
        self.assertNotEqual(profit['status'], 'MATCH')
        self.assertEqual(profit['dependencies'][0]['formula'], '=C4/6')

    def test_nonliteral_header_is_rejected(self):
        with self.assertRaisesRegex(ValueError, '表头'):
            read_source(self.book(header='=A1'), '报告.xlsx')
