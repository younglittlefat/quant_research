"""New signal execution must stand alone from tools and old provider loaders."""
import ast
import builtins
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path

from quant_research.continuity import execution
from quant_research_signal_runtime import adapter
from quant_research_signals import native
from tests.test_signal_contracts import admitted


def test_signal_package_has_no_script_execution_bridge():
    forbidden = {'exec', 'eval', '__import__', 'import_module', 'spec_from_file_location',
                 'SourceFileLoader', 'exec_module', 'run_path', 'run_module',
                 'provider_call', 'provider_dependencies', 'open', 'read_parquet', 'read_csv',
                 'read_json', 'read_bytes', 'read_text', 'write_text', 'write_bytes', 'to_parquet'}
    for path in Path(native.__file__).parent.glob('*.py'):
        for node in ast.walk(ast.parse(path.read_text('utf-8'))):
            names = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                     else [node.module or ''] if isinstance(node, ast.ImportFrom) else [])
            assert not any(name == 'tools' or name.startswith('tools.') for name in names), path
            assert not any(name.startswith(('quant_research.', 'quant_research_signal_runtime',
                                            'pathlib', 'subprocess', 'importlib', 'os', 'socket',
                                            'sqlite3', 'pymysql', 'requests')) for name in names), path
            if isinstance(node, ast.Call):
                name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ''
                assert name not in forbidden, (path, node.lineno, name)


def test_public_signal_works_with_tools_and_old_provider_execution_disabled(tmp_path, monkeypatch):
    spec, view = admitted(tmp_path)
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name != 'tools' and not name.startswith('tools.'), 'new strategy imported tools'
        return original_import(name, *args, **kwargs)

    def forbidden(*args, **kwargs):
        raise AssertionError('new strategy attempted old provider execution')

    monkeypatch.setattr(builtins, '__import__', guarded_import)
    monkeypatch.setattr(execution, 'provider_call', forbidden)
    monkeypatch.setattr(execution, 'provider_dependencies', forbidden)
    bundles = adapter.build_signals((spec, replace(spec, mechanism=native.etf_rotation)), view)
    assert len(bundles) == 2
    for bundle in bundles:
        assert len(bundle.decisions) > 0 and set(bundle.targets) == set(spec.roles)
        assert bundle.identity['executed_mechanism'].startswith('quant_research_signals.')


def _selector_names(test):
    """A local index over fixed column names cannot select a configured mechanism."""
    names = {n: n.id for n in ast.walk(test) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    for gen in (n for n in ast.walk(test) if isinstance(n, ast.GeneratorExp) and len(n.generators) == 1):
        clause = gen.generators[0]
        if (isinstance(clause.target, ast.Name) and isinstance(clause.iter, ast.Tuple)
                and all(isinstance(c, ast.Constant) and isinstance(c.value, str) for c in clause.iter.elts)):
            for sub in ast.walk(gen.elt):
                if isinstance(sub, ast.Subscript) and isinstance(sub.slice, ast.Name) and sub.slice.id == clause.target.id:
                    names.pop(sub.slice, None)
    return set(names.values())


def test_fixed_column_scan_preserves_real_selectors():
    def names(expr):
        return _selector_names(ast.parse(expr, mode='eval').body)
    assert 'name' not in names("all(valid(row[name]) for name in ('price','yield'))")
    assert 'name' in names("name == 'attack' and all(valid(row[name]) for name in ('price','yield'))")
    assert 'name' in names("any(name == 'attack' for name in config)")
    assert 'name' in names("any(name == 'attack' for name in ('attack','defend'))")


def test_mechanism_selector_branches_do_not_grow():
    # The lexical detector also sees the variable `name` used for an asset.
    # The one explicitly approved C889 prelisting guard is recorded exactly in
    # the fixture; it is a source boundary, not a mechanism-name dispatcher.
    allowed = json.loads((Path(__file__).parent/'fixtures/signal-selector-branches.json').read_bytes())
    selectors = {'key', 'model', 'formula', 'parent', 'mechanism', 'recipe', 'name'}
    for path in Path(native.__file__).parent.glob('*.py'):
        observed = Counter()
        tree = ast.parse(path.read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, (ast.If, ast.IfExp)):
                test = node.test
                if (bool(_selector_names(test) & selectors) and
                        any(isinstance(n, ast.Constant) and isinstance(n.value, str) for n in ast.walk(test))):
                    observed[ast.unparse(test)] += 1
        assert not observed-Counter(allowed.get(path.name, {})), path
        if path.name == 'holdouts.py':
            assert not any(isinstance(node, (ast.FunctionDef, ast.ClassDef)) for node in tree.body)


