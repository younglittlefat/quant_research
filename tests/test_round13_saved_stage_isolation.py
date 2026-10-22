"""Regressions from the real saved-stage fixture's alias-write escape."""
from contextlib import ExitStack
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import sys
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
