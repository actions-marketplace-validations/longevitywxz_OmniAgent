"""Bounded annual-change semantics. Raw text remains the audit authority."""
from fractions import Fraction
import re
from . import insights

ALIASES=r'较上年|比去年同期|与去年相比|相较上一年度|较去年|比上年'
NEG=re.compile(r'否认|尚未|从未|并未|没有|并非|未曾|未|不是|不曾|不')
QUAL=re.compile(r'估计|力争|将|假设|假定|如果|预计|预测|可能|有望|约|至少|至多|范围|以内|以上|以下|[<>≤≥≈~～±]')


def annual(text):return bool(re.search('同比|'+ALIASES+r'|上一年度.*倍|上一年.*倍|本年度.*倍|\d{4}年.*\d{4}年.*倍|持平',text))


def interpret(data,c,raw):
    local=c['text'];cols=data['source']['columns'];rule=data['rule']
    semantic=dict(operation='annual_change',direction='decrease' if re.search('下降|减少|降低',local) else 'flat' if '持平' in local else 'increase',
                  polarity='negative' if NEG.search(local) else 'affirmative',current_period=None,base_period=None,
                  qualification=QUAL.search(local)[0] if QUAL.search(local) else None,original=local)
    amount=re.search(r'([+-]?\d+(?:\.\d+)?)\s*(%|倍)',local)
    semantic['claimed_magnitude']=amount[1] if amount else None
    fallback=dict(status='REVIEW',op='yoy',reason='年度条件或关系语义待确认。',result='',refs=[],evidence=[],unit='%',semantic=semantic)
    prior=raw[:max(0,c['_start']-data['text'].rfind(raw))] if raw in data['text'] else raw
    years=insights._YEAR.findall(raw)
    local_years=insights._YEAR.findall(local)
    if '倍' in local and len(local_years)==2:
        semantic['current_period']=int(local_years[0]);semantic['base_period']=int(local_years[1])
    elif len(set(years))==1:
        semantic['current_period']=int(years[0]);semantic['base_period']=semantic['current_period']-1
    elif '本年度' in local and '倍' in local and len(set(insights._YEAR.findall(data['text'])))==2:
        pair=sorted(map(int,set(insights._YEAR.findall(data['text']))))
        semantic['current_period'],semantic['base_period']=pair[1],pair[0]
    if semantic['polarity']=='negative' or semantic['qualification']:
        fallback['reason']='原关系包含否定、范围、假设或预测，不能作为实际年度变化自动确认。'
        return fallback
    scope=c.get('_qualifier_context','')
    independent=bool(re.match(r'\s*(?:但|然而|不过)',local) and re.search(r'未达目标|没有达标|未完成目标',scope))
    if re.search(r'假设|假定|预计|预测|并非',scope) or '标题语义限定' in scope and NEG.search(scope) or not independent and NEG.search(scope):
        return fallback
    normal=re.sub(ALIASES,'同比',local)
    normal=re.sub(r'^(?:但|然而|不过)','',normal.strip())
    normal=normal.replace('提高','增长').replace('提升','增长').replace('增加','增长').replace('降低','下降').replace('减少','下降')
    normal=re.sub(r'(增长|下降)了',r'\1',normal)
    values=rule.get('values',[rule['value']]);named=[v for v in values if cols[v] in raw]
    if len(named)!=1:return fallback
    metric=cols[named[0]]
    if semantic['current_period'] is None:return fallback
    prefix=str(semantic['current_period'])+'年'+metric
    # Retain identity context but discard independent commentary clauses.
    keys=[k for k in rule['keys'] if cols[k] not in ('年','年份','年度','year')]
    for k in keys:
        hits={r[k] for r in data['source']['rows'] if r[k] and r[k] in raw}
        if len(hits)!=1:return fallback
        prefix=next(iter(hits))+prefix
    if '倍' in normal:
        semantic['operation']='ratio_multiple'
        fallback['op']='multiple';fallback['unit']='倍'
        explicit=set(insights._YEAR.findall(data['text']))
        if len(explicit)!=2 or sorted(map(int,explicit))!=[semantic['base_period'],semantic['current_period']]:return fallback
        from omniagent.claims import CITE
        if len(list(CITE.finditer(local)))>1:return fallback
        clean=CITE.sub('',local).strip().rstrip('。.!！')
        grammar=rf'(?:{semantic["current_period"]}年{re.escape(metric)}|本年度{re.escape(metric)})是(?:{semantic["base_period"]}年(?:{re.escape(metric)})?|上一年度(?:{re.escape(metric)})?)的?([+]?[0-9]+(?:\.[0-9]+)?)倍'
        if not re.fullmatch(grammar,clean):return fallback
        match=re.search(r'([+-]?\d+(?:\.\d+)?)倍',normal)
        if not match:return fallback
        try:
            info=dict(fallback,refs=[],evidence=[])
            schema=insights._schema(data,prefix)
            numbers,unit,_,_=insights._rows(data,info,prefix,'yoy','yoy',schema)
            if numbers[0]<=0:return fallback
            actual=numbers[1]/numbers[0];claimed=Fraction(match[1])
            info.update(status='MATCH' if actual==claimed else 'MISMATCH',result=insights._format(actual),claim=match[1],formula=f'{numbers[1]} / {numbers[0]} = {insights._format(actual)}倍',reason='年度倍率与证据一致。' if actual==claimed else '年度倍率与证据不符。')
            return info
        except (ValueError,KeyError,IndexError,ZeroDivisionError):return fallback
    normal=normal.replace(str(semantic['current_period'])+'年','').replace(metric,'')
    from omniagent.claims import CITE
    if len(list(CITE.finditer(normal)))>1:return fallback
    clean=CITE.sub('',normal).strip().rstrip('。.!！')
    if clean in ('同比持平','持平'):
        normal='同比增长0%'
    elif not re.fullmatch(r'同比(?:增长|下降)[+]?[0-9]+(?:\.[0-9]+)?(?:%|(?:个)?百分点)',clean):
        return fallback
    info=insights._discover(data,prefix+'，'+normal,c['line'])
    if info is None:return fallback
    info['semantic']=semantic
    return info


def change_hint(text,info):
    if info.get('semantic',{}).get('operation') not in ('annual_change','period_change'):return None
    if info.get('status')!='MISMATCH' or not info.get('result'):return None
    number=Fraction(info['result']);magnitude=insights._format(abs(number))
    suffix='个百分点' if info.get('unit')=='个百分点' else '%'
    replacement='增长'+magnitude+suffix if number>0 else '下降'+magnitude+suffix if number<0 else '持平'
    changed=re.sub(r'(?:增长|下降|提高|提升|增加|减少|降低)(?:了)?[+-]?\d+(?:\.\d+)?(?:%|(?:个)?百分点)',replacement,text,count=1)
    if changed==text and '持平' in text:changed=text.replace('持平',replacement,1)
    return changed if changed!=text else None
