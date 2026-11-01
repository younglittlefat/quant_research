"""New signal execution must stand alone from tools and old provider loaders."""
import ast
import builtins
from dataclasses import replace
from pathlib import Path

from quant_research.continuity import execution
from quant_research_signals import adapter, native
from tests.test_signal_contracts import admitted


def test_signal_package_has_no_script_execution_bridge():
    forbidden = {'exec', 'eval', '__import__', 'import_module', 'spec_from_file_location',
                 'SourceFileLoader', 'exec_module', 'run_path', 'run_module',
                 'provider_call', 'provider_dependencies'}
    for path in Path(adapter.__file__).parent.glob('*.py'):
        for node in ast.walk(ast.parse(path.read_text('utf-8'))):
            names = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                     else [node.module or ''] if isinstance(node, ast.ImportFrom) else [])
            assert not any(name == 'tools' or name.startswith('tools.') for name in names), path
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
