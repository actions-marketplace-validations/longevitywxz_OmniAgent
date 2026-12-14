"""Scoped Chinese arithmetic discovery and independent document-only comparisons."""
from collections import defaultdict
from fractions import Fraction
import re

from omniagent import calculate
from omniagent.calculations import _format
from omniagent.claims import CITE, UNIT, VALUE

_NUM = r'[+-]?[0-9]{1,128}(?:\.[0-9]{1,128})?'
_UNIT = r'个百分点|百分点|亿元|万元|元|美元|人民币|USD|CNY|EUR|%|件|箱|台|人|次|吨|千克|小时|分钟|ms|kg|mL|kWh|s|个|万|分|笔|单|秒'
_AMOUNT = re.compile(rf'(?<![\d.])(?P<n>{_NUM})(?P<u>{_UNIT})?(?![\d.])')
_YEAR = re.compile(r'(?<!\d)([1-9]\d{3})年')
_QUARTER = re.compile(r'第?([一二三四1-4])季度|Q([1-4])',re.I)
_MONTH = re.compile(r'(?<!\d)(1[0-2]|0?[1-9])月')
_UNSURE = re.compile(r'约|近似|预计|或|可能|大概|预测|目标|至少|至多|超过|左右|不|并非|若|假设|有望|[≠<>≥≤≈~～±？?]|未达|以上|以下')
_METRIC = re.compile(r'销售额|销售量|销量|净利润|利润|营业收入|收入|营收|成本|支出|金额|单价|数量|订单量|准确率|精确率|召回率|正确率|通过率|增长率|转化率|毛利率|占比|延迟|吞吐量|F1|accuracy|precision|recall|P95',re.I)
_POINT = re.compile(rf'(?P<m>{_METRIC.pattern})(?:分别)?(?:为|是|达到了?|实测|录得|[:：=])?(?P<n>{_NUM})(?P<u>{_UNIT})?(?![\d.年月])',re.I)
_CHANGE = re.compile(rf'(?:提升|增加|增长|提高|下降|减少|降低)(?:了)?({_NUM})(?:个)?百分点')
_OPS = [
    ('points',r'百分点'), ('yoy',r'同比'),('mom',r'环比'),
    ('weighted',r'加权(?:平均|均值)'),('mean',r'平均|均值'),
    ('max',r'最大|最高|峰值'),('min',r'最小|最低'),
    ('rank',r'排名|位列|排行|排第'),('percent',r'占比|占.+的|占全部|占总'),
    ('diff',r'差值|相差|之差|比.+(?:高|低|多|少|增加|减少|提升|下降)'),
    ('sum',r'合计|总计|求和|之和|总和|总额|共计'),
]
_CN = '一二三四五六七八九十'


def _require(test, reason):
    if not test:
        raise ValueError(reason)


def _normalize(text):
    return re.sub(r'\s+','',CITE.sub('',text).replace('％','%')).rstrip('。.!！；;')


def _period(s):
    years = _YEAR.findall(s)
    quarters = _QUARTER.findall(s)
    months = _MONTH.findall(s)
    if len(years)>1 or len(quarters)+len(months)>1:
        raise ValueError('出现多个时间条件，需拆分后核对。')
    q = None
    if quarters:
        token = ''.join(quarters[0])
        q = _CN.index(token)+1 if token in _CN else int(token)
    return (int(years[0]) if years else None, q, int(months[0]) if months else None)


def _unperiod(s):
    return _MONTH.sub('',_QUARTER.sub('',_YEAR.sub('',s)))


def _conflicts(lines):
    """Find potential disagreements only within identical subject, period, metric and unit."""
    groups = defaultdict(list)
    result = []
    for n,raw in lines:
        change = re.fullmatch(
            rf'(.+?)(?:从|由)({_NUM})%(?:提升|提高|增长|上升|增加)?(?:至|到)({_NUM})%[，,](?:提升|提高|增长|上升|增加)(?:了)?({_NUM})(?:个)?百分点',
            _normalize(raw))
        if change and not _UNSURE.search(raw):
            metric,old,new,claimed=change.groups()
            value=Fraction(new)-Fraction(old)
            if value!=Fraction(claimed):
                result.append(dict(metric=metric,unit='个百分点',scope='',
                    reason=f'文档内 {new}% − {old}% 为 {_format(value)}个百分点，与所写 {claimed}个百分点不符。未核对外部来源。',
                    items=[dict(line=n,text=raw)]))
        context = ''
        for fragment in re.split(r'[,，]',raw):
            text = _normalize(fragment).replace('|','')
            if not text or _UNSURE.search(text):
                continue
            text = re.sub(r'^(?:摘要|正文|表格|表\d*|结论|实际|报告|概述)(?:中|显示|提到|写道|写|指出|为|只)*[:：]?', '', text)
            for match in _POINT.finditer(text):
                prefix = text[:match.start()].strip(':：的')
                if prefix:
                    context = prefix
                key = (context,match['m'],match['u'] or '')
                groups[key].append((Fraction(match['n']),dict(line=n,text=fragment.strip(),value=match['n'])))
            for match in _CHANGE.finditer(text):
                prefix = text[:match.start()].strip(':：的')
                if prefix:
                    context = prefix
                sign = -1 if match[0].startswith(('下降','减少','降低')) else 1
                groups[(context,'百分点变化','个百分点')].append(
                    (sign*Fraction(match[1]),dict(line=n,text=fragment.strip(),value=match[1])))
    for (scope,metric,unit),items in groups.items():
        count = len({v for v,_ in items})
        if count>1:
            result.append(dict(metric=metric,scope=scope,unit=unit,
                reason=f'文档内 {len(items)} 处有 {count} 个不同值，需人工核对口径。未判定哪个值正确。',
                items=[item for _,item in items]))
    return result


def _header(name):
    m = re.fullmatch(rf'(.+?)[（(\[]({_UNIT})[）)\]]',name.replace('％','%').strip())
    return (m[1].strip(),m[2]) if m else (name.strip(),'')


def _schema(data,text):
    src = data['source']
    cols = src['columns']
    rule = data.get('rule') or {}
    unit = rule.get('unit',next((i for i,c in enumerate(cols) if UNIT.fullmatch(c)),None))
    weight = rule.get('weight',next((i for i,c in enumerate(cols) if c.lower() in ('权重','weight','weights')),None))
    names = [_header(c)[0] for c in cols]
    values = rule.get('values') or ([rule['value']] if rule.get('value') is not None else [])
    if not values:
        values = [i for i,c in enumerate(names) if i not in (unit,weight) and (VALUE.search(c) or _METRIC.search(c))]
    keys = [k for k in rule.get('keys',range(len(cols))) if k not in (unit,weight) and k not in values]
    fields = keys+list(values)+[k for k in (unit,weight) if k is not None]
    _require(all(type(k) is int and 0<=k<len(cols) for k in fields) and len(set(fields))==len(fields),'检查字段映射。')
    named = [v for v in values if names[v] and names[v] in text]
    if not named and len(values)==1:
        named=values
    _require(len(named)==1,'无法唯一定位指标，请明确字段名称。')
    v = named[0]
    _require(not any(m[0] not in names[v] and m[0] not in ('占比','增长率') for m in _METRIC.finditer(text)),
             '句中含其他指标，需人工拆分。')
    return cols,keys,v,unit,weight


def _date_columns(cols,keys):
    years = [i for i in keys if cols[i].lower() in ('年','年份','年度','year')]
    qtrs = [i for i in keys if cols[i].lower() in ('季度','季','quarter','q')]
    months = [i for i in keys if cols[i].lower() in ('月','月份','month')]
    _require(len(years)<=1 and len(qtrs)+len(months)<=1,'时间列不唯一。')
    return years,qtrs,months


def _time(row,dates):
    years,qtrs,months = dates
    y=q=m=None
    if years:
        token = row[years[0]].removesuffix('年')
        _require(re.fullmatch(r'[1-9]\d{3}',token),'年份缺失或格式不明。')
        y=int(token)
    if qtrs:
        token = row[qtrs[0]]
        if token in ('1','2','3','4'):
            q=int(token)
        else:
            _require(_QUARTER.fullmatch(token),'季度缺失或格式不明。')
            q=_period(token)[1]
    if months:
        token = row[months[0]].removesuffix('月')
        _require(re.fullmatch(r'1[0-2]|0?[1-9]',token),'月份缺失或格式不明。')
        m=int(token)
    return y,q,m


def _previous(period,op):
    y,q,m = period
    if op=='yoy':
        _require(y,'同比需要明确年份。')
        return y-1,q,m
    _require(q or m,'环比需要具体季度或月份。')
    _require(y or (q or m)>1,'跨年环比需要明确年份。')
    if q:
        return (y,q-1,None) if q>1 else (y-1,4,None)
    return (y,None,m-1) if m>1 else (y-1,None,12)


def _rows(data,info,scope,op,timeop,schema):
    src=data['source']
    cols,keys,v,u,weight=schema
    title,inline = _header(cols[v])
    info['metric']=title
    dates=_date_columns(cols,keys)
    identity=[i for i in keys if all(i not in indices for indices in dates)]
    rows=[(i,[str(c).strip() if c is not None else '' for c in row]) for i,row in enumerate(src['rows'])]
    _require(0<len(rows)<=2000 and all(len(row)==len(cols) for _,row in rows),'输入为空或列数不一致。')
    period=_period(scope)
    if timeop:
        _require(all(bool(ds)==(t is not None) for ds,t in zip(dates,period)), '来源与报告的期间粒度不一致。')
        periods=[_previous(period,timeop),period]
        rows=[(i,row) for i,row in rows if _time(row,dates) in periods]
    else:
        _require(all(ds or t is None for ds,t in zip(dates,period)), '来源没有对应的时间字段。')
        rows=[(i,row) for i,row in rows if all(t is None or a==t for a,t in zip(_time(row,dates),period))]
    _require(rows,'未找到所需期间的记录。')
    ordered=[]
    subject=None
    unbound=_unperiod(scope).replace(title,'')
    for k in identity:
        labels = set(row[k] for _,row in rows)
        hits = sorted((a for a in labels if a and a in scope),key=scope.index)
        if not hits:
            continue
        for name in hits:
            unbound=unbound.replace(name,'')
        _require(len(hits)<=2 and not any(x in y and x!=y for x in hits for y in hits),'条件指代不唯一。')
        if len(hits)==2:
            _require(not ordered,'多个比较维度，请拆分。')
            ordered=[k,*hits]
            rows=[(i,row) for i,row in rows if row[k] in hits]
        elif op in ('rank','percent') and len(labels)>1:
            _require(subject is None,'分组或排名范围不唯一。')
            subject=(k,hits[0])
        else:
            rows=[(i,row) for i,row in rows if row[k]==hits[0]]
    _require(rows,'未找到同条件记录。')
    # A selection such as “华北销售额合计” must never silently aggregate other regions.
    prefix=re.split(r'加权|平均|均值|最大|最小|最高|最低|排名|排第|排行|峰值|位列|占|比|差值|相差|之差|合计|总计|之和|共计|总和|求和|总额|达到|同比|环比|为',unbound)[0]
    _require(not prefix.strip('的在于，,、和与及:：'), '有未匹配的对象或条件，请确认计算范围。')
    ids=[tuple(row[k] for k in keys) for _,row in rows]
    _require(all(all(x) for x in ids) and len(set(ids))==len(rows),'条件缺失或有重复行。')
    if timeop:
        _require(len(rows)==2 and {_time(row,dates) for _,row in rows}==set(periods)
                 and all(rows[0][1][k]==rows[1][1][k] for k in identity),'基期或当前期不唯一，或地区、对象不一致。')
        rows.sort(key=lambda pair:periods.index(_time(pair[1],dates)))
    elif ordered and op in ('diff','points','percent','relative'):
        k,first,second=ordered
        _require(len(rows)==2 and all(rows[0][1][j]==rows[1][1][j] for j in keys if j!=k),
                 '比较的两行在其他条件上不一致。')
        rows.sort(key=lambda pair:pair[1][k]==first)
    elif op in ('diff','points','relative'):
        _require(len(rows)==2 and '比' not in scope and op=='diff','无法唯一定位比较的两项。')
    elif op in ('rank','percent'):
        _require(subject is not None,'请选择占比或排名中的具体对象。')
        k,label=subject
        _require(all(len({row[j] for _,row in rows})==1 for j in keys if j!=k),'占比或排名有多个统计范围。')
        _require(not any(row[k] in ('全部','合计','总计','总额') for _,row in rows),'来源含汇总行，需明确分母。')
        rows.sort(key=lambda pair:pair[1][k]!=label)
    values=[]
    units=set()
    weights=[]
    for i,row in rows:
        _require(not re.search(r'[\d.]\s+[\d.]',row[v]),'数值中存在无法解释的空格。')
        cell=row[v].replace('％','%').replace(' ','')
        match=_AMOUNT.fullmatch(cell)
        _require(match,'原表数值格式无效或缺失。')
        values.append(Fraction(match['n']))
        declared=row[u].replace('％','%') if u is not None else ''
        _require(u is None or declared,'单位列存在空值。')
        unit_set={item for item in (inline,declared,match['u']) if item}
        _require(len(unit_set)<=1,'表头、单位列和原始数值中的单位不一致。')
        units.add(next(iter(unit_set),''))
        if op=='weighted':
            _require(weight is not None and re.fullmatch(_NUM,row[weight]),'权重列缺失或数值无效。')
            weights.append(Fraction(row[weight]))
        info['refs'].append(f'R{i+1}')
        info['evidence'].append(dict(ref=f'R{i+1}',line=src['lines'][i] if src.get('lines') else i+2,
                                     value=row[v],unit=next(iter(unit_set),''),column=cols[v],
                                     conditions={cols[j]:row[j] for j in keys},
                                     weight=row[weight] if op=='weighted' else None))
    _require(len(units)==1,'基期与当期的单位不一致，请统一口径后再计算增长率。'
             if op in ('relative','mom','yoy') else '来源行单位不一致。')
    return values,units.pop(),weights,bool(ordered)


def _compute(op,values,unit,weights,pair,text):
    a,b = (values+[None,None])[:2]
    terms=list(map(_format,values))
    if op=='weighted':
        _require(all(w>=0 for w in weights) and sum(weights)>0,'权重必须非负，权重和必须大于零。')
        num=' + '.join(f'{v} × {_format(w)}' for v,w in zip(terms,weights))
        den=' + '.join(map(_format,weights))
        return sum(v*w for v,w in zip(values,weights))/sum(weights),unit,f'({num}) / ({den})'
    if op=='rank':
        _require(not pair,'排名需要一个具体对象。')
        result=calculate(dict(op='rank',values=terms))
        return Fraction(result['result'][0]),'',result['formula'].split(' = ')[0]
    if op=='percent':
        x,y=(b,a) if pair else (a,sum(values))
        _require(y>0,'占比分母须大于零。')
        return x/y*100,'%',f'{_format(x)} / {_format(y)} × 100'
    if op in ('diff','points'):
        if op=='points':
            _require(unit=='%','百分点变化需要两条百分数证据。')
            unit='个百分点'
        if '差值' in text or '相差' in text or '之差' in text:
            return abs(b-a),unit,f'|{terms[1]} - {terms[0]}|'
        return b-a,unit,f'{terms[1]} - {terms[0]}'
    if op in ('relative','mom','yoy'):
        _require(a>0,'基准为零或负数，需确认增长率口径。')
    result=calculate(dict(op='yoy' if op=='relative' else op,values=terms,unit=unit))
    return Fraction(result['result']),result['unit'],result['formula'].split(' = ')[0]


def _claim(text,op):
    body=_unperiod(text)
    if op=='rank':
        rank=re.search(r'(?:排名|位列|排行|排第)(?:为)?第?([1-9]\d{0,3}|[一二三四五六七八九十])名?$',body)
        _require(rank,'请提供明确名次。')
        token=rank[1]
        return Fraction(_CN.index(token)+1 if token in _CN else int(token)),'',None
    matches=list(_AMOUNT.finditer(body))
    _require(matches and matches[-1].end()==len(body),'未识别唯一的结果数值或单位。')
    last=matches[-1]
    prefix=body[:last.start()]
    point=None
    if len(matches)>1:
        _require(len(matches)==2 and ('同比' in prefix or '环比' in prefix)
                 and re.search('同比|环比',body[matches[0].end():last.start()]),'同一句包含多个计算数值。')
        point=matches[0]
    value=Fraction(last['n'])
    if re.search('下降|减少|下跌|降低|低|少|降幅',prefix):
        _require(value>=0,'下降幅度的正负号不明确。')
        value=-value
    label=last['u'] or ''
    return value,'个百分点' if label=='百分点' else label,point


def _discover(data,raw,line):
    text=_normalize(raw)
    op=next((name for name,pattern in _OPS if re.search(pattern,text)),None)
    if not op:
        return None
    if op=='diff' and text.endswith('%'):
        op='relative'
    info=dict(text=raw,line=line,status='REVIEW',reason='',formula='',result='',refs=[],evidence=[],
              op=op,metric='',claim='',unit='')
    try:
        _require(not _UNSURE.search(raw) and not re.search(r'\d\s+\d',raw),'语气、范围或数值不明确，请人工复核。')
        _require(not ('同比' in text and '环比' in text),'需要拆分多个时间关系。')
        claim,claimed_unit,point=_claim(text,op)
        info['claim']=_format(claim)
        timeop='yoy' if '同比' in text else 'mom' if '环比' in text else None
        schema=_schema(data,text)
        values,base,weights,pair=_rows(data,info,text,op,timeop,schema)
        actual,unit,expr=_compute(op,values,base,weights,pair,text)
        info.update(result=_format(actual),unit=unit,formula=f'{expr} = {_format(actual)}{unit}')
        _require(claimed_unit==unit,'声明单位与复算单位不一致或缺失，请核实原始单位。')
        if point:
            _require((point['u'] or '')==base,'原文基准数值的单位与原表不一致或缺失。')
            info['point']=dict(status='MATCH' if Fraction(point['n'])==values[-1] else 'MISMATCH',
                              claim=point['n'],result=_format(values[-1]),unit=base)
        ok=actual==claim
        info.update(status='MATCH' if ok else 'MISMATCH',
                    reason='按原表复算一致。' if ok else f'原文为 {_format(claim)}{unit}，复算为 {_format(actual)}{unit}。')
        if point and info['point']['status']=='MISMATCH':
            info.update(status='MISMATCH',reason=f'当前期原文为 {point["n"]}{base}，原表为 {_format(values[-1])}{base}。复算变化为 {_format(actual)}{unit}。')
    except (TypeError,KeyError,IndexError,ValueError,ZeroDivisionError) as exc:
        info['reason']=str(exc) if isinstance(exc,ValueError) else '字段或条件不完整，请人工复核。'
    return info


def analyze(data):
    """Return candidate calculations and document-only disagreements separately."""
    text=data.get('text','')
    if not isinstance(text,str) or len(text)>100000:
        raise ValueError('报告需为文本，至多 10 万字符。')
    lines=[(i,s.strip()) for i,line in enumerate(text.splitlines(),1)
           for s in re.split(r'[。；;！!]',line) if s.strip()]
    if len(lines)>500 or any(len(s)>2000 for _,s in lines):
        raise ValueError('至多 500 个片段，每段至多 2000 个字符。')
    calculations=[]
    if data.get('source') and data['source'].get('rows'):
        for n,s in lines:
            hit=_discover(data,s,n)
            if hit:
                calculations.append(hit)
    return dict(calculations=calculations,conflicts=_conflicts(lines))
