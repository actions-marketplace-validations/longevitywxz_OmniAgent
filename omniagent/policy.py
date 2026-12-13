"""Frozen, explicit multi-file evidence policies and declarative local CI."""
import argparse
import copy
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import shlex
import sys

from .bridge import read_tables
from .tables import Table, MAX_BYTES, MAX_ROWS, _missing


def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


def digest(value):return sha256(canonical(value).encode('utf-8')).hexdigest()


def parse(text,kind='json',scalars=False):
    def unique(pairs):
        out={}
        for key,value in pairs:
            if key in out:raise ValueError('重复字段：'+str(key)[:80])
            out[key]=value
        return out
    try:
        if kind=='json':
            return json.loads(text,object_pairs_hook=unique,
                parse_int=str if scalars else int,parse_float=str if scalars else float,
                parse_constant=lambda x:(_ for _ in ()).throw(ValueError('禁止非有限JSON字面值。')))
        try:import yaml
        except ImportError as exc:raise ValueError('读取YAML需可选依赖PyYAML；也可使用JSON策略。') from exc
        class StrictLoader(yaml.BaseLoader if scalars else yaml.SafeLoader):pass
        def mapping(loader,node):
            pairs=[]
            for key,value in node.value:
                k=loader.construct_object(key,deep=True)
                if type(k) is not str or k=='<<':raise ValueError('YAML键须为字符串且不能合并映射。')
                pairs.append((k,loader.construct_object(value,deep=True)))
            return unique(pairs)
        StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,mapping)
        try:
            for event in yaml.parse(text):
                if isinstance(event,yaml.AliasEvent) or getattr(event,'anchor',None):
                    raise ValueError('策略/证据YAML不接受锚点或别名。')
            return yaml.load(text,Loader=StrictLoader)
        except yaml.YAMLError as exc:raise ValueError('无效YAML语法或标签。') from exc
    except (TypeError,UnicodeError,RecursionError) as exc:raise ValueError('无效或过深的配置/证据文本。') from exc


def fields(obj,required,optional=()):
    if (type(obj) is not dict or any(type(k) is not str for k in obj)
            or set(obj)-set(required)-set(optional) or set(required)-set(obj)):
        raise ValueError('字段须包含'+','.join(required)+'，可选'+','.join(optional)+'。')


def render(value):
    if value is None:return 'N/A'
    if type(value) is bool:return 'true' if value else 'false'
    if type(value) is not str:raise ValueError('证据格须为标量；嵌套对象请通过fields显式选取。')
    return value


def _pointer(row,path):
    current=row
    for key in path.split('.'):
        if type(current) is not dict or key not in current:raise ValueError('证据缺少映射字段：'+path[:80])
        current=current[key]
    return render(current)


def read_source(raw,name,kind=None,mapping=None,table_index=0):
    if len(raw)>MAX_BYTES or not raw:raise ValueError('每个证据/报告文件须为非空且最多1MiB。')
    suffix=Path(name).suffix.lower()
    kind=kind or ({'.json':'json','.yaml':'yaml','.yml':'yaml','.jsonl':'jsonl','.log':'jsonl'}.get(suffix,'table'))
    if mapping is not None:
        if (type(mapping) is not dict or not mapping or len(mapping)>32
                or any(type(k) is not str or type(v) is not str or not k or not v for k,v in mapping.items())):
            raise ValueError('fields须为最多32项的新列名到原字段/嵌套路径的映射。')
    if kind=='table':
        parsed=read_tables(raw,name)
        if type(table_index) is not int or not 0<=table_index<len(parsed):raise ValueError('table须为有效0基索引。')
        item=parsed[table_index];info=item['table'].info();columns=info['columns'];rows=info['rows'];lines=item['lines']
        if mapping:
            positions=[columns.index(v) for v in mapping.values()]
            columns=list(mapping);rows=[[row[i] for i in positions] for row in rows]
        return dict(columns=columns,rows=rows,lines=lines,pointers=[None]*len(rows))
    text=raw.decode('utf-8-sig');lines=[];pointers=[]
    if kind in ('jsonl','kvlog'):
        objects=[]
        for index,line in enumerate(text.splitlines()):
            if not line.strip():continue
            if kind=='jsonl':record=parse(line,scalars=True)
            else:
                record={}
                for token in shlex.split(line):
                    key,sep,value=token.partition('=')
                    if not sep or not key or key in record:raise ValueError('kvlog每个词须为唯一key=value，可用引号。')
                    record[key]=value
            objects.append(record);lines.append(index+1);pointers.append(None)
    elif kind in ('json','yaml'):
        data=parse(text,kind,scalars=True)
        objects=data if type(data) is list else [data]
        pointers=['/'+str(i) if type(data) is list else '' for i in range(len(objects))]
        lines=[None]*len(objects)
    else:raise ValueError('format只允许table/json/yaml/jsonl/kvlog。CSV/TSV/Markdown使用table。')
    if not objects or len(objects)>MAX_ROWS or any(type(r) is not dict for r in objects):
        raise ValueError('证据须包含1至2000条对象记录，不做单例广播。')
    columns=list(mapping) if mapping else list(objects[0])
    if not mapping and any(set(row)!=set(columns) for row in objects):raise ValueError('各记录字段集合不一致。')
    rows=[[_pointer(row,path) for path in mapping.values()] if mapping else [render(row[c]) for c in columns] for row in objects]
    # Reuse Table's strict header, width, NUL and normalized-byte limits.
    checked=Table(csv_bytes(columns,rows),'normalized.csv').info()
    return dict(columns=checked['columns'],rows=checked['rows'],lines=lines,pointers=pointers)


def csv_bytes(columns,rows):
    out=StringIO(newline='');writer=csv.writer(out);writer.writerow(columns);writer.writerows(rows)
    return out.getvalue().encode('utf-8')


class Policy:
    @classmethod
    def from_file(cls,path):
        path=Path(path).resolve();raw=path.read_bytes()
        if len(raw)>MAX_BYTES:raise ValueError('策略最多1MiB。')
        config=parse(raw.decode('utf-8-sig'),'yaml' if path.suffix.lower() in ('.yaml','.yml') else 'json')
        return cls.from_dict(config,base_dir=path.parent)

    @classmethod
    def from_dict(cls,config,*,base_dir='.'):
        config=copy.deepcopy(config)
        fields(config,('schema','sources','identity','metrics','expected'),('name','join','citation','claims','rules','on_failure'))
        if type(config['schema']) is not int or config['schema']!=1:raise ValueError('仅支持schema: 1。')
        if 'rules' in config:
            fields(config['rules'],(),('require_citation','require_complete_coverage','reject_conflicting_evidence'))
            if any(v is not True for v in config['rules'].values()):raise ValueError('严格默认规则不可关闭。')
        if 'on_failure' in config and config['on_failure']!={'action':'block'}:raise ValueError('on_failure仅支持action: block。')
        identity=config['identity'];metrics=config['metrics'];citation=config.get('citation','ref')
        if (type(identity) is not list or not identity or len(identity)>30
                or any(type(k) is not str or not k.strip() for k in identity) or len(set(identity))!=len(identity)):
            raise ValueError('identity须为唯一非空字段列表。')
        if type(metrics) is not list or not 1<=len(metrics)<=8:raise ValueError('metrics须为1至8项列表。')
        names=[];values=[];units=[]
        for metric in metrics:
            fields(metric,('name','value'),('unit',))
            if any(type(metric[k]) is not str or not metric[k].strip() for k in ('name','value')):raise ValueError('指标name/value须非空字符串。')
            if len(metric['name'])>128:raise ValueError('指标名称最多128字符。')
            if metric.get('unit') is not None and (type(metric['unit']) is not str or not metric['unit'].strip()):raise ValueError('指标unit须字段名或null。')
            names.append(metric['name']);values.append(metric['value'])
            if metric.get('unit') is not None:units.append(metric['unit'])
        if len(set(names))!=len(names) or len(set(values))!=len(values):raise ValueError('指标名称及值列须唯一。')
        if set(identity)&(set(values)|set(units)) or set(values)&set(units):raise ValueError('身份、指标值和单位列不能混用。')
        columns=list(identity)+values+list(dict.fromkeys(units))
        if (type(citation) is not str or not citation.strip() or '\x00' in citation or citation in columns
                or len(columns)+1>32 or len({s.strip().casefold() for s in columns+[citation]})!=len(columns)+1):
            raise ValueError('引用及所选字段须互不歧义，报告总计最多32列。')
        if type(config['sources']) is not dict or not 1<=len(config['sources'])<=8:raise ValueError('sources须为1至8个命名证据源。')
        sources={};base_dir=Path(base_dir).resolve()
        for source_id,spec in config['sources'].items():
            if type(source_id) is not str or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}',source_id):raise ValueError('源ID须为最多64位ASCII标识。')
            fields(spec,(),('path','text','name','format','fields','table'))
            if ('path' in spec)==('text' in spec):raise ValueError('证据源须且只能选择path或text。')
            if 'path' in spec:
                if type(spec['path']) is not str:raise ValueError('path须字符串。')
                path=(base_dir/spec['path']).resolve();raw=path.read_bytes();name=spec['path']
            else:
                if type(spec['text']) is not str or type(spec.get('name')) is not str:raise ValueError('内联证据须含字符串text与name。')
                raw=spec['text'].encode('utf-8');name=spec['name']
            item=read_source(raw,name,spec.get('format'),spec.get('fields'),spec.get('table',0))
            item.update(id=source_id,path=name,sha=sha256(raw).hexdigest(),
                        field_map=copy.deepcopy(spec.get('fields') or {c:c for c in item['columns']}));sources[source_id]=item
        join=config.get('join')
        if join is None:
            if len(sources)!=1:raise ValueError('多文件必须显式声明join.base及join.keys，禁止按位置拼接。')
            base=next(iter(sources));join_keys=[]
        else:
            fields(join,('base','keys'))
            base=join['base'];join_keys=join['keys']
            if (type(base) is not str or base not in sources or type(join_keys) is not list or not join_keys
                    or any(type(k) is not str for k in join_keys) or len(set(join_keys))!=len(join_keys)):
                raise ValueError('join须指定有效base及唯一非空联合键。')
        issues=[];indexes={}
        def issue(code,reason,source,row):
            issues.append(dict(code=code,reason=reason,source=source,row=row,
                locator=dict(file=sources[source]['path'],sha=sources[source]['sha'],row=row,
                             line=sources[source]['lines'][row],pointer=sources[source]['pointers'][row])))
        if join_keys:
            for sid,item in sources.items():
                if any(k not in item['columns'] for k in join_keys):raise ValueError('源'+sid+'缺少显式联合键。')
                idx={};positions=[item['columns'].index(k) for k in join_keys]
                for row_index,row in enumerate(item['rows']):
                    key=tuple(row[p] for p in positions)
                    if any(_missing(v) for v in key):issue('JOIN_KEY_MISSING','证据联合键缺失，不能拼接。',sid,row_index);continue
                    if key in idx:issue('JOIN_AMBIGUOUS','联合键不唯一，即使同值也不能选择性拼接。',sid,row_index)
                    else:idx[key]=row_index
                indexes[sid]=idx
        joined=[];provenance=[]
        base_source=sources[base]
        for base_index,row in enumerate(base_source['rows']):
            merged=dict(zip(base_source['columns'],row));refs={base:base_index};valid=True
            if join_keys:
                key=tuple(merged[k] for k in join_keys)
                if any(_missing(v) for v in key):continue
                for sid,item in sources.items():
                    if sid==base:continue
                    other_index=indexes[sid].get(key)
                    if other_index is None:
                        issue('JOIN_NOT_FOUND','另一证据源'+sid+'没有同一完整联合键。',base,base_index);valid=False;continue
                    refs[sid]=other_index
                    for field,value in zip(item['columns'],item['rows'][other_index]):
                        if field in merged and merged[field]!=value:
                            issue('JOIN_FIELD_CONFLICT','同一联合键的重叠字段'+repr(field[:80])+'不一致。',sid,other_index);valid=False
                        else:merged[field]=value
            if any(k not in merged for k in columns):
                if not valid:continue
                raise ValueError('关联证据缺少identity/metric/unit所选字段。')
            if valid:joined.append([merged[k] for k in columns]);provenance.append(refs)
        instance=cls();instance._config=config;instance._base_dir=str(base_dir)
        instance._sources=sources;instance._provenance=provenance;instance._issues=issues
        instance._identity=tuple(identity);instance._metrics=copy.deepcopy(metrics);instance._citation=citation
        instance._columns=columns;instance._expected=copy.deepcopy(config['expected']);instance._claims=config.get('claims')
        # A placeholder only validates the host schema when a failed join has no
        # rows. Gate always rejects _issues before consulting this placeholder.
        instance._table=Table(csv_bytes(columns,joined if joined else [['N/A']*len(columns)]),'joined.csv')
        from .report import EvidenceVerifier
        for metric in metrics:
            EvidenceVerifier(instance._table,keys=identity,value=metric['value'],unit=metric.get('unit'),
                             expected=instance._expected,citation=citation)
        instance._source_sha=digest({sid:item['sha'] for sid,item in sources.items()})
        instance._digest=digest({'config':config,'source_sha':instance._source_sha})
        return instance

    @property
    def digest(self):return self._digest
    @property
    def source_sha(self):return self._source_sha
    @property
    def spec(self):return copy.deepcopy(self._config)

    def read_claims(self,path=None):
        path=path or self._claims
        if type(path) is not str:raise ValueError('须配置claims路径或显式提供报告。')
        raw=(Path(self._base_dir)/path).read_bytes()
        if not raw or len(raw)>MAX_BYTES:raise ValueError('报告文件须非空且最多1MiB。')
        suffix=Path(path).suffix.lower()
        if suffix in ('.json','.yaml','.yml'):
            records=parse(raw.decode('utf-8-sig'),'json' if suffix=='.json' else 'yaml')
            locators=[dict(file=path,sha=sha256(raw).hexdigest(),line=None,pointer='/'+str(i))
                      for i in range(len(records))] if type(records) is list else []
        else:
            item=read_source(raw,path)
            records=[dict(zip(item['columns'],row)) for row in item['rows']]
            locators=[dict(file=path,sha=sha256(raw).hexdigest(),line=item['lines'][i],pointer=item['pointers'][i])
                      for i in range(len(records))]
        return dict(records=records,locators=locators,file=path,sha=sha256(raw).hexdigest())

    def load_claims(self,path=None):return self.read_claims(path)['records']

    def evidence(self,joined_rows=None,all_original=False):
        indices=range(len(self._provenance)) if joined_rows is None else joined_rows
        selected=set()
        if all_original:
            selected.update((sid,i) for sid,item in self._sources.items() for i in range(len(item['rows'])))
        for index in indices:
            if 0<=index<len(self._provenance):selected.update(self._provenance[index].items())
        return copy.deepcopy(dict(sources=[{k:item[k] for k in ('id','path','sha','columns','field_map')} for item in self._sources.values()],
                    rows=[dict(source=sid,row=row,line=self._sources[sid]['lines'][row],
                               pointer=self._sources[sid]['pointers'][row],values=list(self._sources[sid]['rows'][row]))
                          for sid,row in sorted(selected)]))


def main(argv=None):
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest='command',required=True)
    check=sub.add_parser('check');check.add_argument('policy');check.add_argument('--records')
    args=parser.parse_args(argv)
    try:
        # Under -m this file also exists as __main__. Import the canonical class
        # so Gate's identity check never sees a duplicate Policy definition.
        from .policy import Policy as RuntimePolicy
        policy=RuntimePolicy.from_file(args.policy)
        from .gate import Gate
        decision=Gate(policy).check_file(str(Path(args.records).resolve()) if args.records else None)
        print(canonical(decision.to_dict()))
        return 0 if decision.allowed else 1
    except (ValueError,OSError,UnicodeError,KeyError,RecursionError) as exc:
        print(canonical(dict(allowed=False,code='POLICY_ERROR',reason=str(exc)[:300])));return 2


if __name__=='__main__':raise SystemExit(main())
