"""Conservative, source-vocabulary context binding with original text offsets."""
import copy
import re
from omniagent import claims

SCOPE = re.compile(claims.QUALIFIER.pattern+r'|如果|假如|倘若|假想|仅供',re.I)


def _semantic_contexts(text):
    """Bound qualifier ranges without changing any original source span.

    A sentence includes comma-separated clauses in both directions. A newline
    continues it only after an explicit open comma/colon; Markdown assumption
    headings apply to descendants until a same-level or higher heading.
    """
    ranges=[]
    offset=0
    pending_start=None
    parts=[]
    sections=[]

    def close(stop):
        nonlocal pending_start,parts
        if pending_start is not None:
            found=[(start+m.start(),m[0]) for start,body in parts for m in SCOPE.finditer(body)]
            body=' '.join(value for _,value in parts)
            retroactive=re.search(r'(?:上述|以上|前述|这些|本句|本段|此处).{0,30}(?:并非|不是|非实际|非真实|假设|假想)|(?:仅|只是)(?:为|是|属)?(?:假设|示例|假想|虚构)',body)
            if found:
                begin=pending_start if retroactive else min(start for start,_ in found)
                ranges.append((begin,stop,'同句语义限定：'+' '.join(label for _,label in found[:30])))
        pending_start=None
        parts=[]

    for line in text.splitlines(keepends=True):
        raw=line.rstrip('\r\n')
        marker=re.match(r'^\s*(#{1,6})(?:\s|$)',raw)
        if marker:
            close(offset)
            level=len(marker[1])
            while sections and sections[-1][0]>=level:
                _,start,label=sections.pop()
                ranges.append((start,offset,label))
            heading=SCOPE.search(raw)
            if heading:
                sections.append((level,offset+len(line),'标题语义限定：'+heading[0]))
            offset+=len(line)
            continue
        for fragment in re.finditer(r'[^。！？；;]+[。！？；;]?|[。！？；;]',raw):
            if pending_start is None:
                pending_start=offset+fragment.start()
            # Formal unit declarations use 以下 as grammar, not a range.
            body=re.sub(r'(?:以下\s*)?(?:单位\s*[:：为]|金额均以|数值均以)\s*[^，,。；;]+',lambda m:' '*len(m[0]),fragment[0])
            parts.append((offset+fragment.start(),body))
            if re.search(r'[。！？；;]$',fragment[0]):
                close(offset+fragment.end())
        if not re.search(r'[，,:：]\s*$',raw):
            close(offset+len(raw))
        offset+=len(line)
    close(len(text))
    ranges.extend((start,len(text),label) for _,start,label in sections)
    return ranges


def view(candidate):
    c = copy.deepcopy(candidate)
    if c.get('_semantic') is not None:
        c['text'] = c.get('_semantic') or c.get('_canonical', c['text'])
        # The original part is retained separately; qualifiers there must not
        # disappear simply because an identity was inherited.
        if claims.QUALIFIER.search(candidate['text']):
            c['text'] = candidate['text']
        c['context'] = candidate.get('_qualifier_context', '')
    return c


def review(source, rule, candidate, numbers_only=False):
    local = dict(rule, value=candidate.get('_value_col', rule['value']))
    result=claims.review(source, local, [view(candidate)])[0]
    if candidate.get('_metric_missing'):
        result.update(code='CLAIM_METRIC_MISSING',status='INCOMPLETE',suggestion=None,
                      reason='指标未明确，且该项指标继承已关闭或撤回，请确认具体指标。')
    elif SCOPE.search(candidate['text']) or SCOPE.search(candidate.get('_qualifier_context','')):
        result.update(code='SEMANTIC_REVIEW',status='INCOMPLETE',suggestion=None,
                      reason='原句或同句前文含否定、假设、预测或其他限定，不能按精确事实通过。')
    if numbers_only and result['code']=='SUPPORTED':
        result.update(code='MATCH',status='COMPLETE',suggestion=None,
                      reason='数值与条件匹配；原文未引，未校验引用完整性。')
    return result


def _hits(vocabulary, text, column=""):
    found = []
    for value in sorted(vocabulary, key=len, reverse=True):
        if not value or len(value)>128:
            continue
        pattern = re.escape(value)
        if value.isdigit() and column.lower() in ('季度','季','quarter','q') and 1<=int(value)<=4:
            pattern=r'(?:第?['+'一二三四'[int(value)-1]+value+r']季度|'+pattern+r')'
        elif value.isdigit() and column.lower() in ('月','月份','month') and 1<=int(value)<=12:
            pattern=r'(?:0?'+str(int(value))+r'月|'+pattern+r')'
        if re.fullmatch(r'[一二三四]季度', value):
            pattern = '第?' + pattern
        # In Chinese a name may directly precede a year. Keep the identifier
        # boundary for ordinary digits and for Latin or numeric names.
        right = r'(?![A-Za-z0-9])'
        if re.fullmatch(r'[\u3400-\u9fff]+',value):
            right = r'(?:(?![A-Za-z0-9])|(?=[1-9][0-9]{3}年))'
        matches = list(re.finditer(r'(?<![A-Za-z0-9])'+pattern+right, text, re.I))
        if matches and not any(a<=matches[0].start()<b for a,b,_ in found):
            found.append((matches[0].start(), matches[0].end(), value))
    return sorted(found)


def extract(source, text, rule, *, mode='auto', excluded=()):
    if len(text)>100000:
        raise ValueError('每次提取限10万字符。')
    cols, rows = source['columns'], source['rows']
    keys, unit = rule['keys'], rule['unit']
    metrics = rule.get('values', [rule['value']])
    vocab = [{r[i] for r in rows} for i in range(len(cols))]
    if unit is not None:
        # Match the full unit once. An occurrence of 万元 is not also 元.
        terms = vocab[unit] | {'%', '‰', '万元', '亿元', '美元', '元', 'ms', 's', 'USD', 'CNY', 'EUR', 'mg/L'}
        unit_pattern = re.compile(r'(?<![A-Za-z])(?:' + '|'.join(
            re.escape(v) for v in sorted(terms, key=len, reverse=True) if v
        ) + r')(?![A-Za-z])')
    candidates, unparsed = [], []
    title, sentence, previous = {}, {}, {}
    title_unit = ''
    last_metric = None
    qualifier_context = ''
    offset = 0

    def add(part, start, line, forced=None):
        nonlocal previous, last_metric
        from .relations import is_relation
        if is_relation(part):
            candidates.append(dict(line=line,text=part,context=qualifier_context,cells=['']*len(cols),ref='',explicit=bool(claims.CITE.search(part)),
                _start=start,_stop=start+len(part),_value_col=last_metric if last_metric is not None else rule['value'],
                inherited=[],_relation=True,_qualifier_context=qualifier_context))
            return
        if len(part)>2000:
            raise ValueError('单个片段超过2000字，请分行。')
        refs = list(claims.CITE.finditer(part))
        stub = claims.CITE.sub(' ', part)
        explicit_metrics = [v for v in metrics if re.search(re.escape(cols[v]),stub,re.I)]
        disabled = mode=='off' or len(candidates) in excluded
        inherited = []
        metric_missing = False
        metric = forced.get('metric') if forced else None
        if metric is None:
            if len(explicit_metrics)==1:
                metric = explicit_metrics[0]
            elif len(explicit_metrics)>1:
                previous={}
                unparsed.append(dict(line=line,text=part,reason='多个指标与数值关系不唯一，请拆分')); return
            elif len(metrics)==1:
                metric = metrics[0]
            elif last_metric is not None and not re.search(r'利润|成本|收入|销售额|召回率|准确率|精确率|率|量',stub):
                metric = last_metric
                if not disabled:
                    inherited.append(f'同句最近明确指标：{cols[metric]}')
                else:
                    metric_missing = True
            elif disabled:
                metric = rule['value']
                metric_missing = True
            else:
                unparsed.append(dict(line=line,text=part,reason='缺少明确指标名称')); return
        cells = ['']*len(cols)
        ambiguous = False
        for k in keys:
            hits = _hits(vocab[k], stub, cols[k])
            if forced and k in forced.get('keys', {}):
                hits = []
                if not disabled:
                    cells[k] = forced['keys'][k]
                    inherited.append(f'分别并列：{cols[k]}={cells[k]}，按明确顺序绑定')
                # Remove the whole parallel subject list from number parsing.
                for _,_,value in _hits(vocab[k], stub, cols[k]):
                    stub = re.sub(re.escape(value), ' ', stub, flags=re.I)
            elif len(hits)==1:
                cells[k] = hits[0][2]
                stub = stub[:hits[0][0]] + ' '*(hits[0][1]-hits[0][0]) + stub[hits[0][1]:]
            elif len(hits)>1:
                ambiguous = True
                for a,b,_ in reversed(hits):
                    stub = stub[:a]+' '*(b-a)+stub[b:]
            elif not disabled:
                value = sentence.get(k) or title.get(k)
                origin = '句首公共条件' if k in sentence else '标题条件'
                # Subject ellipsis/pronouns are restricted to the current
                # sentence, or explicit singular pronouns in the next one.
                if not value and previous and (not previous.get('_ended') or re.search(r'该模型|该地区|该样本|其(?:准确率|召回率|销售额|利润|成本)',part)):
                    value = previous.get(k)
                    origin = '最近唯一主语/代词'
                if value:
                    cells[k] = value
                    inherited.append(f'{origin}：{cols[k]}={value}')
        if forced:
            # Keep only the number span assigned by the explicit 分别 mapping.
            assigned = forced['value']
            nums = [assigned]
        else:
            for v in metrics:
                stub = re.sub(re.escape(cols[v]),' ',stub,flags=re.I)
            nums = [m[1] for m in claims.NUMBER.finditer(stub)]
        if len(nums)!=1 or len(refs)>1:
            previous={}
            unparsed.append(dict(line=line,text=part,reason='需人工拆分或补录')); return
        cells[metric] = nums[0]
        if unit is not None:
            units = set(unit_pattern.findall(part))
            if len(units)==1:
                cells[unit] = next(iter(units))
            elif not units and not disabled and title_unit:
                cells[unit] = title_unit
                inherited.append(f'显式单位声明：{cols[unit]}={title_unit}')
        elif any(v.endswith('%') for v in vocab[metric]) and re.search(re.escape(nums[0])+r'\s*%',part):
            cells[metric] += '%'
        ref = next((v.strip() for v in refs[0].groups() if v is not None),'') if refs else ''
        canonical = ' '.join([*(cells[k] for k in keys),cols[metric],cells[metric],cells[unit] if unit is not None else '', '['+ref+']' if refs else ''])
        # Normalize only known grammar; any remaining words keep the original
        # semantic review. This must not turn unknown/qualified prose into fact.
        residual = claims.CITE.sub(' ', part)
        for k in keys:
            for a,b,_ in reversed(_hits(vocab[k],residual,cols[k])):
                residual=residual[:a]+' '*(b-a)+residual[b:]
        for term in [*(cols[v] for v in metrics),nums[0],cells[unit] if unit is not None else '']:
            if term:
                residual=re.sub(re.escape(term),' ',residual,flags=re.I)
        residual=re.sub(r'分别|该模型|该地区|该样本|其|万元|亿元' if unit is not None and cells[unit] else r'分别|该模型|该地区|该样本|其', ' ', residual)
        residual=re.sub(r'达到了?|实测|录得|测得|显示|结果|数值|等于|为|是|的|在|上|中|于|模型|和|及|年',' ',residual)
        residual=re.sub(r'\b(?:is|was|of|the|a|on|at|in|with|achieved|reached|measured|scored|has|for|and)\b',' ',residual,flags=re.I)
        clean=not re.sub(r'[\s。.!:：=·*()（）/|#，,、]','',residual)
        c=dict(line=line,text=part,context=qualifier_context,cells=cells,ref=ref,explicit=bool(refs),
               _start=start,_stop=start+len(part),_value_col=metric,inherited=inherited,
               _canonical=canonical,_semantic=canonical if clean and not ambiguous else None,
               _qualifier_context=qualifier_context,_metric_missing=metric_missing)
        if ambiguous:
            c['_semantic']=None
        candidates.append(c)
        previous={k:cells[k] for k in keys if cells[k]}
        previous['_ended']=bool(re.search(r'[。！？；;]\s*$',part))
        last_metric=metric if not metric_missing else None

    for line_no, line in enumerate(text.splitlines(keepends=True),1):
        raw=line.rstrip('\r\n')
        if not raw.strip():
            previous={};last_metric=None;offset+=len(line);continue
        if re.match(r'^\s*#{1,6}\s',raw):
            title={};title_unit='';previous={};last_metric=None
        key_hits={k:_hits(vocab[k],raw,cols[k]) for k in keys}
        no_metric=not any(re.search(re.escape(cols[v]),raw,re.I) for v in metrics)
        stripped=raw
        for hits in key_hits.values():
            for a,b,_ in reversed(hits):
                stripped=stripped[:a]+' '*(b-a)+stripped[b:]
        heading = no_metric and any(key_hits.values()) and not claims.NUMBER.search(stripped) and not re.sub(r'[\s#年:：季度第一二三四经营报告分析数据。]','',stripped)
        if no_metric and not claims.NUMBER.search(stripped):
            for k,hits in key_hits.items():
                if len(hits)>1:
                    title.pop(k,None)
                    sentence.pop(k,None)
                    previous={}
        if mode=='auto' and heading:
            if heading:
                title={k:h[0][2] for k,h in key_hits.items() if len(h)==1}
                previous={};last_metric=None
            offset+=len(line);continue
        sentence={}
        qualifier_context=''
        for match in re.finditer(r'[^，,。！？；;\n]+[。！？；;]?',raw):
            part=match[0].strip();start=offset+match.start()+len(match[0])-len(match[0].lstrip())
            if not part:continue
            end_sentence=bool(re.search(r'[。！？；;]$',part))
            unit_declaration=re.fullmatch(r'(?:以下\s*)?(?:单位\s*[:：为]|金额均以|数值均以)\s*([^\s，。；]+?)(?:计)?[。！？；;]?',part)
            if re.match(r'^(?:以下\s*)?(?:单位\s*[:：为]|金额均以|数值均以)',part):
                title_unit=''
            # A condition-only prefix is attached only within this sentence.
            prefix={k:_hits(vocab[k],part,cols[k]) for k in keys}
            remainder=part
            for hits in prefix.values():
                for a,b,_ in reversed(hits):remainder=remainder[:a]+' '*(b-a)+remainder[b:]
            if unit_declaration:
                # Consume this fragment only. Unknown/retracted declarations
                # invalidate old units; they never reuse the preceding one.
                title_unit=''
                declared=unit_declaration[1]
                if mode=='auto' and unit is not None and declared in vocab[unit]:
                    title_unit=declared
                else:
                    unparsed.append(dict(line=line_no,text=part,reason='单位声明未知或继承已关闭，请确认原始单位'))
            elif any(prefix.values()) and not claims.NUMBER.search(remainder) and not re.sub(r'[\s年:：]','',remainder):
                if mode=='auto':
                    sentence={k:h[0][2] for k,h in prefix.items() if len(h)==1}
                if mode=='off':unparsed.append(dict(line=line_no,text=part,reason='上下文继承已关闭'))
            elif '分别' in part:
                subjects=[(k,_hits(vocab[k],part.split('分别',1)[0])) for k in keys]
                subjects=[(k,h) for k,h in subjects if len(h)>1]
                metric_hits=[v for v in metrics if cols[v] in part]
                after=part.split('分别',1)[1]
                numbers=list(claims.NUMBER.finditer(claims.CITE.sub(' ',after)))
                if len(subjects)==1 and len(metric_hits)==1 and len(subjects[0][1])==len(numbers) and len(numbers)<=20 and not claims.QUALIFIER.search(part):
                    # Split at conjunctions before subsequent numbers, retaining
                    # every original character and non-overlapping offsets.
                    boundary=[0]
                    tail_start=part.index('分别')+2
                    for m in numbers[1:]:
                        absolute=tail_start+m.start()
                        before=part[:absolute]
                        join=re.search(r'(?:和|及|、)\s*$',before)
                        boundary.append(join.start() if join else absolute)
                    boundary.append(len(part))
                    k,hits=subjects[0]
                    for i,m in enumerate(numbers):
                        a,b=boundary[i:i+2]
                        add(part[a:b],start+a,line_no,dict(metric=metric_hits[0],keys={k:hits[i][2]},value=m[1]))
                    # A plural antecedent is not a unique singular pronoun.
                    previous={}
                else:unparsed.append(dict(line=line_no,text=part,reason='分别对应关系不唯一，请人工拆分'))
            else:
                add(part,start,line_no)
            if not unit_declaration and SCOPE.search(part):
                qualifier_context=(qualifier_context+' '+part)[-2000:]
            if end_sentence:
                sentence={}
                qualifier_context=''
                previous['_ended']=True
                last_metric=None
        previous['_ended']=True
        offset+=len(line)
    if len(candidates)+len(unparsed)>500:
        raise ValueError('片段超过500个，请分段处理。')
    # Include trailing qualifications and explicitly continued/heading scopes.
    # Adjacent subjective sentences remain unparsed and do not infect facts.
    scopes=_semantic_contexts(text)
    for c in candidates:
        labels=[label for start,stop,label in scopes if start<=c['_start'] and c['_stop']<=stop]
        if labels:
            c['_qualifier_context']=' '.join([c['_qualifier_context'],*labels])
            c['context']=c['_qualifier_context']
    return dict(rule=rule,candidates=candidates,unparsed=unparsed)
