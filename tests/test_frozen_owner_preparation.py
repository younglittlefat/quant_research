"""Preparation and execution share one PID, with an explicit read barrier."""
import importlib.util
import json
import os
from pathlib import Path
import sys

import pytest

from quant_research.continuity import cell_pipeline
from quant_research.continuity.models.period_aer import _stage_reference


def owner_module():
    path = Path(__file__).parents[1]/'tools/run_frozen_cells_owner.py'
    spec = importlib.util.spec_from_file_location('_test_frozen_owner', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture_inputs(tmp_path):
    spec_path = tmp_path/'ready-spec.json'
    spec_path.write_text('{}', encoding='utf-8')
    frozen = _stage_reference(spec_path)
    prepared_path = tmp_path/'preparation-result.json'
    prepared_path.write_text(json.dumps({'status': 'prepared_original_saved_stage_spec',
        'actual_owner_PID': os.getpid(), 'spec_ref': frozen}), encoding='utf-8')
    return frozen, _stage_reference(prepared_path)


def test_preparation_does_not_execute_until_root_returns_same_spec(tmp_path, monkeypatch):
    owner = owner_module()
    frozen, prepared = fixture_inputs(tmp_path)
    calls = []
    replies = iter([json.dumps({'preparation_spec_ref': frozen}), json.dumps({'spec_ref': frozen})])
    def run(ref, root):
        calls.append((ref, Path(root).name, os.getpid()))
        return {'status': 'completed', 'stage_records': [{'result_ref': prepared}]} if len(calls) == 1 else {
            'status': 'completed', 'stage_records': []}
    monkeypatch.setattr(sys, 'argv', ['owner', str(tmp_path/'owner')])
    monkeypatch.setattr('builtins.input', lambda: next(replies))
    monkeypatch.setattr(cell_pipeline, 'run_cells', run)
    owner.main()
    assert [row[1] for row in calls] == ['preparation-pipeline', 'pipeline']
    assert {row[2] for row in calls} == {os.getpid()}
    assert json.loads((tmp_path/'owner/Root-prepared-stage-input.json').read_bytes()) == {'spec_ref': frozen}


def test_wrong_confirmation_never_dispatches_prepared_stage(tmp_path, monkeypatch):
    owner = owner_module()
    frozen, prepared = fixture_inputs(tmp_path)
    calls = []
    replies = iter([json.dumps({'preparation_spec_ref': frozen}), json.dumps({'spec_ref': {}})])
    def run(ref, root):
        calls.append(ref)
        return {'status': 'completed', 'stage_records': [{'result_ref': prepared}]}
    monkeypatch.setattr(sys, 'argv', ['owner', str(tmp_path/'owner')])
    monkeypatch.setattr('builtins.input', lambda: next(replies))
    monkeypatch.setattr(cell_pipeline, 'run_cells', run)
    with pytest.raises(ValueError, match='exact prepared spec'):
        owner.main()
    assert len(calls) == 1
    assert (tmp_path/'owner/failure.json').is_file()
    assert not (tmp_path/'owner/result.json').exists()
