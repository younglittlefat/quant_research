"""Financial runtime identity, independent of qualified pipeline byte changes.

Whole financial/reference modules retain byte identities. Mixed orchestration
modules retain their explicit checking expressions and designated financial
functions. Pipeline implementations still have ordinary pinned input and owner
attestations; excluding them here does not grant adoption or financial authority.
"""
import ast
import hashlib
import json
from pathlib import Path


_CHECK_CALLS = frozenset({
    'require', '_require', 'need', 'assert_frame_equal', 'assert_series_equal',
    'assert_index_equal', 'assert_array_equal', 'assert_allclose', 'assert_equal',
    'budget_require', '_fail', 'verify_ref', 'pinned', 'verify_provider',
})


def check_contract(source, full_functions=()):
    """Line/format independent; preserve duplicate checks and full arguments.

This is a change detector, not a proof of semantic equivalence. Golden-batch
regression and review of what each check guarantees are still adoption gates.
"""
    tree = ast.parse(source)
    checks = []
    selected = set(full_functions)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in selected:
            found.add(node.name)
            checks.append(('function', ast.dump(node, include_attributes=False)))
        elif isinstance(node, (ast.Assert, ast.Raise)):
            checks.append(('check', ast.dump(node, include_attributes=False)))
        elif isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else (
                node.func.attr if isinstance(node.func, ast.Attribute) else '')
            if name in _CHECK_CALLS:
                checks.append(('call', ast.dump(node, include_attributes=False)))
    if selected != found:
        raise ValueError('financial check definition missing: ' + str(sorted(selected - found)))
    payload = json.dumps(sorted(checks), ensure_ascii=False, separators=(',', ':')).encode('utf8')
    return hashlib.sha256(payload).hexdigest()


_CHECKS = {}


def _checks(source, functions):
    """check_contract is a pure function of the source bytes; recompute only for new bytes (EP-2)."""
    key = hashlib.sha256(source).hexdigest(), tuple(functions)
    if key not in _CHECKS:
        _CHECKS[key] = check_contract(source, functions)
    return _CHECKS[key]


def financial_runtime(root=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    inventory = json.loads((root/'continuity/financial_core_scope.json').read_bytes())
    if inventory['schema'] != 'native_financial_core_scope_v1':
        raise ValueError('unknown financial runtime inventory')
    whole = set(inventory['whole_files'])
    mixed = inventory['checked_modules']
    pipeline = set(inventory['pipeline_modules'])
    if whole & set(mixed) or whole & pipeline or set(mixed) & pipeline:
        raise ValueError('ambiguous financial runtime classification')
    current = {p.relative_to(root).as_posix() for p in root.rglob('*.py')}
    live = root.parent / 'quant_research_signals' / 'live'
    current.update('../quant_research_signals/live/' + p.relative_to(live).as_posix()
                   for p in live.rglob('*.py'))
    listed = {p for p in whole if p.endswith('.py')} | set(mixed) | pipeline
    if current != listed:
        raise ValueError('unclassified or missing runtime modules: ' + str(sorted(current ^ listed)))
    if len(inventory['financial38']) != 38 or not set(inventory['financial38']) <= whole:
        raise ValueError('financial38 must remain whole-file identities')
    result = {name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in sorted(whole)}
    for name, functions in sorted(mixed.items()):
        result['checks:' + name] = _checks((root/name).read_bytes(), functions)
    return result
