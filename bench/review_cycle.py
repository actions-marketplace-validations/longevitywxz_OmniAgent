"""Replay the published, targeted annual-change examples locally.

Run python -m bench.review_cycle --out new-directory from the repository.
An old wheel may be tested by running this file from a separate environment.
The fixed fixtures are engineering regressions, not a leaderboard sample.
"""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import sys
import omniagent
try:
    from omniagent.studio.desk import process
except ModuleNotFoundError as exc:
    if exc.name != 'omniagent.studio':
        raise
    from studio.desk import process


def check(value, text, **options):
    return process(dict(source=dict(name='years.csv',columns=['年份','收入','单位'],
                                    rows=[['2024','100','万元'],['2025',value,'万元']]),
                        text=text,rule=dict(keys=[0],value=1,unit=2),mode='suggest',**options))


def repair_cases():
    for value, expected, wrong in [
        ('120','增长20%',['下降20%','下降30%','增长30%']),
        ('80','下降20%',['增长20%','增长30%','下降30%']),
        ('100','持平',['增长20%','下降20%'])
    ]:
        prefix=f'2025年收入为{value}万元[R2]，'
        for claim in wrong:
            text=prefix+'同比'+claim+'。'
            before=check(value,text)
            entries=before['entries']
            item=dict(text=text,target=expected,offered=False,successful=False,damaged=False)
            if len(entries)==2 and entries[1].get('suggestion'):
                after=check(value,text,edits={'1':dict(original=entries[1]['original'],accept=True)})
                fixed=after['revised']
                again=check(value,fixed)
                first=again['entries'][:1]
                damaged=not (fixed.startswith(prefix) and first and first[0]['status']=='MATCH')
                item.update(offered=True,revised=fixed,damaged=damaged,
                            successful=not damaged and after['complete'] and again['complete']
                            and fixed!=text and expected in fixed and len(again['entries'])==2)
            yield item


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--fixture',type=Path,default=Path(__file__).resolve().parents[1]/'docs/benchmark-results.json')
    args=parser.parse_args()
    fixtures=args.fixture.read_bytes()
    cases=json.loads(fixtures)['cases']
    assert len(cases)==len({x['id'] for x in cases})==20
    args.out.mkdir(parents=True,exist_ok=False)
    def save(name,obj):
        (args.out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    manifest=dict(version=omniagent.__version__,python=sys.version,command=sys.argv,status='prepared',
                  script=sha256(Path(__file__).read_bytes()).hexdigest(),fixture=sha256(fixtures).hexdigest(),
                  budget='offline deterministic CPU, 20 decisions and 8 repairs',seed=None)
    save('manifest.json',manifest)
    manifest['status']='failed'
    try:
        rows=[]
        for case in cases:
            actual=check(case['current'],case['text'])
            rows.append(dict(id=case['id'],expected=case['expected'],actual=actual['complete'],
                             codes=[e['status'] for e in actual['entries']]))
        fixes=list(repair_cases())
        save('decisions.json',rows)
        save('repairs.json',fixes)
        wrong=[r['id'] for r in rows if r['actual']!=r['expected']]
        result=dict(rows=len(rows),mismatched=wrong,total=len(fixes),
                    **{k:sum(r[k] for r in fixes) for k in ('offered','successful','damaged')})
        save('summary.json',result)
        print(json.dumps(result))
        manifest['status']='completed'
        if wrong or result['successful']!=len(fixes) or result['damaged']:
            raise SystemExit(1)
    finally:
        save('manifest.json',manifest)


if __name__=='__main__':
    main()
