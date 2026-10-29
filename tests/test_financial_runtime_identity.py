"""Pipeline bytes may change; financial sources and check definitions may not."""
import json
from pathlib import Path

import pytest

from quant_research.continuity.financial_identity import financial_runtime, check_contract


def fixture_root(tmp_path):
    root = tmp_path/'code'
    (root/'continuity').mkdir(parents=True)
    financial = [f'financial{i}.py' for i in range(38)]
    for name in financial:
        (root/name).write_text('value = 1\n', encoding='utf8')
    (root/'pipeline.py').write_text('workers = 3\n', encoding='utf8')
    (root/'mixed.py').write_text('def verify(v):\n    assert v >= 0\n    return v\n', encoding='utf8')
    scope = dict(schema='native_financial_core_scope_v1', financial38=financial,
                 whole_files=financial, checked_modules={'mixed.py': []},
                 pipeline_modules=['pipeline.py'])
    (root/'continuity/financial_core_scope.json').write_text(json.dumps(scope), encoding='utf8')
    return root


def test_pipeline_and_nonchecking_orchestration_do_not_change_runtime(tmp_path):
    root = fixture_root(tmp_path)
    original = financial_runtime(root)
    (root/'pipeline.py').write_text('workers = 5\n', encoding='utf8')
    (root/'mixed.py').write_text('def verify(v):\n    clock = 123\n    assert v >= 0\n    return v\n', encoding='utf8')
    assert financial_runtime(root) == original


@pytest.mark.parametrize('changed', [
    'def verify(v):\n    assert v >= -1\n    return v\n',
    'def verify(v):\n    return v\n',
    'def verify(v):\n    assert v >= 0\n    require(v != 2, "new financial condition")\n    return v\n',
])
def test_changed_or_removed_checks_change_runtime(tmp_path, changed):
    root = fixture_root(tmp_path)
    original = financial_runtime(root)
    (root/'mixed.py').write_text(changed, encoding='utf8')
    assert financial_runtime(root) != original


def test_financial_file_changes_are_never_hidden(tmp_path):
    root = fixture_root(tmp_path)
    original = financial_runtime(root)
    (root/'financial0.py').write_text('value = 2\n', encoding='utf8')
    assert financial_runtime(root) != original


def test_unknown_module_cannot_silently_become_pipeline(tmp_path):
    root = fixture_root(tmp_path)
    (root/'new.py').write_text('value = 2\n', encoding='utf8')
    with pytest.raises(ValueError, match='unclassified'):
        financial_runtime(root)


def test_selected_financial_functions_preserve_calculations_and_presence():
    old = 'def amount(x):\n    return x * 10\n'
    new = 'def amount(x):\n    return x * 11\n'
    assert check_contract(old, ['amount']) != check_contract(new, ['amount'])
    with pytest.raises(ValueError, match='missing'):
        check_contract('pass', ['amount'])


def test_real_inventory_is_complete_and_financial38_are_byte_hashes():
    import hashlib
    root = Path(__file__).resolve().parents[1]/'src/quant_research'
    scope = json.loads((root/'continuity/financial_core_scope.json').read_bytes())
    runtime = financial_runtime(root)
    for name in scope['financial38']:
        assert runtime[name] == hashlib.sha256((root/name).read_bytes()).hexdigest()
