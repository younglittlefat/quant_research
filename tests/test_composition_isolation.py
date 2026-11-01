from tests.engineering.composition_isolated import source_violation


def test_actual_dataclass_factory_is_allowed_but_arbitrary_exec_is_refused():
    from dataclasses import make_dataclass
    from pathlib import Path
    import sys
    import pytest
    from quant_research_signals import model
    from tests.engineering.composition_isolated import SourceGuard
    guard = SourceGuard(Path(model.__file__).parents[2])
    sys.setprofile(guard)
    try:
        probe = make_dataclass('Probe', [('x', int)], frozen=True, namespace={'__module__': model.__name__})
        assert probe(2).x == 2 and probe(2) == probe(2)
        with pytest.raises(AssertionError, match='undeclared generated'):
            exec('value = 1', {'__name__': model.__name__})
    finally:
        sys.setprofile(None)
    assert guard.generated


def test_guard_distinguishes_project_legacy_from_dependency_tools_and_nas_root():
    root = r'\\FNOS\backtesting_archive\quant_research\tests\release'
    assert source_violation(root+r'\composition_isolated.py', '__main__', root) is None
    assert source_violation(r'D:\python\lib\site-packages\pandas\core\tools\__init__.py', 'pandas.core.tools', root) is None
    assert source_violation(root+r'\src\quant_research\core\audit.py', 'quant_research.core.audit', root) is None
    assert source_violation(r'D:\git\quant-research\tools\provider.py', '_provider', root) == 'legacy source execution forbidden'
    assert source_violation(r'\\FNOS\backtesting_archive\quant_research\objects\sha256\ab\cd\hash', '_provider', root) == 'legacy source execution forbidden'
    assert source_violation(r'D:\git\quant-research\src\quant_research\core\audit.py', 'quant_research.core.audit', root) == 'import escaped frozen source'
