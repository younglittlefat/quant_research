"""Regressions from the real saved-stage fixture's alias-write escape."""
from contextlib import ExitStack
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import sys
import time
import types
from unittest.mock import patch

import pytest

from quant_research.adapters import storage
from quant_research.continuity import session, provider_binding


spec = importlib.util.spec_from_file_location(
    '_round13_fixture_test', Path(__file__).resolve().parents[1]/'tools/benchmark_round13_stages.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


def test_preimported_session_and_provider_writers_cannot_escape_isolation():
    original = storage.write_json
    captured = SimpleNamespace(write_json=original)
    def reject(*args, **kwargs):
        raise RuntimeError('engineering write outside declared output')
    with patch.dict(sys.modules, {'quant_research._fixture_preimported_writer': captured}):
        with ExitStack() as stack:
            names = fixture.isolate_json_writers(stack, original, reject)
            assert {'quant_research.continuity.session',
                    'quant_research.continuity.provider_binding'} <= set(names)
            for module in (storage, session, provider_binding, captured):
                with pytest.raises(RuntimeError, match='outside declared output'):
                    module.write_json('forbidden-session.json', {})
        assert all(module.write_json is original
                   for module in (storage, session, provider_binding, captured))


def test_all_field_comparison_does_not_ignore_report_or_nonfinancial_fields():
    original = {'funds': 0, 'report_ref': {'path': 'frozen', 'sha256': 'old'},
                'automatic_retry': False}
    for changed in ({**original, 'report_ref': {'path': 'new', 'sha256': 'old'}},
                    {**original, 'automatic_retry': True},
                    {**original, 'funds': 0.0}):
        with pytest.raises(AssertionError):
            fixture.exact(original, changed)


def test_ordinary_binder_import_binds_only_producer_clock_and_restores_it(tmp_path):
    path = tmp_path/'fixture_binder.py'
    path.write_text('fixture binder code identity\n', encoding='utf-8')
    module = types.ModuleType('_round13_ordinary_binder')
    module.__file__ = str(path)
    module.time = time
    exec('def bind():\n start = time.perf_counter()\n '
         'sum(i*i for i in range(1000))\n return time.perf_counter()-start\n', module.__dict__)
    original_import = __import__
    with patch.dict(sys.modules, {module.__name__: module}):
        assert original_import(module.__name__).bind() > 0
        outside_start = time.perf_counter()
        with ExitStack() as stack:
            fixture.bind_imported_fixture_clock(stack, module.__name__, fixture.reference(path),
                                                fixture.fixture_time_module())
            assert __import__(module.__name__).bind() == 0
            assert time.perf_counter() > outside_start
        assert module.time is time
        assert __import__ is original_import


def test_ordinary_binder_import_rejects_wrong_code_identity(tmp_path):
    first = tmp_path/'first.py'
    second = tmp_path/'second.py'
    first.write_text('first\n', encoding='utf-8')
    second.write_text('different\n', encoding='utf-8')
    module = types.ModuleType('_round13_wrong_binder')
    module.__file__ = str(second)
    module.time = time
    with patch.dict(sys.modules, {module.__name__: module}), ExitStack() as stack:
        fixture.bind_imported_fixture_clock(stack, module.__name__, fixture.reference(first),
                                            fixture.fixture_time_module())
        with pytest.raises(AssertionError):
            __import__(module.__name__)
