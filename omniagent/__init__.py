"""Local, standard-library table and whole-report evidence verification."""
from .tables import Table
from .batch import audit
from .report import EvidenceVerifier

__version__ = '0.11.0'
__all__ = ['Table', 'audit', 'EvidenceVerifier', '__version__']

# Lazy exports keep the original SDK lightweight and support python -m omniagent.policy.
_PUBLIC = {
    'EvidenceGuard':'guard', 'calculate':'calculations',
    **{key:'rules' for key in ('UnitValidator','DateValidator','ToleranceValidator','CoverageValidator','CitationValidator','VersionValidator')},
    'Policy':'policy','Decision':'gate','Gate':'gate',
    'BaseValidator':'gate_validators','ValidationResult':'gate_validators',
    'PatternValidator':'gate_validators','MetricRangeValidator':'gate_validators',
    'EvidenceGate':'frameworks','output_guardrail':'frameworks',
    'Limits':'flow','Step':'flow','Store':'flow','run':'flow',
}
__all__ += list(_PUBLIC)


def __getattr__(name):
    from importlib import import_module
    if name not in _PUBLIC:
        raise AttributeError(name)
    return getattr(import_module('.'+_PUBLIC[name],__name__),name)
