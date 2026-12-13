"""Additive, trusted validators. These never disable the strict evidence core."""
from abc import ABC,abstractmethod
from dataclasses import dataclass,field
from fractions import Fraction
import re


@dataclass(frozen=True)
class ValidationResult:
    allowed:bool
    code:str='MATCH'
    reason:str='自定义规则通过。'
    issues:list=field(default_factory=list)


class BaseValidator(ABC):
    version='1'
    def spec(self):
        """All immutable rule parameters must be represented for policy IDs."""
        return {'type':type(self).__module__+'.'+type(self).__qualname__,'version':self.version,
                'config':vars(self).copy()}
    @abstractmethod
    def validate(self,records,evidence)->ValidationResult:pass


class PatternValidator(BaseValidator):
    def __init__(self,field,pattern):
        if type(field) is not str or type(pattern) is not str:raise ValueError('字段及正则须字符串。')
        re.compile(pattern);self.field=field;self.pattern=pattern
    def validate(self,records,evidence):
        issues=[dict(index=i,field=self.field,code='PATTERN_MISMATCH',reason='字段格式不符合宿主规则。')
                for i,row in enumerate(records) if self.field not in row or not re.fullmatch(self.pattern,row[self.field])]
        return ValidationResult(not issues,'PATTERN_MISMATCH' if issues else 'MATCH',issues=issues)


class MetricRangeValidator(BaseValidator):
    def __init__(self,field,minimum,maximum):
        self.field=field;self.minimum=str(minimum);self.maximum=str(maximum)
        if Fraction(self.minimum)>Fraction(self.maximum):raise ValueError('最小值不能大于最大值。')
    def validate(self,records,evidence):
        from .tables import _value
        issues=[]
        for i,row in enumerate(records):
            parsed=_value(row.get(self.field,''))
            if (parsed is None or parsed[0]!='number' or not Fraction(self.minimum)<=parsed[1]<=Fraction(self.maximum)):
                issues.append(dict(index=i,field=self.field,code='METRIC_OUT_OF_RANGE',reason='原值虽有据，但超出宿主允许范围。'))
        return ValidationResult(not issues,'METRIC_OUT_OF_RANGE' if issues else 'MATCH',issues=issues)
