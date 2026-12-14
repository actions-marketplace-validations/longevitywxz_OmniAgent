"""Read workbook coordinates for Studio. Formula text is never an observed value."""
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

from omniagent.intake import MAX_FILE, _sheet, read_file


def read_source(raw, name):
    if not name.lower().endswith('.xlsx'):
        return read_file(raw, name)
    if not raw or len(raw) > MAX_FILE:
        raise ValueError('Excel 文件为空或超过 32 MiB。')
    try:
        from openpyxl import load_workbook
        with ZipFile(BytesIO(raw)) as archive:
            if sum(i.file_size for i in archive.infolist()) > 96 * 1024**2:
                raise ValueError('Excel 解压后超过 96 MiB。')
        wb = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
        items = []
        warnings = []
        digest = sha256(raw).hexdigest()
        try:
            if len(wb.worksheets) > 120:
                raise ValueError('工作表超过 120 张。')
            for sheet in wb:
                if sheet.sheet_state != 'visible':
                    warnings.append(sheet.title + ' · 隐藏表未读取 / hidden')
                    continue
                records, formulas = [], {}
                if (sheet.max_column or 0)>32 or (sheet.max_row or 0)>100000:
                    raise ValueError('请拆分过宽或过长的 Excel 工作表。')
                for n,row in enumerate(sheet.rows, 1):
                    values = []
                    if n > 100000 or len(row)>32:
                        raise ValueError('请拆分过宽或过长的 Excel 工作表。')
                    for cell in row:
                        v = cell.value
                        if cell.data_type in ('f','e'):
                            formulas[cell.coordinate] = str(v)
                            v = 'N/A'
                        elif isinstance(v, (int,float)) and not isinstance(v,bool) and '%' in cell.number_format:
                            v = format((Decimal(str(v))*100).normalize(), 'f') + '%'
                        values.append(v)
                    if any(x is not None and str(x).strip() for x in values):
                        records.append((n,values))
                    if len(records)>2001:
                        raise ValueError('每张表最多 2000 条记录。')
                if len(records)<2:
                    warnings.append(sheet.title+' · 无数据记录 / empty')
                    continue
                if any(int(''.join(filter(str.isdigit,k)))==records[0][0] for k in formulas):
                    raise ValueError('表头不得包含公式或错误。')
                value = _sheet(sheet.title, records)
                items.append(dict(value,name=name,sha=digest,formulas=formulas))
        finally:
            wb.close()
        if not items:
            raise ValueError('没有可用的可见工作表。')
        items[0]['warnings']=warnings
        if len(json.dumps(items,ensure_ascii=False).encode())>16*1024**2:
            raise ValueError('解析结果过大，请拆分原始表格。')
        return items
    except ImportError as exc:
        raise ValueError('请安装 Studio 的 Excel 读取依赖。') from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('无法读取 Excel 文件。') from exc
