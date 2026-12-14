"""One owner per arithmetic fragment, with original offsets and shared issue IDs."""
from fractions import Fraction
from hashlib import sha256
import re
from omniagent import claims
from . import insights

PATTERN=re.compile(r'同比|环比|百分点|占比|比例|相差|差值|之差|比.+(?:高|低|多|少)|超过|高于|低于|少于|多于|合计|总计|平均|加权|排名|最大|最小')


def is_relation(text):
    from .semantic import annual
    if annual(text):return True
    if not PATTERN.search(text):return False
    if re.search(r'超过|高于|低于|少于|多于',text):
        n=len(list(claims.NUMBER.finditer(insights._unperiod(claims.CITE.sub('',text)))))
        return n>=2 or n>=1 and bool(re.search(r'了|的|(?:超过|高于|低于|少于|多于)[^\d\s。]+.*\d',text))
    return True


def sentence(text,start):
    a=max([text.rfind(c,0,start) for c in '。！？；;\n'])+1
    stops=[text.find(c,start) for c in '。！？；;\n']
    b=min([i for i in stops if i>=0],default=len(text))
    return text[a:b],a,b


def direction(data,raw):
    result=dict(status='REVIEW',reason='比较对象、期间、指标或单位待确认。',op='direction',metric='',result='',claim='',unit='',formula='',refs=[],evidence=[],text=raw)
    try:
        match=re.search(r'超过(?:了)?|高于|低于|少于|多于',raw)
        if not match:return result
        left,right=raw[:match.start()],raw[match.end():]
        if re.search(r'不|未|假设|预计|约|可能|至少|至多',raw):return result
        src=data['source'];rule=data['rule'];v=rule['value'];u=rule.get('unit');keys=rule['keys']
        values=rule.get('values',[v]);named=[i for i in values if src['columns'][i] in raw]
        if len(named)==1:v=named[0]
        elif len(values)>1:return result
        chosen=[]
        for side in (left,right):
            bindings={}
            for k in keys:
                hits=[value for value in set(row[k] for row in src['rows']) if value and value in side]
                if len(hits)==1:bindings[k]=hits[0]
            chosen.append(bindings)
        # Only one side's unique common condition may complete the other side.
        for k in keys:
            if k not in chosen[1] and k in chosen[0]:chosen[1][k]=chosen[0][k]
        rows=[]
        for bindings in chosen:
            if len(bindings)!=len(keys):return result
            hits=[(i,row) for i,row in enumerate(src['rows']) if all(row[k]==value for k,value in bindings.items())]
            if len(hits)!=1:return result
            rows.append(hits[0])
        if rows[0][0]==rows[1][0]:return result
        units=[row[u] if u is not None else '' for _,row in rows]
        if not units[0] or units[0]!=units[1]:return result
        numbers=[Fraction(row[v]) for _,row in rows]
        # Numbers explicitly claimed on either side must agree with the row.
        for side,(_,row),number in zip((left,right),rows,numbers):
            stub=claims.CITE.sub('',side)
            for k in keys:stub=stub.replace(row[k],'')
            nums=list(claims.NUMBER.finditer(stub))
            if len(nums)!=1 or Fraction(nums[0][1])!=number:return result
            explicit_units=re.findall(r'亿元|万元|元|%|\bms\b|\bs\b',stub)
            if explicit_units and any(x!=units[0] for x in explicit_units):return result
            for citation in claims.CITE.finditer(side):
                token=next(x.strip() for x in citation.groups() if x is not None)
                if token not in (str(rows[len(result['refs'])][0]+1),'R'+str(rows[len(result['refs'])][0]+1)):return result
            result['refs'].append('R'+str(rows[len(result['refs'])][0]+1))
        valid=numbers[0]>numbers[1] if match[0] in ('超过','超过了','高于','多于') else numbers[0]<numbers[1]
        sign='>' if numbers[0]>numbers[1] else '<' if numbers[0]<numbers[1] else '='
        result.update(status='MATCH' if valid else 'MISMATCH',reason='方向与原表一致。' if valid else f'{numbers[0]} {sign} {numbers[1]}，请复核比较方向。',
                      metric=src['columns'][v],result='>' if numbers[0]>numbers[1] else '<' if numbers[0]<numbers[1] else '=',unit=units[0],formula=f'{numbers[0]} {">" if numbers[0]>numbers[1] else "<" if numbers[0]<numbers[1] else "="} {numbers[1]}',
                      evidence=[dict(ref='R'+str(i+1),value=row[v],unit=row[u],conditions={src['columns'][k]:row[k] for k in keys}) for i,row in rows])
    except (ValueError,KeyError,TypeError,IndexError,ZeroDivisionError):pass
    return result


def evaluate(data,c):
    raw,a,b=sentence(data['text'],c['_start'])
    from .semantic import annual,interpret,change_hint
    from . import periods
    periodic=periods.applicable(data,c)
    yearly=annual(c['text']) or periodic
    info=periods.interpret(data,c,raw) if periodic else interpret(data,c,raw) if yearly else direction(data,raw) if re.search(r'超过|高于|低于|少于|多于',c['text']) else insights._discover(data,raw,c['line'])
    if info is None:info=dict(status='REVIEW',reason='关系无法唯一解析。',op='relation',refs=[],evidence=[],result='',unit='')
    info=dict(info)
    from .contextual import SCOPE
    scope=c.get('_qualifier_context','')
    if info['op']=='direction':scope=re.sub(r'超过|高于|低于|少于|多于','',scope)
    if not yearly and SCOPE.search(scope):
        info.update(status='REVIEW',reason='原文上下文或标题含假设、否定或限定，关系待人工确认。')
    if info['op'] in ('yoy','mom','multiple') or info['op']=='points' and re.search(r'同比|环比',raw):
        for i,evidence in enumerate(info.get('evidence',[])):
            evidence['role']='base_value' if i==0 else 'current_value'
            period=info.get('semantic',{}).get('base_period' if i==0 else 'current_period')
            if period is not None:
                evidence.setdefault('period',period if isinstance(period,dict) else dict(year=period,quarter=None,month=None))
    role={'yoy':'growth_rate','mom':'growth_rate','relative':'growth_rate','diff':'difference','percent':'ratio','points':'percentage_points','direction':'direction'}.get(info['op'],'calculation')
    for citation in claims.CITE.finditer(c['text']):
        token=next(x.strip() for x in citation.groups() if x is not None)
        if not re.fullmatch(r'R?[1-9]\d*',token) or 'R'+token.lstrip('R') not in info['refs']:
            info.update(status='REVIEW',reason='关系片段的显式引用与实际计算证据不符。')
    problem_id='relation-'+sha256((str(c['_start'])+':'+str(c['_stop'])+':'+role).encode()).hexdigest()[:16]
    hint=None
    if info['status']=='MISMATCH' and role=='direction' and info.get('result') in ('>','<'):
        hint=re.sub(r'超过(?:了)?|高于|低于|少于|多于','高于' if info['result']=='>' else '低于',c['text'],count=1)
    if yearly:
        hint=change_hint(c['text'],info)
    if not yearly and info['status']=='MISMATCH' and role!='direction' and info.get('result') and not (info.get('point') or {}).get('status')=='MISMATCH':
        hits=list(claims.NUMBER.finditer(claims.CITE.sub(lambda m:' '*len(m[0]),c['text'])))
        if len(hits)==1:
            m=hits[0];hint=c['text'][:m.start(1)]+info['result']+c['text'][m.end(1):]
    return dict(code='MATCH' if info['status']=='MATCH' else 'RELATION_MISMATCH' if info['status']=='MISMATCH' else 'RELATION_REVIEW',
                reason=info['reason'],source=None,suggestion=None,evidence_rows=[],relation=info,role=role,problem_id=problem_id,hint=hint)
