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
                if (any(isinstance(n, ast.Name) and n.id in selectors for n in ast.walk(test)) and
                        any(isinstance(n, ast.Constant) and isinstance(n.value, str) for n in ast.walk(test))):
                    observed[ast.unparse(test)] += 1
        assert not observed-Counter(allowed.get(path.name, {})), path
        if path.name == 'holdouts.py':
            assert not any(isinstance(node, (ast.FunctionDef, ast.ClassDef)) for node in tree.body)


