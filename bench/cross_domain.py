"""Build OA-Cross-1 or replay a submission on a local OmniAgent installation.

The task projection strips expectations. The scorer is in bench.submissions.
See docs/cross-domain.md for provenance, source attribution and limitations.
"""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DATASET = 'oa-cross-1'


def save(path, obj):
    with path.open('x', encoding='utf8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write('\n')


def digest(data):
    return sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def plain(number):
    return format(Decimal(number).normalize(), 'f')


def public_tables(raw):
    for key, title, english, place, measure, unit in [
        ('people','人口统计','Population','挪威','人口','人'),
        ('air','航空运输','Air transport','日本','航空客运量','人'),
        ('mobile','移动通信','Telecommunications','德国','每百人移动订阅量','个'),
        ('land','森林资源','Forestry','加拿大','森林面积','平方公里'),
    ]:
        obs=raw[key]
        rows=[[place, year, plain(value),unit] for year,value in sorted(obs['points'])]
        yield key,title,english,obs['url'],['国家','年份',measure,'单位'],rows,[f'{place}{y}年' for _,y,_,_ in rows]
    rows=[['2020', f'{i}月', raw['quake'+str(i)]['points'][0],'次'] for i in range(1,5)]
    yield ('quake','地震目录','Earthquake catalog','https://earthquake.usgs.gov/fdsnws/event/1/',
           ['年份','月份','地震事件数','单位'],rows,[f'2020年{m}' for _,m,_,_ in rows])
    rows=[['NumPy',v,raw['numpy'+v]['points'][0],'个'] for v in ['2.0.0','2.1.0','2.2.0','2.3.0']]
    yield ('files','软件发布','Package releases','https://pypi.org/project/numpy/',
           ['项目','版本','发行文件数','单位'],rows,[f'NumPy {v} ' for _,v,_,_ in rows])


def generate():
    raw=json.loads((HERE/'observations.json').read_text('utf8'))['observations']
    families=[]
    cases=[]

    def table(key,name,en,url,cols,rows):
        families.append(dict(id=key,name=name,en=en,kind='public' if url else 'constructed',url=url))
        source=dict(name=key+'.csv',columns=cols,rows=rows)
        rule=dict(keys=list(range(len(cols)-2)),value=len(cols)-2,unit=len(cols)-1)

        def emit(text,expected):
            case=dict(family=key,source=source,rule=rule,text=text)
            cases.append(dict(id=digest(case)[:16],**case,expected=expected))
        return emit

    for key,title,english,url,cols,rows,labels in public_tables(raw):
        add=table(key,title,english,url,cols,rows)
        for i,(_,_,amount,unit) in enumerate(rows):
            prefix=labels[i]+cols[2]
            positive=f'{prefix}为{amount}{unit}[R{i+1}]。'
            add(positive,True)
            # One single edit per negative. Rotate faults so row order does not predict their type.
            errors=[positive.replace(f'[R{i+1}]',f'[R{(i+1)%4+1}]'),
                    f'{prefix}为{plain(Decimal(amount)+1)}{unit}[R{i+1}]。',
                    f'{prefix}并非{amount}{unit}[R{i+1}]。',
                    f'{prefix}为{amount}吨[R{i+1}]。']
            add(errors[(len(families)+i)%4],False)

    # Different subjects share one figure. All magnitudes here are exact terminating percentages.
    for key,title,en,subject,metric,unit,base,change,period,op in [
        ('logistics','仓储物流','Logistics','华东','订单量','件',250,20,'季度','环比'),
        ('energy','用电统计','Electricity','华北','用电量','千瓦时',480,-25,'月份','环比'),
        ('cloud','云服务','Cloud service','华西','请求量','次',600,15,'季度','同比'),
        ('retail','门店运营','Retail','华中','销量','箱',320,-10,'月份','同比'),
        ('factory','工厂生产','Manufacturing','华南','产量','台',180,-20,'季度','环比'),
        ('transit','客流分析','Ridership','东北','客流量','人',400,25,'月份','环比')
    ]:
        now='一季度' if period=='季度' else '1月'
        prev=now if op=='同比' else '四季度' if period=='季度' else '12月'
        amount=str(base*(100+change)//100)
        other='西南'
        rows=[['2024',prev,subject,str(base),unit],['2024',prev,other,str(base+11),unit],
              ['2025',now,subject,amount,unit],['2025',now,other,amount,unit]]
        order=sorted(range(4),key=lambda j:digest([key,j]))
        add=table(key,title,en,'',['年份',period,'地区',metric,'单位'],[rows[j] for j in order])
        ref=order.index(2)+1
        other_ref=order.index(3)+1
        start=f'2025年{now}{subject}{metric}为{amount}{unit}[R{ref}]'
        word,opposite=('增长','下降') if change>0 else ('下降','增长')
        rate=abs(change)
        add(start+'。',True)
        for verb in [word,word+'了','增加' if change>0 else '减少']:
            add(f'{start}，{op}{verb}{rate}%。',True)
        add(f'{start}，{op}{opposite}{rate}%。',False)
        add(f'{start}，{op}{word}{rate+3}%。',False)
        add(f'{start}，{op}没有{word}{rate}%。',False)
        add(start.replace(f'[R{ref}]',f'[R{other_ref}]')+'。',False)
    assert len(cases)==len({r['id'] for r in cases})==96
    assert sum(r['expected'] for r in cases)==48
    return dict(schema=1,dataset=DATASET,families=families,cases=sorted(cases,key=lambda c:c['id']))


def tasks(data):
    return dict(schema=1,dataset=data['dataset'],tasks=[
        {k:c[k] for k in ('id','family','source','rule','text')} for c in data['cases']])


def load_processor():
    try:
        from omniagent.studio.desk import process
    except ModuleNotFoundError as exc:
        if exc.name!='omniagent.studio':
            raise
        from studio.desk import process
    return process


def decide(result):
    codes=[e['status'] for e in result['entries']]
    if result.get('unparsed'):
        codes.append('UNCOVERED')
    if result['complete']:
        return 'allow',codes
    explicit={'VALUE_MISMATCH','CITATION_KEY_MISMATCH','UNIT_MISMATCH','RELATION_MISMATCH',
              'GROUP_CONFLICT','SOURCE_CONFLICT','CITATION_INVALID'}
    return ('block' if explicit.intersection(codes) else 'review'),codes


def run(data, out):
    import omniagent
    process=load_processor()
    inputs=tasks(data)
    out.mkdir(parents=True,exist_ok=False)
    meta=dict(dataset=DATASET,script=sha256(Path(__file__).read_bytes()).hexdigest(),tasks_hash=digest(inputs),
              engine=omniagent.__version__,seed=None,budget='96 CPU checks, no network',command=sys.argv,python=sys.version)
    save(out/'prepared.json',meta)
    preds=[]
    details=[]
    for case in inputs['tasks']:
        try:
            result=process(dict(source=case['source'],rule=case['rule'],text=case['text'],mode='suggest'))
            decision,codes=decide(result)
            notes=[e['reason'] for e in result['entries']]
        except Exception as exc:
            decision,codes,notes='error',['RUN_ERROR'],[str(exc)]
        preds.append(dict(id=case['id'],decision=decision))
        details.append(dict(id=case['id'],decision=decision,codes=codes,notes=notes))
    save(out/'predictions.json',dict(schema=1,dataset=DATASET,system='Studio '+meta['engine'],predictions=preds))
    save(out/'details.json',details)
    passed=all(r['decision']!='error' for r in preds)
    save(out/'manifest.json',dict(meta,status='completed' if passed else 'failed',results_hash=digest(details)))
    if not passed:
        raise SystemExit(1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--freeze',action='store_true',help='Generate the published input projection before evaluation.')
    args=parser.parse_args()
    data=generate()
    if args.freeze:
        save(args.out,data)
    else:
        run(data,args.out)


if __name__=='__main__':
    main()
