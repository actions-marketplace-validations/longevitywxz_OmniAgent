"""Explicit calendar periods and nearest-metric binding, without rounding."""
import re
from fractions import Fraction
from omniagent import claims
from . import insights


def applicable(data,c):
    names=[data['source']['columns'][k].lower() for k in data['rule']['keys']]
    return ('倍' not in c['text'] and bool(re.search(r'同比|环比|持平',c['text'])) and
            ('环比' in c['text'] or any(n in ('季度','季','quarter','q','月','月份','month') for n in names) or len(data['rule'].get('values',[]))>1))


def interpret(data,c,raw):
    from .semantic import NEG,QUAL
    text=c['text'];src=data['source'];rule=data['rule'];cols=src['columns']
    semantic=dict(operation='period_change',polarity='negative' if NEG.search(text) else 'affirmative',
                  direction='flat' if '持平' in text else 'decrease' if '下降' in text else 'increase',current_period=None,base_period=None)
    info=dict(status='REVIEW',op='mom' if '环比' in text else 'yoy',reason='期间、主体、指标或关系不唯一，请核对。',
              metric='',refs=[],evidence=[],result='',unit='%',semantic=semantic)
    try:
        if NEG.search(text) or QUAL.search(text):return info
        scope=c.get('_qualifier_context','')
        if re.search(r'假设|假定|预计|预测',scope):return info
        if NEG.search(scope) and not (text.startswith('但') and '未达目标' in scope):return info
        clean=claims.CITE.sub('',text).strip().rstrip('。.!！')
        clean=re.sub(r'^但','',clean)
        match=re.fullmatch(r'(同比|环比)(?:(增长|下降|提高|提升|增加|减少|降低)(?:了)?([+]?[0-9]+(?:\.[0-9]+)?)(%|(?:个)?百分点)|(持平))',clean)
        if not match:return info
        op='mom' if match[1]=='环比' else 'yoy';info['op']=op
        # Extract raw prefix by position, including repeated identical sentences.
        a=max(data['text'].rfind(k,0,c['_start']) for k in '。！？；;\n')+1
        context=data['text'][a:c['_start']]
        values=rule.get('values',[rule['value']])
        mentions=[(m.start(),v) for v in values for m in re.finditer(re.escape(cols[v]),context)]
        if not mentions:return info
        v=max(mentions)[1];info['metric']=cols[v];semantic['metric']=cols[v]
        # The nearest point clause owns this relation. Previous conditions can
        # fill only uniquely absent dimensions; multiple explicit periods refuse.
        point=context[max(context.rfind('，',0,max(mentions)[0]),context.rfind(',',0,max(mentions)[0]))+1:]
        dates=insights._date_columns(cols,rule['keys'])
        period=insights._period(point)
        if any(indices and period[i] is None for i,indices in enumerate(dates)):
            inherited=insights._period(context)
            period=tuple(x if x is not None else inherited[i] for i,x in enumerate(period))
        if any(bool(indices)!=(value is not None) for indices,value in zip(dates,period)):return info
        timeop='yoy' if op=='mom' and period[0] and period[1] is None and period[2] is None else op
        base=insights._previous(period,timeop)
        stamp=lambda p:dict(year=p[0],quarter=p[1],month=p[2])
        semantic.update(current_period=stamp(period),base_period=stamp(base),period_granularity='quarter' if period[1] else 'month' if period[2] else 'year')
        prefix=(str(period[0])+'年' if period[0] else '')+(str(period[1])+'季度' if period[1] else '')+(str(period[2])+'月' if period[2] else '')
        subject={}
        for k in rule['keys']:
            if any(k in indices for indices in dates):continue
            vocabulary={row[k] for row in src['rows']}
            hits=[x for x in vocabulary if x and x in point]
            if not hits:hits=[x for x in vocabulary if x and x in context]
            if len(hits)!=1:return info
            prefix+=hits[0];subject[cols[k]]=hits[0]
        semantic['subject']=subject;prefix+=cols[v]
        local=dict(data,rule=dict(rule,value=v,values=[v]))
        schema=insights._schema(local,prefix)
        operation='points' if match[4] and '百分点' in match[4] else op
        numbers,unit,weights,pair=insights._rows(local,info,prefix,operation,timeop,schema)
        actual,outunit,formula=insights._compute(operation,numbers,unit,weights,pair,prefix)
        claim=Fraction(match[3]) if match[3] else Fraction(0)
        if match[2] in ('下降','减少','降低'):claim=-claim
        if match[4] and ('个百分点' if '百分点' in match[4] else '%')!=outunit:return info
        for i,e in enumerate(info['evidence']):
            e.update(role='base_value' if i==0 else 'current_value',period=stamp(base if i==0 else period))
        info.update(status='MATCH' if actual==claim else 'MISMATCH',result=insights._format(actual),unit=outunit,
                    claim=insights._format(claim),formula=formula+' = '+insights._format(actual)+outunit,
                    reason='同主体同口径期间变化与原表一致。' if actual==claim else '期间变化幅度或方向与原表不符。')
        return info
    except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError) as exc:
        info['reason']=str(exc) or info['reason'];return info
