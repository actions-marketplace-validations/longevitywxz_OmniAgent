"""Additional host restrictions. No extension grants permission on a core rejection."""
from datetime import date
from fractions import Fraction
import re
from .gate_validators import BaseValidator, ValidationResult, PatternValidator
from .tables import _value


class _FieldRule(BaseValidator):
    def __init__(self, field):
        if not isinstance(field,str) or not field.strip():
            raise ValueError('Set a nonempty field name')
        self.field=field

    def validate(self,records,evidence):
        issues=[]
        for i,row in enumerate(records):
            if self.field not in row or not self.accept(row[self.field]):
                issues.append(dict(index=i,field=self.field,code=self.code,reason='Host rule rejected '+self.field))
        return ValidationResult(not issues,self.code if issues else 'MATCH',issues=issues)


class UnitValidator(_FieldRule):
    code='UNIT_NOT_ALLOWED'
    def __init__(self,field,units):
        super().__init__(field)
        if not isinstance(units,(tuple,list)) or not units or not all(type(u) is str and u.strip() for u in units):
            raise ValueError('Specify allowed unit strings')
        self.units=sorted(set(units))
    def accept(self,value):
        return value in self.units


class DateValidator(_FieldRule):
    code='DATE_OUT_OF_RANGE'
    def __init__(self,field,minimum='0001-01-01',maximum='9999-12-31'):
        super().__init__(field)
        self.minimum=date.fromisoformat(minimum).isoformat()
        self.maximum=date.fromisoformat(maximum).isoformat()
        if self.minimum>self.maximum:
            raise ValueError('Inverted date interval')
    def accept(self,value):
        try:
            return date.fromisoformat(value).isoformat()==value and self.minimum<=value<=self.maximum
        except (TypeError,ValueError):
            return False


class ToleranceValidator(_FieldRule):
    """Absolute tolerance around a separate business target, after exact evidence."""
    code='TARGET_TOLERANCE'
    def __init__(self,field,target,tolerance):
        super().__init__(field)
        for v in (target,tolerance):
            if type(v) is not str or not (_value(v) or [None])[0]=='number':
                raise ValueError('Use exact decimal strings')
        if Fraction(tolerance)<0:
            raise ValueError('Negative tolerance')
        self.target=target
        self.tolerance=tolerance
    def accept(self,value):
        v=_value(value)
        return bool(v and v[0]=='number' and abs(v[1]-Fraction(self.target))<=Fraction(self.tolerance))


class VersionValidator(PatternValidator):
    def __init__(self,field='version',pattern=r'v[0-9]+(?:\.[0-9]+){0,2}'):
        super().__init__(field,pattern)


class CitationValidator(PatternValidator):
    def __init__(self,field='ref'):
        super().__init__(field,r'R[1-9][0-9]*')


class CoverageValidator(BaseValidator):
    def __init__(self,minimum):
        if type(minimum) is not int or minimum<1:
            raise ValueError('Set minimum coverage')
        self.minimum=minimum
    def validate(self,records,evidence):
        if len(records)<self.minimum:
            return ValidationResult(False,'MINIMUM_COVERAGE','Fewer rows than the host minimum')
        return ValidationResult(True)
