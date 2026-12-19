"""Reconcile reproducibility tables with per-seed scores. No Markdown execution."""
import csv
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from io import StringIO
import re


def reconcile(raw, markdown):
    def invalid():
        raise ValueError('请核对表头、列数和数值。每组至少两个不重复整数种子，Markdown 每组最多一行。')

    def score(s):
        if not re.fullmatch(r'[+-]?[0-9]{1,16}(?:\.[0-9]{1,16})?',s):
            invalid()
        return Decimal(s)

    header = ['model','version','seed','score']
    data = csv.reader(StringIO(raw.removeprefix('\ufeff')), strict=True)
    if next(data,None) != header:
        invalid()
    groups = {}
    for i,row in enumerate(data):
        if i>=2000 or len(row)!=4:
            invalid()
        model,version,seed,value = [s.strip() for s in row]
        if not model or not version or not re.fullmatch('[0-9]{1,16}',seed):
            invalid()
        group = groups.setdefault((model,version),{})
        if int(seed) in group:
            invalid()
        group[int(seed)] = score(value)
    if not groups or any(len(g)<2 for g in groups.values()):
        invalid()
    lines = [[s.strip() for s in line.strip().removeprefix('|').removesuffix('|').split('|')]
             for line in markdown.splitlines() if line.strip()]
    if (not 2<=len(lines)<=2002 or any(len(row)!=4 for row in lines)
            or [s.lower() for s in lines[0]]!=['model','version','mean','std']
            or any(not re.fullmatch(':?-{1,}:?',s) for s in lines[1])):
        invalid()
    claims = {}
    for m,v,a,b in lines[2:]:
        if not m or not v or (m,v) in claims:
            invalid()
        claims[m,v] = (score(a),score(b))
    rows = []
    with localcontext() as ctx:
        ctx.prec = 90
        ctx.rounding = ROUND_HALF_EVEN
        for k in sorted(set(groups)|set(claims)):
            values = list(groups.get(k,{}).values())
            n = len(values)
            mean = std = None
            state,reason = 'MISSING','缺少对应实验记录'
            if n:
                avg = sum(values)/n
                sd = (sum((x-avg)**2 for x in values)/(n-1)).sqrt()
                mean,std = [f'{x:.2f}' for x in (avg,sd)]
                if k not in claims:
                    reason = '报告未列出本组'
                else:
                    mismatch = [s for s,x,y in zip(('均值','样本标准差'),claims[k],(mean,std)) if x!=Decimal(y)]
                    state = 'MISMATCH' if mismatch else 'MATCH'
                    reason = '、'.join(mismatch)+'不符' if mismatch else '均值与样本标准差一致'
            rows.append(dict(model=k[0],version=k[1],n=n,mean=mean or '—',std=std or '—',
                             status=state,reason=reason,seeds=sorted(groups.get(k,{}))))
    return dict(rows=rows,total=len(rows),passed=sum(r['status']=='MATCH' for r in rows))
