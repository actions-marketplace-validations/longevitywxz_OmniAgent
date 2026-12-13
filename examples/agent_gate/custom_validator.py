"""Host extension example: add a latency budget; never relax evidence matching."""
from fractions import Fraction
import json
from omniagent.gate import Gate
from omniagent.gate_validators import BaseValidator,ValidationResult
from .common import policy,records


class LatencyBudget(BaseValidator):
    version='1'
    def __init__(self,maximum_ms):self.maximum_ms=str(maximum_ms)
    def validate(self,records,evidence):
        issues=[dict(index=i,code='LATENCY_BUDGET',reason='有据的延迟仍超出宿主业务上限。')
                for i,row in enumerate(records) if Fraction(row['latency'])>Fraction(self.maximum_ms)]
        return ValidationResult(not issues,'LATENCY_BUDGET' if issues else 'MATCH',issues=issues)


if __name__=='__main__':
    checker=Gate(policy(),validators=[LatencyBudget('70')])
    decision=checker.check(records())
    assert not decision.allowed and decision.code=='LATENCY_BUDGET'
    print(json.dumps({'allowed':decision.allowed,'code':decision.code}))
