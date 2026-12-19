"""Independent verifier for oa-delivery/1. Reads snapshots, never runs a producer."""
import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat

SCHEMA = 'oa-delivery/1'
_POLICY_FIELDS = {'schema','sources','join','group','left','right','unit'}
_FILES = ('report.json','report.csv','report.md')
_ALIASES = ('orders','rates')
_POLICY_LIMIT = 65536
_CSV_LIMIT = 1 << 20
_REPORT_LIMIT = 4 << 20
_MISSING = {'','na','n/a','none','null','unknown','nan','?','-','--','—','未知','缺失','未提供'}


class _Reject(Exception):
    def __init__(self, file, code, reason, **details):
        self.issue = dict(file=file,code=code,reason=reason,**details)


def _hash(raw):
    return sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()


def _json(raw, file):
    def unique(pairs):
        d = {}
        for k,v in pairs:
            if k in d:
                raise ValueError
            d[k] = v
        return d

    def invalid(token):
        raise ValueError

    try:
        return json.loads(raw.decode('utf8'),object_pairs_hook=unique,parse_float=invalid,parse_constant=invalid)
    except (ValueError, RecursionError):
        raise _Reject(file,'INVALID_JSON','Invalid JSON, duplicate key or non-integer number.') from None


def _limit(file, raw, limit):
    if type(raw) is not bytes or not 0 < len(raw) <= limit:
        raise _Reject(file,'INPUT_SIZE','Expected nonempty bytes within size limit.')
    return raw


def _plain(name):
    return (type(name) is str and 1 <= len(name) <= 128 and name == name.strip()
            and name.isprintable())


def _config(policy):
    error = _Reject('policy','INVALID_POLICY','Check schema, source filenames and column mapping.')
    if type(policy) is bytes:
        policy = _json(_limit('policy',policy,_POLICY_LIMIT),'policy')
    if type(policy) is not dict or set(policy)!=_POLICY_FIELDS or policy['schema']!=SCHEMA:
        raise error
    files = policy['sources']
    if type(files) is not dict or set(files)!=set(_ALIASES):
        raise error
    for f in files.values():
        if (not _plain(f) or f.startswith('.') or not f.lower().endswith('.csv')
                or any(c in f for c in '/\\:*?"<>|') or PureWindowsPath(f).is_reserved()):
            raise error
    if files['orders'].casefold()==files['rates'].casefold():
        raise error
    for names in (policy['join'],policy['group']):
        if type(names) is not list or not 1<=len(names)<=32:
            raise error
    for side in (policy['group']+[policy['left']], [policy['right'],policy['unit']]):
        names = policy['join'] + side
        if (len(names)>32 or not all(_plain(n) for n in names)
                or len(set(n.casefold() for n in names))!=len(names)):
            raise error
    return _json(_limit('policy',_canonical(policy),_POLICY_LIMIT),'policy')


def _fixed(value, file, row):
    if not re.fullmatch(r'[+-]?[0-9]{1,18}(?:\.[0-9]{1,8})?', value):
        raise _Reject(file,'INVALID_NUMBER','Use ordinary decimal numbers (18+8 digits).',record=row)
    whole,_,frac = value.lstrip('+-').partition('.')
    return (-1 if value.startswith('-') else 1)*int(whole+frac.ljust(8,'0'))


def _total(value):
    whole,frac = divmod(abs(value),10**16)
    return ('-' if value<0 else '')+f'{whole}.{frac:016d}'.rstrip('0').rstrip('.')


def _label(value, file, row):
    if (not _plain(value) or value.casefold() in _MISSING or len(value)>64 or
            not value[0].isalnum() or not all(c.isalnum() or c in ' ._-' for c in value)):
        raise _Reject(file,'INVALID_LABEL','Invalid group or unit label.',record=row)
    return value


def _read_source(p, alias, raw):
    file = p['sources'][alias]
    left = alias=='orders'
    labels = p['group'] if left else [p['unit']]
    metric = p['left'] if left else p['right']
    result = {}
    try:
        text = raw.decode('utf-8-sig')
        if '\x00' in text:
            raise ValueError
        reader = csv.reader(StringIO(text,newline=''),strict=True)
        header = next(reader,[])
        if (not 1<=len(header)<=32 or not all(_plain(n) for n in header)
                or len(set(n.casefold() for n in header))!=len(header)
                or not set(p['join']+labels+[metric]).issubset(header)):
            raise _Reject(file,'INVALID_COLUMNS','Missing, duplicate or invalid columns.')
        for i,record in enumerate(reader,1):
            if i>2000 or len(record)!=len(header):
                raise _Reject(file,'INVALID_RECORD','Invalid width or too many rows.',record=i)
            fields = dict(zip(header,record))
            key = tuple(fields[n] for n in p['join'])
            if any(v!=v.strip() or not v.isprintable() or v.casefold() in _MISSING for v in key):
                raise _Reject(file,'INVALID_KEY','Missing or ambiguous join key.',record=i)
            if key in result:
                raise _Reject(file,'DUPLICATE_KEY','Join keys must be unique.',record=i)
            result[key] = (i,tuple(_label(fields[n],file,i) for n in labels),_fixed(fields[metric],file,i))
        if not result:
            raise _Reject(file,'EMPTY_TABLE','Expected data records.')
    except (ValueError,csv.Error):
        raise _Reject(file,'INVALID_CSV','Malformed UTF-8 CSV.') from None
    return result


def _recompute(p, sources):
    orders,rates = (_read_source(p,a,sources[a]) for a in _ALIASES)
    if orders.keys()!=rates.keys():
        raise _Reject('sources','JOIN_MISMATCH','Source key sets must be identical.')
    buckets = {}
    for k,(i,group,left) in orders.items():
        j,(unit,),right = rates[k]
        bucket = buckets.setdefault(group,dict(unit=unit,refs=[],sum=0))
        if unit!=bucket['unit']:
            raise _Reject('rates','MIXED_UNITS','A group has inconsistent units.',record=j)
        bucket['sum'] += left*right
        bucket['refs'].append([i,j])
    return [dict(group=list(group),unit=b['unit'],total=_total(b['sum']),refs=b['refs'])
            for group,b in sorted(buckets.items())]


def _check_json(raw, rows, hashes):
    file = 'report.json'
    obj = _json(raw,file)
    if type(obj) is not dict or set(obj)!={'schema','sources','rows'} or obj['schema']!=SCHEMA:
        raise _Reject(file,'SCHEMA_MISMATCH','Unexpected fields or schema.')
    if obj['sources']!=hashes:
        raise _Reject(file,'SOURCE_MISMATCH','Raw source digests differ.')
    data = obj['rows']
    if type(data) is not list or len(data)!=len(rows):
        raise _Reject(file,'COVERAGE_MISMATCH','Unexpected number of groups.')
    for i,(actual,expected) in enumerate(zip(data,rows),1):
        if type(actual) is not dict or set(actual)!=set(expected):
            raise _Reject(file,'SCHEMA_MISMATCH','Check row fields.',record=i)
        for name,ref in expected.items():
            # Comparing canonical values distinguishes an integer 1 from JSON true.
            if _canonical(actual[name])!=_canonical(ref):
                raise _Reject(file,'ROW_MISMATCH','Check group, order, total, unit and citations.',
                              record=i,field=name)


def _check_text(file, raw, rows):
    md = file.endswith('.md')
    expected = (['| group | total | unit | refs |','| --- | --- | --- | --- |']
                if md else ['group,total,unit,refs'])
    for row in rows:
        refs = ';'.join(f'{i}:{j}' for i,j in row['refs'])
        # Labels cannot contain quotes, commas, pipes, slashes or newlines.
        fields = [' / '.join(row['group']),row['total'],row['unit'],refs]
        expected.append('| '+' | '.join(fields)+' |' if md else ','.join(fields))
    actual = raw.replace(b'\r\n',b'\n')
    if actual!=('\n'.join(expected)+'\n').encode():
        lines = actual.split(b'\n',len(expected)+1)
        first = next((i for i,line in enumerate(expected,1)
                      if i>len(lines) or lines[i-1]!=line.encode()),len(expected)+1)
        raise _Reject(file,'CONTENT_MISMATCH','Canonical rendering differs from host evidence.',line=first)


def _decision(issues, **metadata):
    return dict(allowed=not issues,status='REVIEW' if issues else 'ALLOW',
                code=issues[0]['code'] if issues else 'MATCH',issues=issues,**metadata)


def _failure(exc):
    if isinstance(exc,_Reject):
        return _decision([exc.issue])
    return _decision([dict(file='input',code='INVALID_INPUT',reason='Check input type, encoding and paths.')])


def _prepare(policy,sources):
    p = _config(policy)
    if type(sources) is not dict or set(sources)!=set(_ALIASES):
        raise _Reject('sources','SOURCE_SET','Expected orders and rates.')
    sources = {k:_limit(k,sources[k],_CSV_LIMIT) for k in _ALIASES}
    hashes = {k:_hash(v) for k,v in sources.items()}
    task = _hash(_canonical(dict(policy=p,sources=hashes)))
    return p,sources,dict(policy_sha=_hash(_canonical(p)),source_sha=hashes,task_sha=task)


def bind_task(policy, sources):
    """Compute a trusted pre-execution task digest. Never authorizes a report."""
    try:
        p,snapshots,meta = _prepare(policy,sources)
        _recompute(p,snapshots)
        return meta['task_sha']
    except (_Reject,ValueError,TypeError,KeyError,RecursionError,OverflowError) as exc:
        raise ValueError(_failure(exc)['code']) from None


def inspect_bytes(policy, sources, files, *, expected_task_sha=None):
    """Verify bytes held by a trusted caller. Source keys are orders and rates."""
    try:
        p,sources,meta = _prepare(policy,sources)
        if expected_task_sha is not None and expected_task_sha!=meta['task_sha']:
            raise _Reject('policy','TASK_CHANGED','Current host inputs differ from pinned task.')
        if type(files) is not dict or set(files)!=set(_FILES):
            raise _Reject('bundle','FILE_SET','Expected only report.json, report.csv and report.md.')
        files = {k:_limit(k,files[k],_REPORT_LIMIT) for k in _FILES}
        outputs = {k:_hash(v) for k,v in files.items()}
        meta.update(files_sha=outputs,bundle_sha=_hash(_canonical(outputs)))
        rows = _recompute(p,sources)
        issues = []
        for name,raw in files.items():
            try:
                if name=='report.json':
                    _check_json(raw,rows,meta['source_sha'])
                else:
                    _check_text(name,raw,rows)
            except _Reject as exc:
                issues.append(exc.issue)
            except (ValueError,RecursionError):
                issues.append(dict(file=name,code='INVALID_CONTENT',reason='Invalid encoding or structure.'))
        return _decision(issues,groups=len(rows),records=sum(len(r['refs']) for r in rows),**meta)
    except (_Reject,ValueError,TypeError,KeyError,RecursionError,OverflowError) as exc:
        return _failure(exc)


def _link(path):
    return path.is_symlink() or bool(getattr(path.lstat(),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _read(path, limit):
    try:
        if _link(path) or not path.is_file() or path.stat().st_size>limit:
            raise _Reject(path.name,'UNSAFE_FILE','Expected a bounded regular file, without links.')
        with path.open('rb') as f:
            return _limit(path.name,f.read(limit+1),limit)
    except OSError:
        raise _Reject(path.name,'FILE_ERROR','Missing or unreadable file.') from None


def _snapshot(path, folder):
    if _link(folder) or not folder.is_dir():
        raise _Reject('bundle','INVALID_FOLDER','Expected a regular directory.')
    with os.scandir(folder) as entries:
        names = {e.name for _,e in zip(range(4),entries)}
    if names!=set(_FILES):
        raise _Reject('bundle','FILE_SET','Expected only report.json, report.csv and report.md.')
    policy = _read(path,_POLICY_LIMIT)
    mapping = _config(policy)['sources']
    sources = {k:_read(path.parent/v,_CSV_LIMIT) for k,v in mapping.items()}
    files = {k:_read(folder/k,_REPORT_LIMIT) for k in _FILES}
    return policy,sources,files


def inspect_delivery(policy_path, bundle_dir, *, expected_task_sha=None):
    """Reopen all files and reject any observed drift during verification."""
    try:
        path,folder = Path(policy_path),Path(bundle_dir)
        snapshot = _snapshot(path,folder)
        result = inspect_bytes(*snapshot,expected_task_sha=expected_task_sha)
        if result['allowed'] and snapshot!=_snapshot(path,folder):
            raise _Reject('bundle','CHANGED_DURING_CHECK','A host input or output changed during verification.')
        return result
    except (_Reject,OSError,ValueError,TypeError,RecursionError) as exc:
        return _failure(exc)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy',required=True)
    parser.add_argument('--bundle',required=True)
    parser.add_argument('--expected-task-sha')
    args = parser.parse_args(argv)
    result = inspect_delivery(args.policy,args.bundle,expected_task_sha=args.expected_task_sha)
    print(json.dumps(result,ensure_ascii=True))
    return 0 if result['allowed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
