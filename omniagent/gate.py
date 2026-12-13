"""Unified immutable decisions over host-frozen multi-file policies."""
import copy
import time
import os

from .policy import Policy,canonical,digest,parse
from .report import EvidenceVerifier
from .gate_validators import BaseValidator,ValidationResult


class Decision:
    __slots__=('_json',)
    def __init__(self,data):self._json=canonical(data)
    def to_dict(self):return parse(self._json)
    def __getattr__(self,name):
        data=self.to_dict()
        if name not in data:raise AttributeError(name)
        return data[name]


class Gate:
    def __init__(self,policy,*,validators=None):
        if isinstance(policy,(str,os.PathLike)):
            policy=Policy.from_file(policy)
        if not isinstance(policy,Policy):raise ValueError('Gate需要Policy或策略文件路径。')
        self._policy=copy.deepcopy(policy)
        if validators is not None and (type(validators) is not list or any(not isinstance(v,BaseValidator) for v in validators)):
            raise ValueError('validators须为BaseValidator实例列表。')
        self._validators=copy.deepcopy(validators or [])
        self.policy_sha=digest({'policy':policy.digest,'validators':[v.spec() for v in self._validators]})
        self.source_sha=policy.source_sha
        self._verifiers=[(m,EvidenceVerifier(self._policy._table,keys=list(self._policy._identity),
            value=m['value'],unit=m.get('unit'),expected=self._policy._expected,citation=self._policy._citation))
            for m in self._policy._metrics]

    def evidence(self):return copy.deepcopy(self._policy.evidence(all_original=bool(self._policy._issues)))

    def check_file(self,path=None):
        claims=self._policy.read_claims(path)
        data=self.check(claims['records']).to_dict()
        data['claims']={k:claims[k] for k in ('file','sha')}
        for issue in data['issues']:
            index=issue.get('index')
            if type(index) is int and 0<=index<len(claims['locators']):issue['claim_locator']=claims['locators'][index].copy()
        return Decision(data)

    def check(self,records):
        started=time.monotonic();policy=self._policy;issues=[];checks=[];cited=set()
        def finish(code,output=None,evidence=None):
            allowed=code=='MATCH'
            return Decision(dict(allowed=allowed,status='ALLOW' if allowed else 'REVIEW',code=code,
                reason='全部宿主规则及证据核验通过。' if allowed else issues[0]['reason'] if issues else '报告需复核。',
                output=copy.deepcopy(output) if allowed else None,issues=issues,checks=checks,
                report_sha=digest(output) if allowed else None,policy_sha=self.policy_sha,source_sha=self.source_sha,
                evidence=evidence if evidence is not None else policy.evidence(cited),elapsed_ms=round((time.monotonic()-started)*1000,3)))
        if policy._issues:
            issues.extend(copy.deepcopy(policy._issues));return finish(issues[0]['code'],evidence=policy.evidence(all_original=True))
        if type(records) is str:
            try:records=parse(records)
            except (ValueError,TypeError):
                issues.append(dict(code='INVALID_RECORDS',reason='报告不是无歧义JSON列表。'));return finish('INVALID_RECORDS')
        if type(records) is not list or len(records)>2000:
            issues.append(dict(code='INVALID_RECORDS',reason='报告须为最多2000项的列表。'));return finish('INVALID_RECORDS')
        fields=set(policy._columns+[policy._citation]);snapshot=[]
        for index,row in enumerate(records):
            if type(row) is not dict or any(type(k) is not str for k in row):code='INVALID_RECORD'
            elif set(row)-fields:code='UNKNOWN_FIELD'
            elif fields-set(row):code='MISSING_FIELD'
            elif any(type(v) is not str for v in row.values()):code='INVALID_VALUE_TYPE'
            else:code=None
            if code:
                issues.append(dict(index=index,code=code,reason='报告项字段必须精确包含宿主身份、全部指标/单位及显式引用，且值均为字符串。'))
                return finish(code)
            snapshot.append(row.copy())
        try:
            if len(canonical(snapshot).encode('utf-8'))>8*1024*1024:raise ValueError('too large')
        except (ValueError,UnicodeError):
            issues.append(dict(code='INVALID_RECORDS',reason='报告编码无效或超出8MiB。'));return finish('INVALID_RECORDS')
        for metric,verifier in self._verifiers:
            selected=list(policy._identity)+[metric['value']]+([metric['unit']] if metric.get('unit') else [])+[policy._citation]
            result=verifier.verify([{k:row[k] for k in selected} for row in snapshot])
            checks.append(dict(metric=metric['name'],allowed=result['allowed'],code=result['code']))
            checked=result.get('audit')
            if checked is None:
                if not result['allowed']:issues.append(dict(metric=metric['name'],code=result['code'],index=result.get('index'),reason=result['reason']))
            else:
                for row in checked['rows']:
                    cited.update(row['evidence_rows'])
                    if row['status']!='COMPLETE':
                        locators=[]
                        for source_row in row['evidence_rows']:
                            if source_row<len(policy._provenance):
                                for sid,original_row in policy._provenance[source_row].items():
                                    item=policy._sources[sid]
                                    locators.append(dict(source=sid,file=item['path'],sha=item['sha'],row=original_row,
                                                         line=item['lines'][original_row],pointer=item['pointers'][original_row]))
                        issues.append(dict(metric=metric['name'],index=row['index'],code=row['code'],reason=row['reason'],
                                           source=row['source'],suggestion=row['suggestion'],locators=locators))
        if issues:return finish(issues[0]['code'])
        context={'evidence':policy.evidence(cited),'checks':copy.deepcopy(checks),'policy_sha':self.policy_sha}
        for validator in self._validators:
            try:
                result=validator.validate(copy.deepcopy(snapshot),copy.deepcopy(context))
                if (not isinstance(result,ValidationResult) or type(result.allowed) is not bool
                        or type(result.code) is not str or not result.code or type(result.reason) is not str
                        or (result.allowed and (result.code!='MATCH' or result.issues))):
                    raise ValueError('校验器返回类型错误。')
                if not result.allowed:
                    failure_code=result.code if result.code!='MATCH' else 'VALIDATOR_REJECTED'
                    extra=result.issues or [dict(code=failure_code,reason=result.reason)]
                    if type(extra) is not list or any(type(item) is not dict for item in extra):raise ValueError('校验器issues无效。')
                    canonical(extra);issues.extend(copy.deepcopy(extra))
                    for item in issues:
                        item.setdefault('code',failure_code);item.setdefault('reason',result.reason)
                        if type(item['code']) is not str or type(item['reason']) is not str:raise ValueError('issues类型无效。')
                    return finish(failure_code)
            except Exception:
                issues.append(dict(code='VALIDATOR_ERROR',reason='宿主自定义校验器异常或返回无效结果，保守阻断。'))
                return finish('VALIDATOR_ERROR')
        return finish('MATCH',snapshot)
