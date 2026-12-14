"""Word inline revisions and a single-page Unicode PDF summary, built locally."""
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO
from itertools import count


def project(doc, accept=True):
    """Resolve inline Word insertions/deletions for text readback, in memory only."""
    from docx.oxml.ns import qn
    body = doc.element.body
    for change in reversed(list(body.iter(qn('w:ins'), qn('w:del')))):
        parent = change.getparent()
        if parent.tag not in (qn('w:p'), qn('w:hyperlink')):
            raise ValueError('文档包含复杂的修订标记，请先在 Word 中处理旧修订。')
        if (change.tag == qn('w:ins')) == accept:
            for child in list(change):
                for node in child.iter(qn('w:delText')):
                    node.tag = qn('w:t')
                change.addprevious(child)
        parent.remove(change)
    return doc


def _change(run, kind, ids, stamp):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    mark = OxmlElement('w:'+kind)
    for name, value in (('id', str(next(ids))), ('author','OmniAgent'), ('date',stamp)):
        mark.set(qn('w:'+name), value)
    if kind == 'del':
        for node in run.iter(qn('w:t')):
            node.tag = qn('w:delText')
    mark.append(run)
    return mark


def _fragment(run, child):
    from docx.oxml import OxmlElement
    fragment = OxmlElement('w:r')
    if run.rPr is not None:
        fragment.append(deepcopy(run.rPr))
    fragment.append(deepcopy(child))
    return fragment


def _runs(p):
    return [r._r for item in p.iter_inner_content() for r in getattr(item,'runs',[item])]


def _inline(before, after, ids, stamp):
    """Preserve all unchanged run children including tabs, breaks and drawing anchors."""
    from docx.oxml.ns import qn
    left, right = _runs(before), _runs(after)
    if before.text == after.text:
        return True
    if len(left) != len(right):
        if not left and len(right) == 1 and not before.text:
            run = right[0]
            run.addprevious(_change(deepcopy(run),'ins',ids,stamp))
            run.getparent().remove(run)
            return True
        return False
    for old, new in zip(left,right):
        if len(old) != len(new) or any(a.tag != b.tag for a,b in zip(old,new)):
            return False
        if not any(a.tag == qn('w:t') and a.text != b.text for a,b in zip(old,new)):
            continue
        for a,b in zip(old,new):
            if b.tag == qn('w:rPr'):
                continue
            if b.tag != qn('w:t') or a.text == b.text:
                new.addprevious(_fragment(new,b))
                continue
            # Limit tracked spans to the changed part of this text node.
            x,y = a.text or '', b.text or ''
            start = end = 0
            limit = min(len(x),len(y))
            while start < limit and x[start] == y[start]:
                start += 1
            while end < limit-start and x[-end-1] == y[-end-1]:
                end += 1
            for kind, value in ((None,x[:start]),('del',x[start:len(x)-end]),
                                ('ins',y[start:len(y)-end]),(None,y[len(y)-end:])):
                if value:
                    node = deepcopy(b)
                    node.text = value
                    node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
                    run = _fragment(new,node)
                    new.addprevious(_change(run,kind,ids,stamp) if kind else run)
        new.getparent().remove(new)
    return True


def tracked(first, last, original, revised, complete, notice):
    from docx import Document
    from .revision import _load, _paragraphs, _mark_revision
    before, after = project(_load(first)), project(_load(last))
    left, right = list(_paragraphs(before)), list(_paragraphs(after))
    ids = count(1)
    stamp = datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')
    if len(left) != len(right) or not all(_inline(a,b,ids,stamp) for a,b in zip(left,right)):
        # A structural edit cannot safely be expressed as an inline cell edit.
        after = Document()
        p = after.add_paragraph()
        for kind, value in (('del',original),('ins',revised)):
            if value:
                run = p.add_run(value)._r
                p._p.append(_change(run,kind,ids,stamp))
        notice += ' · 结构已变，按全文重建，需复核版式'
    buf = BytesIO()
    after.save(buf)
    raw = _mark_revision(buf.getvalue(),complete,notice)
    for accept, expected in ((False,original),(True,revised)):
        final = project(_load(raw),accept)
        if '\n'.join(p.text for p in _paragraphs(final)) != expected:
            raise ValueError('修订标记接受或拒绝后正文不一致，已停止导出。')
    return raw


def details(metadata):
    insights = metadata.get('insights') or {}
    if not isinstance(insights,dict):
        raise ValueError('insights must be an object')
    calc, conflicts = insights.get('calculations',[]), insights.get('conflicts',[])
    for records in (calc,conflicts):
        if not isinstance(records,list) or any(not isinstance(r,dict) for r in records):
            raise ValueError('Insights must contain object lists')
    return calc, conflicts


def scope(metadata):
    calc, conflicts = details(metadata)
    hints = []
    if metadata.get('scopeGap'):
        hints.append('上期内容未对应，请核对本期范围')
    if metadata.get('numbersOnly'):
        hints.append('仅核数值，不要求引用')
    if calc or conflicts:
        hints.append(f'计算 {len(calc)} 项 · 冲突提示 {len(conflicts)} 项，另行复核')
    return ' · '.join(hints)


def summary(entries,meta):
    by = Counter(str(r.get('status')) for r in entries)
    uncovered = meta.get('unparsed') or []
    changed = [r for r in entries if r.get('changed') and r.get('status')=='MATCH'
               and r.get('recheck')=='MATCH']
    corrected = Counter(str(r.get('code')) for r in changed)
    pending = len(entries)-by['MATCH']-by['MANUAL']-by['SUPPORTED']
    calc, conflicts = details(meta)
    calculations = Counter(str(c.get('status')) for c in calc)
    return [
        f"本次识别 {len(entries)} 项数据声明。其中 {by['MATCH']} 项证据匹配，{by['MANUAL']} 项经人工确认。",
        f"已修正并重验匹配的数值错误 {corrected['VALUE_MISMATCH']} 项，引用错误 "
        f"{sum(n for k,n in corrected.items() if k.startswith('CITATION_'))} 项。",
        f"有依据但缺引用 {by['SUPPORTED']} 项，其他待处理 {pending} 项，未覆盖片段 {len(uncovered)} 个。",
        f"计算复核 {len(calc)} 项，其中匹配 {calculations['MATCH']} 项，不符 {calculations['MISMATCH']} 项，"
        f"待确认 {len(calc)-calculations['MATCH']-calculations['MISMATCH']} 项。",
        f"报告内部冲突提示 {len(conflicts)} 项。计算与冲突单列，不计入证据匹配。"
    ]


def pdf_summary(entries, meta, info):
    """A4 summary with searchable text using the predefined Adobe GB1 CMap."""
    from unicodedata import east_asian_width
    import re

    ink, muted = '.06 .10 .19', '.27 .32 .42'
    indigo, amber = '.26 .21 .77', '.61 .26 .05'
    lines = ['.97 .98 1 rg 0 0 595 842 re f','1 1 1 rg 24 40 547 760 re f',
             indigo+' rg 24 794 547 6 re f']

    def put(y, value, size=11, color=ink, x=46):
        value = re.sub(r'\s+', ' ', str(value))
        chars, width = [], 0
        for ch in value:
            width += (1 if east_asian_width(ch) in 'WF' or ord(ch)>127 else .65)*size
            if width > 544-x:
                chars.append('…')
                break
            chars.append(ch if 32 <= ord(ch) < 65534 else '?')
        raw = ''.join(chars).encode('utf-16-be').hex()
        lines.append(f'{color} rg BT /F {size} Tf {x} {y} Td <{raw}> Tj ET')

    def heading(y, title):
        lines.append(f'.93 .94 1 rg 40 {y-8} 515 28 re f')
        put(y,title,13,indigo)

    calc, conflicts = details(meta)
    passed = meta.get('complete') is True
    put(758,'OmniAgent   /   核验摘要',21,indigo)
    put(730,'所选项目匹配' if passed else '需复核',14,ink if passed else amber)
    put(730,'仅核数值，不要求引用' if meta.get('numbersOnly') else '请检查原始依据与引用',11,muted,254)
    heading(690,'01   核验范围')
    for i,line in enumerate(info['summary']):
        put(657-24*i,line)
    heading(524,'02   待处理声明与未覆盖内容 · 最多显示五项')
    issues = [f"{i}. {item.get('status','')}   {item.get('revised','')}"
              for i,item in enumerate(entries,1) if item.get('status') != 'MATCH'][:5]
    issues += [f"未覆盖   {item.get('text','')}" for item in (meta.get('unparsed') or [])[:5]
               if isinstance(item,dict)]
    for i,line in enumerate(issues[:5] or ['未列出待处理声明。请结合覆盖范围阅读。']):
        put(489-25*i,line,11,muted)
    heading(350,'03   计算复核与冲突 · 各最多显示两项')
    alerts = [f"{item.get('status','')}   {item.get('metric','')}   {item.get('formula','')}   "
              f"结果 {item.get('result','')} {item.get('unit','')}   {item.get('reason','')}"
              for item in calc[:2]]
    alerts += [f"冲突   {item.get('metric','')}   {item.get('reason','')}" for item in conflicts[:2]]
    for i,line in enumerate(alerts or ['本次没有可显示的计算复核或冲突提示。']):
        put(316-24*i,line,11,muted)
    heading(195,'04   阅读说明')
    put(161,'匹配仅针对所选来源和字段。人工确认、未覆盖内容及推断仍需独立判断。')
    put(137,'摘要仅列部分记录，长文本已截断。完整证据与状态请查看核验结果 JSON。')
    put(113,'Word 正文已读回一致，此项不代表事实正确。')
    put(72,'修订正文 SHA-256   '+info['revised_text_sha256'],8,muted)
    commands = '\n'.join(lines).encode('ascii')

    def stream(data):
        return b'<< /Length %d >>\nstream\n'%len(data) + data + b'\nendstream'

    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F 4 0 R >> >> /Contents 6 0 R >>',
        b'<< /Type /Font /Subtype /Type0 /BaseFont /STSong-Light /Encoding /UniGB-UCS2-H /DescendantFonts [5 0 R] >>',
        b'<< /Type /Font /Subtype /CIDFontType0 /BaseFont /STSong-Light /CIDSystemInfo << /Registry (Adobe) /Ordering (GB1) /Supplement 4 >> /DW 1000 /W [1 95 500] /FontDescriptor 7 0 R >>',
        stream(commands),
        b'<< /Type /FontDescriptor /FontName /STSong-Light /Flags 6 /FontBBox [-25 -254 1000 880] /ItalicAngle 0 /Ascent 880 /Descent -120 /CapHeight 718 /StemV 58 >>'
    ]
    out = BytesIO()
    out.write(b'%PDF-1.5\n%\xe2\xe3\xcf\xd3\n')
    offsets = []
    for index, obj in enumerate(objects,1):
        offsets.append(out.tell())
        out.write(b'%d 0 obj\n'%index + obj + b'\nendobj\n')
    pos = out.tell()
    out.write(b'xref\n0 %d\n0000000000 65535 f \n'%(len(objects)+1))
    for offset in offsets:
        out.write(b'%010d 00000 n \n'%offset)
    out.write(b'trailer\n<< /Root 1 0 R /Size %d >>\nstartxref\n%d\n%%%%EOF\n'%(len(objects)+1,pos))
    return out.getvalue()
