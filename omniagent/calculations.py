"""Deterministic calculations for explicitly selected evidence, no expression language."""
from collections import defaultdict
from fractions import Fraction
import re

_LIMIT = 2000
_INPUT = re.compile(r'[+-]?[0-9]{1,128}(?:\.[0-9]{1,128})?')
_CLAIM = re.compile(r'[+-]?[0-9]{1,512}(?:\.[0-9]{1,512}|/[1-9][0-9]{0,511})?')
_STATS = {'sum','mean','max','min','count'}
_PAIRS = {'yoy','mom','percent','diff'}
_UNIT_GROUPS = (
    {'元':1, '万元':10000, '亿元':100000000},
    {'μg':1, 'ug':1, 'mg':1000, 'g':10**6, 'kg':10**9, 't':10**12},
    {'mm':1, 'cm':10, 'm':1000, 'km':10**6},
    {'μs':1, 'us':1, 'ms':1000, 's':10**6, 'min':60*10**6, 'h':3600*10**6},
    {'J':1, 'kJ':1000, 'Wh':3600, 'kWh':3600000},
    {'mW':1, 'W':1000, 'kW':10**6},
    {'B':1, 'KB':1000, 'MB':10**6, 'GB':10**9, 'KiB':1024, 'MiB':2**20, 'GiB':2**30},
    {'%':1, '比值':100, 'ratio':100},
)


def _number(raw, *, claim=False):
    if type(raw) is int and raw.bit_length() <= (1701 if claim else 426):
        raw = str(raw)
    regex = _CLAIM if claim else _INPUT
    if not isinstance(raw,str) or not regex.fullmatch(raw):
        raise ValueError('请提供普通十进制字符串或整数，原始数值整数和小数部分各限 128 位。')
    return Fraction(raw)


def _format(number):
    """Finite decimal expansion when exact; otherwise keep the reduced fraction."""
    if number.denominator == 1:
        return str(number.numerator)
    den = number.denominator
    a = b = 0
    while den % 2 == 0:
        den //= 2
        a += 1
    while den % 5 == 0:
        den //= 5
        b += 1
    if den != 1:
        return str(number)
    scale = max(a,b)
    digits = str(abs(number.numerator) * 2**(scale-a) * 5**(scale-b)).zfill(scale+1)
    return ('-' if number < 0 else '') + digits[:-scale] + '.' + digits[-scale:]


def _label(value, *, optional=False):
    if not isinstance(value,str) or len(value) > 256 or not value.isprintable():
        raise ValueError('标签必须是 256 字符以内的文本。')
    if value != value.strip() or (not optional and not value):
        raise ValueError('标签须非空且不能包含首尾空格。')
    return value


def _labels(values, size):
    if not isinstance(values,list) or len(values) != size:
        raise ValueError('分组、单元格引用或单位列表需要与数值逐一对应。')
    return [_label(v) for v in values]


def _aggregate(op, data):
    if op == 'sum':
        return sum(data), ' + '.join(map(_format,data))
    if op == 'mean':
        return sum(data)/len(data), '(' + ' + '.join(map(_format,data)) + ') / ' + str(len(data))
    value = {'max':max,'min':min,'count':len}[op](data)
    return value, op + '(' + ', '.join(map(_format,data)) + ')'


def _pair(op, data):
    x,y = data
    a,b = map(_format, data)
    if op == 'diff':
        return y-x, f'{b} - {a}'
    if op == 'percent':
        if not y:
            raise ValueError('百分比的分母为零，无法计算。')
        return x/y*100, f'{a} / {b} × 100'
    if not x:
        raise ValueError('基期为零，无法计算增长率。')
    return (y-x)/x*100, f'({b} - {a}) / {a} × 100'


def _convert(data, unit, target):
    for scales in _UNIT_GROUPS:
        if unit in scales and target in scales:
            multiplier = Fraction(scales[unit], scales[target])
            return data[0]*multiplier, f'{_format(data[0])} {unit} × ({multiplier})'
    raise ValueError('没有匹配的同维度单位换算规则。')


def _compare(result, claim):
    if isinstance(result,dict):
        if not isinstance(claim,dict):
            raise ValueError('分组声明需要同名键的 JSON 对象。')
        return {k:_number(v, claim=True) for k,v in claim.items()} == result
    if isinstance(result,list):
        if not isinstance(claim,list):
            raise ValueError('排名声明需要与原始数据顺序一致的数组。')
        return [_number(v, claim=True) for v in claim] == result
    return _number(claim, claim=True) == result


def calculate(request:dict) -> dict:
    """Recompute a bounded, explicit operation. Selection and period identity are host-owned."""
    if not isinstance(request,dict):
        raise ValueError('请提供计算对象。')
    op = request.get('op')
    if not isinstance(op,str) or op not in _STATS | _PAIRS | {'group','rank','convert'}:
        raise ValueError('请选择支持的计算类型。')
    allowed = {'op','values','refs','units','unit','claim','claim_unit'}
    allowed.update({'group':{'groups','aggregate'}, 'rank':{'order'}, 'convert':{'to_unit'}}.get(op,()))
    if set(request) - allowed:
        raise ValueError('请求中含有与当前计算无关的字段。')
    values = request.get('values')
    if not isinstance(values,list) or not 1 <= len(values) <= _LIMIT:
        raise ValueError('需要 1–2000 个数值。')
    size = len(values)
    if (op in _PAIRS and size != 2) or (op == 'convert' and size != 1):
        raise ValueError('比率、增长率与差值需要两个数值，换算只接受一个数值。')
    data = [_number(x) for x in values]
    refs = _labels(request['refs'],size) if 'refs' in request else []
    unit = _label(request.get('unit',''), optional=True)
    if 'units' in request:
        units = _labels(request['units'],size)
        if any(u != (unit or units[0]) for u in units):
            raise ValueError('输入单位不一致，请先显式换算。')
        unit = units[0]
    output_unit = unit
    details = {}
    if op == 'group':
        groups = _labels(request.get('groups'),size)
        agg = request.get('aggregate','sum')
        if not isinstance(agg,str) or agg not in _STATS:
            raise ValueError('分组聚合支持 sum、mean、min、max、count。')
        if agg == 'count':
            output_unit = ''
        by_group = defaultdict(list)
        for label,item in zip(groups,data):
            by_group[label].append(item)
        actual = {}
        lines = []
        for label,items in by_group.items():
            actual[label], expr = _aggregate(agg,items)
            lines.append(f'{label} ⋅ {expr} = {_format(actual[label])}{output_unit}')
        details.update(groups=groups,aggregate=agg)
        result = {k:_format(v) for k,v in actual.items()}
        formula = '\n'.join(lines)
    elif op == 'rank':
        order = request.get('order','desc')
        if order not in ('asc','desc'):
            raise ValueError('排名方向需要 asc 或 desc。')
        ranks = {}
        for pos, value in enumerate(sorted(data, reverse=order=='desc'),1):
            ranks.setdefault(value,pos)
        actual = [ranks[x] for x in data]
        output_unit = ''
        result = list(map(str,actual))
        details.update(order=order)
        formula = f"rank({', '.join(map(_format,data))}, {order}) = [{', '.join(result)}]"
    else:
        if op == 'convert':
            output_unit = _label(request.get('to_unit'))
            actual,expr = _convert(data,unit,output_unit)
        elif op in _PAIRS:
            actual,expr = _pair(op,data)
            if op != 'diff':
                output_unit = '%'
        else:
            actual,expr = _aggregate(op,data)
            if op == 'count':
                output_unit = ''
        result = _format(actual)
        formula = f'{expr} = {result}{output_unit}'

    status = 'CALCULATED'
    reason = '已复算所选数值，尚未提供报告声明。'
    english = 'Recomputed from the selected values. No claim was supplied.'
    if 'claim' in request:
        stated_unit = _label(request.get('claim_unit',output_unit),optional=True)
        same = _compare(actual,request['claim'])
        if stated_unit != output_unit:
            status,reason = 'MISMATCH','声明的单位与计算结果单位不一致。'
            english = 'The stated unit differs from the result unit.'
        elif not same:
            status,reason = 'MISMATCH','声明值与精确复算结果不一致。'
            english = 'The claim differs from the exact result.'
        else:
            status,reason = 'MATCH','声明值与所选数值的复算结果一致。'
            english = 'The claim matches the result for the selected values.'
        claim = request['claim']
        details.update(claim=claim.copy() if isinstance(claim,(list,dict)) else claim,claim_unit=stated_unit)
    elif 'claim_unit' in request:
        raise ValueError('请同时提供声明值和单位。')
    return dict(op=op, status=status, result=result, unit=output_unit, formula=formula,
                reason=reason, reason_en=english, refs=refs, values=list(values), input_unit=unit, **details)
