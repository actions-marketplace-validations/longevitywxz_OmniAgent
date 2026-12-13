"""Explicit local directory checks. No service installation or automatic delivery."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from fnmatch import fnmatchcase
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time

from . import __version__
from .gate import Gate
from .policy import digest
from .tables import MAX_BYTES

_PERIODS = ('changes','daily','weekly','monthly')
_TYPES = {'.json','.jsonl','.yaml','.yml','.csv','.tsv','.md','.markdown','.log'}
_COMPARE = {'report':'sha256','source':'source_sha','policy':'policy_sha',
            'period':'bucket','sdk':'sdk_version','code':'code'}


def _period_key(period, now):
    if period not in _PERIODS:
        raise ValueError('Invalid period')
    if not isinstance(now,datetime) or now.utcoffset() is None:
        raise ValueError('A timezone-aware date and time are required')
    stamp = now.astimezone(timezone.utc)
    year,week,_ = stamp.isocalendar()
    return {'changes':'changes', 'daily':stamp.date().isoformat(), 'weekly':f'{year}-W{week:02}',
            'monthly':stamp.strftime('%Y-%m')}[period],stamp.isoformat()


def _encode(data):
    return (json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)+'\n').encode('utf8')


def _write(path, raw):
    f = tempfile.NamedTemporaryFile(dir=path.parent,delete=False)
    try:
        with f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name,path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def _sha(path):
    if path.suffix.lower() not in _TYPES:
        raise ValueError('Unsupported report type. Select intended files with --pattern.')
    if path.is_symlink() or not path.is_file():
        raise ValueError('A regular report file is required')
    with path.open('rb') as f:
        raw = f.read(MAX_BYTES+1)
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError('Report must be non-empty and at most 1 MiB')
    return sha256(raw).hexdigest()


def _check(db, policy, gate, path, period, bucket, stamp, output):
    report_id = digest([str(policy),str(path),period])
    file_sha = _sha(path)
    key = digest([__version__,bucket,gate.policy_sha,gate.source_sha,file_sha])
    previous = db.execute(
        'SELECT version, fingerprint, payload, checksum FROM history '
        'WHERE report_id=? ORDER BY version DESC LIMIT 1', (report_id,)).fetchone()
    reused = False
    last = None
    if previous:
        version, old_key, raw, checksum = previous
        if sha256(raw).hexdigest() != checksum:
            raise ValueError('Local history is inconsistent. Check the output directory.')
        last = json.loads(raw)['summary']
        reused = old_key == key
    if reused:
        summary = last
    else:
        version = 1 if not previous else previous[0]+1
        decision = gate.check_file(str(path)).to_dict()
        # A writer may have replaced the report between the fingerprint and the read.
        if decision['claims']['sha'] != file_sha or _sha(path) != file_sha:
            raise ValueError('The report changed during verification. Run again.')
        summary = dict(file=path.name,version=version,period=period,bucket=bucket,
                       checked_at=stamp,sdk_version=__version__,sha256=file_sha,
                       source_sha=gate.source_sha,policy_sha=gate.policy_sha,
                       allowed=decision['allowed'],code=decision['code'],status=decision['status'],
                       result=f'history/{report_id}-{version}.json',
                       previous_code=last['code'] if last else None,
                       previous_result=last['result'] if last else None)
        summary['changes'] = [name for name,field in _COMPARE.items()
                              if last and last[field] != summary[field]]
        raw = _encode(dict(summary=summary,decision=decision))
        db.execute('INSERT INTO history VALUES(?,?,?,?,?)',
                   (report_id,version,key,raw,sha256(raw).hexdigest()))
    target = output/'history'/f'{report_id}-{summary["version"]}.json'
    if reused and _sha(path) != file_sha:
        raise ValueError('The report changed during replay. Run again.')
    if (not reused or not target.is_file() or target.stat().st_size != len(raw)
            or target.read_bytes() != raw):
        _write(target,raw)
    return dict(summary,reused=reused)


def run_batch(policy, input_dir, output_dir, *, period='changes', pattern='*', now=None):
    """Check one directory snapshot. A UTC period renews verification even for unchanged input."""
    bucket,stamp = _period_key(period,now if now is not None else datetime.now(timezone.utc))
    policy = Path(policy).resolve()
    folder = Path(input_dir).resolve()
    output = Path(output_dir).resolve()
    if not isinstance(pattern,str) or not pattern or '/' in pattern or '\\' in pattern:
        raise ValueError('Use a single file name or a nonrecursive pattern')
    if folder.is_relative_to(output) or output.is_relative_to(folder) or policy.is_relative_to(output):
        raise ValueError('Choose separate report and output directories. Keep the policy outside the output.')
    if not folder.is_dir():
        raise ValueError('Input must be an existing directory')
    gate = Gate(policy)
    paths = sorted((p for p in folder.iterdir() if fnmatchcase(p.name,pattern) and
                    (p.is_symlink() or not p.is_dir())),key=lambda p:p.name)
    if len(paths) > 2000:
        raise ValueError('Select at most 2000 reports per batch')
    (output/'history').mkdir(parents=True,exist_ok=True)
    reports = []
    errors = 0
    with closing(sqlite3.connect(output/'runs.sqlite3',timeout=60)) as db:
        # Serialize checks against the same local output directory. The database is
        # authoritative; restore missing exported snapshots when replaying a result.
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS history('
                   'report_id TEXT, version INTEGER, fingerprint TEXT, payload BLOB, checksum TEXT,'
                   'PRIMARY KEY(report_id,version))')
        for path in paths:
            try:
                report = _check(db,policy,gate,path,period,bucket,stamp,output)
            except (ValueError,OSError,RecursionError) as exc:
                errors += 1
                report = dict(file=path.name,reused=False,allowed=False,status='ERROR',
                              code='INPUT_ERROR',reason=str(exc)[:500],result=None)
            reports.append(report)
        reused = sum(r['reused'] for r in reports)
        blocked = sum(r['status']=='REVIEW' for r in reports)
        code = 2 if errors or not reports else 1 if blocked else 0
        batch = dict(period=period,bucket=bucket,scanned_at=stamp,total=len(reports),
                     checked=len(reports)-reused-errors,reused=reused,errors=errors,
                     allowed=sum(r['allowed'] for r in reports),blocked=blocked,
                     reports=reports,exit_code=code)
        if not reports:
            batch['reason'] = 'No reports matched the input pattern'
        _write(output/'latest.json',_encode(batch))
        db.commit()
    return batch


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy',required=True,help='Trusted Gate policy JSON or YAML')
    parser.add_argument('--input',required=True,help='Directory containing reports only')
    parser.add_argument('--output',required=True,help='Dedicated local results directory')
    parser.add_argument('--pattern',default='*',help='Case-sensitive file pattern, e.g. *.json')
    parser.add_argument('--period',choices=_PERIODS,default='changes',help='Calendar periods use UTC')
    parser.add_argument('--watch',action='store_true',help='Repeat in the foreground until interrupted')
    parser.add_argument('--interval',type=int,default=60,help='Seconds to wait between foreground checks')
    parser.add_argument('--cycles',type=int,help='Exit after this many foreground checks')
    args = parser.parse_args(argv)
    if not 1 <= args.interval <= 86400:
        parser.error('Use an interval between 1 and 86400 seconds')
    if args.cycles is not None and (args.cycles < 1 or not args.watch):
        parser.error('--cycles requires --watch and a positive count')
    count = worst = 0
    try:
        while True:
            try:
                info = run_batch(args.policy,args.input,args.output,period=args.period,pattern=args.pattern)
            except (OSError,ValueError,sqlite3.Error,RecursionError) as exc:
                info = dict(exit_code=2,error=str(exc)[:500])
            print(json.dumps(info,allow_nan=False),flush=True)
            worst = max(worst,info['exit_code'])
            count += 1
            if not args.watch or (args.cycles and count >= args.cycles):
                return worst
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
