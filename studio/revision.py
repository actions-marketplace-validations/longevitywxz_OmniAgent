"""Local, in-memory report exports. Verification decisions come from the caller."""
from bisect import bisect_right
from difflib import SequenceMatcher
from hashlib import sha256
from html import escape
from io import BytesIO
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile

from omniagent.intake import MAX_FILE
from .export_formats import details, pdf_summary, project, scope, summary, tracked

_FIELDS = {
    'original':'原始声明', 'revised':'修订声明', 'status':'核验状态', 'reason':'理由',
    'source':'证据来源', 'ref':'引用', 'expected':'依据值', 'actual':'声明值',
    'unit':'单位', 'reviewer':'复核人', 'note':'人工说明',
}
_CONTROL = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]')


def _text(value):
    if type(value) is not str or _CONTROL.search(value):
        raise ValueError('报告必须是有效的文本，不得包含不可打印的控制字符。')
    return value.replace('\r\n','\n').replace('\r','\n')


def _load(raw):
    from docx import Document
    if not isinstance(raw,bytes) or not 0 < len(raw) <= MAX_FILE:
        raise ValueError('Word 文件为空或超过 32 MiB。')
    try:
        with ZipFile(BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist()) > 96 * 1024**2:
                raise ValueError('Word 解压后超过 96 MiB。')
            if len(set(z.namelist())) != len(z.namelist()):
                raise ValueError('Word 包中存在重复部件。')
        return Document(BytesIO(raw))
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('无法解析 DOCX，请检查文件类型、完整性或加密设置。') from exc


def _paragraphs(doc):
    # Walk actual XML cells once, including nested tables and merged cells.
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    excluded = {qn('w:txbxContent'),qn('w:del'),qn('w:moveFrom')}
    for element in doc.element.body.iter(qn('w:p')):
        if not any(a.tag in excluded for a in element.iterancestors()):
            yield Paragraph(element,doc)


def read_docx(raw:bytes) -> str:
    """Body paragraphs, including paragraphs inside tables, in document order."""
    return '\n'.join(p.text for p in _paragraphs(project(_load(raw))))


def _plain(text):
    from docx import Document
    doc = Document()
    for line in text.split('\n'):
        doc.add_paragraph(line)
    target = BytesIO()
    doc.save(target)
    return target.getvalue()


def _replace(nodes, old, new):
    """Redistribute edits over original XML text nodes without replacing entire runs."""
    if old == new:
        return True
    if not nodes:
        return False
    ends = []
    size = 0
    for node in nodes:
        size += len(node.text or '')
        ends.append(size)
    parts = [''] * len(nodes)
    if old and new:
        # Avoid quadratic matching for long repetitive paragraphs.
        if len(old)*len(new) > 4_000_000:
            start = stop = 0
            while start < min(len(old),len(new)) and old[start] == new[start]:
                start += 1
            while stop < min(len(old),len(new))-start and old[-stop-1] == new[-stop-1]:
                stop += 1
            edits = [('equal',0,start,0,start),
                     ('replace',start,len(old)-stop,start,len(new)-stop),
                     ('equal',len(old)-stop,len(old),len(new)-stop,len(new))]
        else:
            edits = SequenceMatcher(None,old,new,autojunk=False).get_opcodes()
    else:
        edits = [('replace',0,len(old),0,len(new))]
    for kind, i, j, a, b in edits:
        if a == b:
            continue
        index = min(bisect_right(ends,i),len(nodes)-1)
        if kind != 'equal':
            parts[index] += new[a:b]
            continue
        while i < j:
            end = min(j,ends[index])
            parts[index] += old[i:end]
            i = end
            index += 1
    for node,text in zip(nodes,parts):
        if text != (node.text or ''):
            node.text = text
            if text[:1].isspace() or text[-1:].isspace():
                node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    return True


def _edit_paragraph(paragraph, new):
    from docx.oxml.ns import qn
    old = paragraph.text
    if old == new:
        return True
    if not old and not paragraph.runs:
        paragraph.add_run(new)
        return True
    # Leave tabs, line breaks, drawings and bookmarks in their original places.
    segments = [[]]
    for child in paragraph.iter_inner_content():
        for run in getattr(child,'runs',[child]):
            for node in run._r:
                if node.tag == qn('w:t'):
                    segments[-1].append(node)
                elif node.tag in (qn('w:tab'),qn('w:cr')) or (node.tag == qn('w:br') and str(node) == '\n'):
                    segments.append([])
    if re.findall('[\t\n]',old) != re.findall('[\t\n]',new):
        return False
    before = re.split('[\t\n]',old)
    after = re.split('[\t\n]',new)
    if len(segments) != len(before):
        return False
    for group,left,right in zip(segments,before,after):
        if ''.join(n.text or '' for n in group) != left or not _replace(group,left,right):
            return False
    return paragraph.text == new


def _preserve(doc, paragraphs, text):
    lines = text.split('\n')
    offset = 0
    for p in paragraphs:
        span = 1+p.text.count('\n')
        if offset+span > len(lines) or not _edit_paragraph(p,'\n'.join(lines[offset:offset+span])):
            return None
        offset += span
    if offset != len(lines):
        return None
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def _documents(original, revised, docx):
    if docx is None:
        return _plain(original),_plain(revised),'plain','从纯文本生成 Word，按换行分段。'
    from docx.oxml.ns import qn
    doc = _load(docx)
    had_edits = any(True for _ in doc.element.body.iter(qn('w:ins'),qn('w:del')))
    project(doc)
    paragraphs = list(_paragraphs(doc))
    if '\n'.join(p.text for p in paragraphs) != original:
        raise ValueError('上传的 Word 与核验原文不同。请重新读取原稿后核验。')
    updated = docx if original == revised and not had_edits else _preserve(doc,paragraphs,revised)
    if updated is None:
        return docx,_plain(revised),'rebuilt','段落或特殊内容发生变化。修订版已按纯文本重建，请核对版式、表格、图片及页眉页脚。'
    return docx,updated,'preserved','沿用 Word 原文结构；只对主文档段落及表格内的正文进行读回比对。请另行检查版式及其他对象。'


def word_base(data):
    """Prepare editable body text, without copying an audit decision into the next period."""
    import base64
    if not all(isinstance(data.get(k),str) for k in ('docx','text','revised')):
        raise ValueError('请提供 Word 原件、原文和修订正文。')
    docx=base64.b64decode(data['docx'],validate=True)
    old,new=_text(data['text']),_text(data['revised'])
    _,updated,mode,notice=_documents(old,new,docx)
    if read_docx(updated)!=new:
        raise ValueError('Word 读回与修订正文不一致，无法沿用。')
    result=dict(mode=mode,notice=notice,verified=True,base_sha=sha256(docx).hexdigest(),
                text_sha=sha256(new.encode()).hexdigest())
    if mode=='preserved' and data.get('carry') is True:
        result['docx']=base64.b64encode(updated).decode('ascii')
    return result


def _display(value):
    if isinstance(value,str):
        return value
    return json.dumps(value,ensure_ascii=False,allow_nan=False)


def _cells(entry):
    extra = {k:v for k,v in entry.items() if k not in _FIELDS}
    return [_display(entry.get(k,'')) for k in _FIELDS] + [_display(extra) if extra else '']


def _records(obj):
    if isinstance(obj,list):
        yield from (item for item in obj if isinstance(item,dict))


def _workbook(entries,rows,metadata,info):
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    book = Workbook(write_only=True)
    header_font = Font(color='FFFFFF',bold=True)
    header_fill = PatternFill('solid',fgColor='4338CA')
    wrap = Alignment(vertical='top',wrap_text=True)

    def append(sheet,values,header=False):
        cells = []
        for text in values:
            cell = WriteOnlyCell(sheet, value=text)
            cell.data_type = 's'  # Write even leading equals and Excel error literals as text.
            cell.alignment = wrap
            if header:
                cell.font = header_font
                cell.fill = header_fill
            cells.append(cell)
        sheet.append(cells)

    def create(name,titles,widths):
        sheet = book.create_sheet(name)
        sheet.freeze_panes = 'B2'
        for i,width in enumerate(widths,1):
            sheet.column_dimensions[get_column_letter(i)].width = width
        append(sheet,titles,True)
        return sheet

    sheet = create('证据明细',['序号',*_FIELDS.values(),'其他字段'],[9,42,42,18,38,24,14,18,18,14,18,30,38])
    sheet.auto_filter.ref = f'A1:M{len(rows)+1}'
    overview = create('导出说明',['项目','内容'],[28,88])
    # Excel cells have a length limit. Keep all content and order in a continuation sheet.
    more = None
    def bounded(text,key):
        nonlocal more
        text = _CONTROL.sub(lambda m: f'\\u{ord(m[0]):04x}',text)
        if len(text.encode('utf-16-le')) <= 65534:
            return text
        if more is None:
            more = create('长字段',['位置','分段','内容'],[24,10,100])
        for i in range(0,len(text),16000):
            append(more,[key,str(i//16000+1),text[i:i+16000]])
        return '见长字段工作表 '+key

    for i,row in enumerate(rows,2):
        append(sheet,[str(i-1),*(bounded(v,get_column_letter(j)+str(i)) for j,v in enumerate(row,2))])
    def add_detail(name,columns,detail_rows):
        page = create(name,list(columns),[max(16,min(54,len(k)*4)) for k in columns])
        n = 1
        for n,record in enumerate(detail_rows,2):
            append(page,[bounded(_display(record.get(key,'')),name+'!'+get_column_letter(j)+str(n))
                         for j,key in enumerate(columns.values(),1)])
        page.auto_filter.ref = f'A1:{get_column_letter(len(columns))}{n}'

    def entry_details(key):
        for n,entry in enumerate(entries,1):
            for line in _records(entry.get(key)):
                record = dict(line,entry=n)
                if key == 'dependencies':
                    record['metric'] = entry.get('metric','')
                    col, row = entry.get('value_col'), line.get('line')
                    is_book = str(line.get('name','')).lower().endswith(('.xlsx','.xls'))
                    if (is_book and line.get('primary') is True and not line.get('cell') and
                            type(col) is int and 0 <= col < 16384 and type(row) is int and row > 0):
                        record['cell'] = get_column_letter(col+1)+str(row)
                yield record

    add_detail('逐字段核对',{'声明序号':'entry','字段名称':'column','声明值':'claim','原始值':'raw','状态':'state'},
               entry_details('fields'))
    add_detail('来源关联',{'声明序号':'entry','来源文件名称':'name','工作表':'sheet','引用':'ref','原始行号':'line',
                           '关系':'relation','数值':'value','单位':'unit','来源文件 SHA256':'sha',
                           '指标':'metric','原表单元格':'cell','来源公式（文本）':'formula'},
               entry_details('dependencies'))
    add_detail('未覆盖',{'原文行号':'line','未核验的原文片段':'text','需人工复核的原因':'reason'},
               _records(metadata.get('unparsed')))
    calc, conflicts = details(metadata)
    if calc:
        add_detail('计算复核',{'行号':'line','原文':'text','状态':'status','公式':'formula','结果':'result',
                              '依据':'refs','说明':'reason'},calc)
    if conflicts:
        add_detail('冲突提示',{'指标':'metric','理由':'reason','相关原文':'items'},conflicts)
    for key,value in {**info,'metadata':metadata}.items():
        append(overview,[key,bounded(_display(value),key)])
    target = BytesIO()
    book.save(target)
    return target.getvalue()


def _html(entries,rows,metadata,info,original,revised):
    def table(items,keys):
        return ('<table><thead><tr>'+''.join('<th>'+escape(k)+'</th>' for k in keys) +
                '</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(c)+'</td>' for c in row)
                                               +'</tr>' for row in items)+'</tbody></table>')
    changes = [[str(i),row[0],row[1],row[2],_display(entry.get('recheck','')),
                _display(entry.get('unit_state','')),row[3],row[4],row[5],row[9],row[10]]
               for i,(entry,row) in enumerate(zip(entries,rows),1)]
    summary = table(changes,['序号','修订前','修订后','状态','重新核验','单位状态','理由','来源','引用','复核人','说明'])
    unparsed = [[_display(item.get(k,'')) for k in ('line','text','reason')]
                for item in _records(metadata.get('unparsed'))]
    uncovered = table(unparsed,['行号','原文片段','原因']) if unparsed else ''
    coverage = ''
    if 'unparsed' in metadata:
        open_key = 'unresolved_count' if 'unresolved_count' in metadata else 'pending'
        counts = '　'.join(f'{label} {escape(_display(metadata[key]))}'
                           for key,label in (('verified','证据匹配'),('human','人工确认'),(open_key,'待处理'))
                           if key in metadata)
        coverage = f'<p><strong>{counts}　未覆盖 {len(unparsed)}</strong></p>'
    style = """body{font:16px/1.65 system-ui;color:#0f172a;margin:4%;max-width:1280px}
    h1{color:#4338ca}table{border-collapse:collapse;width:100%}section{overflow:auto}
    th,td{border:1px solid #cbd5e1;vertical-align:top;text-align:left;padding:8px;min-width:5em}
    th{background:#eef2ff}td,pre{white-space:pre-wrap;overflow-wrap:anywhere}
    pre{padding:16px;background:#f8fafc}"""
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OmniAgent · 修改记录</title><style>{style}</style>
<h1>报告修改记录</h1><p>{escape(info['notice'])}</p>
<p>{escape(info.get('scope',''))}</p>
<p>{'<br>'.join(escape(line) for line in info.get('summary',[]))}</p>
<p>已读回比对修订版正文。请按逐项核验结果处理待确认、冲突和未覆盖内容。</p>
{coverage}<h2>逐项记录 · {len(rows)}</h2><section>{summary}</section>
{('<h2>未覆盖的原文片段</h2><section>'+uncovered+'</section>') if uncovered else ''}
<h2>修订版正文</h2><pre>{escape(revised)}</pre>
<details><summary>原稿正文</summary><pre>{escape(original)}</pre></details>
<h2>核验信息</h2><pre>{escape(json.dumps(metadata,ensure_ascii=False,indent=2))}</pre>
<details><summary>文件摘要</summary><pre>{escape(_display(info))}</pre></details></html>""".encode('utf8')


def _mark_revision(raw, complete, extra=''):
    """Carry scope on the revision, outside the body that will be read back."""
    from docx.shared import Pt
    from docx.enum.style import WD_STYLE_TYPE
    doc = _load(raw)
    style = 'OmniAgent Review Notice'
    if style not in doc.styles:
        doc.styles.add_style(style,WD_STYLE_TYPE.PARAGRAPH)
    message = ('所选项目匹配 / Selected checks matched' if complete else
               '需复核 / Review required')
    text = 'OmniAgent · ' + message + (' · '+extra if extra else '') + ' · 详见核验结果.json'
    seen = set()
    for section in doc.sections:
        footers = [section.footer]
        if section.different_first_page_header_footer:
            footers.append(section.first_page_footer)
        if doc.settings.odd_and_even_pages_header_footer:
            footers.append(section.even_page_footer)
        for footer in footers:
            part = footer.part
            if part in seen:
                continue
            seen.add(part)
            for paragraph in footer.paragraphs:
                if (paragraph.style and paragraph.style.name == style and
                        paragraph.text.startswith('OmniAgent · ') and paragraph.text.endswith(' · 详见核验结果.json')):
                    paragraph._p.getparent().remove(paragraph._p)
            paragraph = footer.add_paragraph(style=style)
            paragraph.add_run(text).font.size = Pt(9)
    target = BytesIO()
    doc.save(target)
    return target.getvalue()


def bundle(original:str, revised:str, entries:list[dict], *, docx:bytes|None=None,
           metadata:dict|None=None, format:str='zip') -> bytes:
    """Export a ZIP or a single file. Readback verifies text, not evidence."""
    if format not in ('zip','docx','tracked','xlsx','json','pdf'):
        raise ValueError('Unsupported export format / 不支持的导出格式')
    original,revised = _text(original),_text(revised)
    if not isinstance(entries,list) or any(not isinstance(e,dict) for e in entries):
        raise ValueError('核验明细必须是对象数组。')
    if metadata is None:
        metadata = {}
    if not isinstance(metadata,dict):
        raise ValueError('核验信息必须是对象。')
    try:
        payload = json.dumps(dict(entries=entries,metadata=metadata),allow_nan=False,ensure_ascii=False)
        if len(payload.encode('utf8')) > MAX_FILE:
            raise ValueError('核验明细过长。')
        snapshot = json.loads(payload)
    except (ValueError,TypeError,RecursionError) as exc:
        raise ValueError('核验明细与元数据需为有效 JSON，共不超过 32 MiB。') from exc

    first,last,mode,notice = _documents(original,revised,docx)
    metadata=snapshot['metadata']
    extra=scope(metadata)
    complete=metadata.get('complete') is True
    if mode=='rebuilt':
        extra=(extra+' · ' if extra else '')+'版式重建，请核对'
    if 'complete' in metadata or extra or format in ('docx','tracked'):
        last = _mark_revision(last,complete,extra)
    if read_docx(last) != revised:
        raise ValueError('Word 修订版读回正文与核验文本不一致，已停止导出。')
    if format=='docx':
        return last
    if format=='tracked':
        return tracked(first,last,original,revised,complete,extra)
    info = dict(mode=mode,notice=notice,text_verified=True,
                original_sha256=sha256(first).hexdigest(),revised_sha256=sha256(last).hexdigest())
    info['fields'] = dict(code='原句核验结果 / Original claim before edits',
                          status='综合修订、来源和人工依据后的当前状态 / Current decision including manual evidence and conflicts',
                          recheck='仅按主表重验修订句 / Revised claim against the primary table alone',
                          complete='全部声明自动匹配且无未覆盖片段 / All claims matched automatically, no uncovered segments')
    info['revised_text_sha256']=sha256(revised.encode()).hexdigest()
    info['summary']=summary(snapshot['entries'],metadata)
    info['scope']=extra
    if format=='pdf':
        return pdf_summary(snapshot['entries'],metadata,info)
    snapshot['export'] = info
    if format=='json':
        return json.dumps(snapshot,ensure_ascii=False,indent=2).encode('utf8')
    rows = [_cells(e) for e in snapshot['entries']]
    if format=='xlsx':
        return _workbook(snapshot['entries'],rows,metadata,info)
    out = BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as archive:
        archive.writestr('原始报告.docx',first)
        archive.writestr('修订后报告.docx',last)
        archive.writestr('修改记录.html',_html(snapshot['entries'],rows,snapshot['metadata'],info,original,revised))
        archive.writestr('证据明细.xlsx',_workbook(snapshot['entries'],rows,snapshot['metadata'],info))
        archive.writestr('核验结果.json',json.dumps(snapshot,ensure_ascii=False,indent=2).encode('utf8'))
    return out.getvalue()
