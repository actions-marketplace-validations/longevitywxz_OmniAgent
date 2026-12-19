"""Aggregate anonymous consenting matched trial rows locally, never from app history."""
import argparse
import csv
from datetime import date
import json
from pathlib import Path
import re
from statistics import median

COLUMNS = 'participant_code,group,order,case_id,method,elapsed_s,paused_s,correct,false_accept,interventions,abandoned,voluntary_return,consent_expires'.split(',')


def summarize(rows, as_of):
    pairs={}
    participants={}
    counts={}
    for row in rows:
        if set(row)!=set(COLUMNS) or any(not isinstance(v,str) for v in row.values()):
            raise ValueError('Invalid fields')
        p, group, order, case, method = [row[c] for c in COLUMNS[:5]]
        if (not re.fullmatch('[a-zA-Z0-9_-]{1,40}',p) or not re.fullmatch('[a-zA-Z0-9_-]{1,40}',case)
                or group not in ('office','developer') or order not in ('AB','BA')
                or method not in ('manual','assisted') or date.fromisoformat(row['consent_expires'])<as_of):
            raise ValueError('Invalid group, method, pseudonym or expired permission')
        if participants.setdefault(p,(group,order))!=(group,order):
            raise ValueError('Participant group/order changed')
        if any(not re.fullmatch('[0-9]{1,7}',row[k]) for k in ('elapsed_s','paused_s','interventions')):
            raise ValueError('Use integer seconds and intervention counts')
        active=int(row['elapsed_s'])-int(row['paused_s'])
        if active<=0 or row['voluntary_return'] not in ('','0','1'):
            raise ValueError('Invalid time or return')
        flags=[row[c] for c in ('correct','false_accept','abandoned')]
        if any(v not in ('0','1') for v in flags) or flags.count('1')>1:
            raise ValueError('Invalid outcome')
        pair=pairs.setdefault((p,case),{})
        if method in pair:
            raise ValueError('Duplicate participant/case/method')
        pair[method]=active if flags[0]=='1' else None
        agg=counts.setdefault(group,{}).setdefault(method,dict(tasks=0,correct=0,false_accept=0,abandoned=0,interventions=0))
        agg['tasks']+=1
        for key in ('correct','false_accept','abandoned','interventions'):
            agg[key]+=int(row[key])
    deltas=[pair['manual']-pair['assisted'] for pair in pairs.values()
            if pair.get('manual') and pair.get('assisted')]
    return dict(participants=len(participants),pairs_total=len(pairs),
                incomplete_pairs=sum(len(pair)<2 for pair in pairs.values()),
                both_correct=len(deltas),median_saved_seconds=median(deltas) if deltas else None,groups=counts)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path)
    parser.add_argument('--confirmed-consent',required=True,action='store_true')
    args=parser.parse_args()
    with args.file.open('r',encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f,strict=True)
        if reader.fieldnames!=COLUMNS:
            parser.error('Check the anonymized header in trial.md')
        print(json.dumps(summarize(reader,date.today()),indent=2))


if __name__=='__main__':
    main()
