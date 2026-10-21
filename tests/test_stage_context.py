from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from quant_research.continuity.cell_spec import load_spec
from quant_research.continuity.stage_context import StageContext


def save(path, value):
    path.write_text(json.dumps(value), 'utf-8')
    return pin(path)


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path.resolve()), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def context_spec(tmp_path):
    from quant_research.continuity.models import period_aer
    frozen = save(tmp_path/'request.json', {'fixture': True})
    return {'schema': 'research_cell_batch_v2', 'author': '/root', 'purpose': 'engineering_fixture',
            'new_subagents': 0, 'max_workers': 3, 'automatic_retry': False, 'Backtesting_imported75': 'deferred',
            'dependencies': {}, 'cells': [{'cell_id': 'fixture', 'lane': 'adaptive_etf_rotation',
            'execution_model': 'PeriodAER', 'cohort': 'cash_start_2024', 'roles': {'candidate': 'fixture'},
            'definition_ref': frozen, 'base_lineage_ref': frozen, 'stages': [{'name': 'Source',
            'function_ref': {'module': period_aer.__name__, 'function': 'technical_continue',
                             'stage_version': period_aer.STAGE_VERSION},
            'module_ref': pin(Path(period_aer.__file__)), 'request_ref': frozen, 'accepted_status': 'passed'}]}]}


def test_dependency_replacement_changes_only_spec_and_never_stage_code(tmp_path):
    first, second = tmp_path/'archive_first.py', tmp_path/'archive_second.py'
    first.write_text('def archive(): return "first"\n', 'utf-8')
    second.write_text('def archive(): return "second"\n', 'utf-8')
    spec = context_spec(tmp_path)
    before = spec['cells'][0]['stages'][0]['module_ref'].copy()
    results = []
    for implementation in (first, second):
        spec['dependencies']['archive'] = {'module_ref': pin(implementation), 'function': 'archive'}
        accepted = load_spec(save(tmp_path/(implementation.stem+'.json'), spec))
        ctx = StageContext(accepted, accepted['cells'][0], accepted['cells'][0]['stages'][0])
        results.append(ctx.function('archive')())
        assert ctx.stage_ref == before
        assert pin(Path(before['path'])) == before
    assert results == ['first', 'second']


def test_stale_reference_invalid_stage_and_wrong_version_stop(tmp_path):
    spec = context_spec(tmp_path)
    bad = deepcopy(spec)
    bad['cells'][0]['stages'][0]['module_ref']['sha256'] = '0'*64
    with pytest.raises(Exception, match='changed'):
        load_spec(save(tmp_path/'wrong-sha.json', bad))
    bad = deepcopy(spec)
    bad['cells'][0]['stages'][0]['name'] = 'wrong-stage'
    with pytest.raises(Exception, match='unknown or duplicate'):
        load_spec(save(tmp_path/'wrong-stage.json', bad))
    bad = deepcopy(spec)
    bad['cells'][0]['stages'][0]['function_ref']['stage_version'] += 1
    ctx = StageContext(bad, bad['cells'][0], bad['cells'][0]['stages'][0])
    with pytest.raises(Exception, match='version drift'):
        ctx.callable()
    bad = deepcopy(spec)
    bad['cells'][0]['stages'][0]['request_ref'].pop('bytes')
    with pytest.raises(Exception, match='three-field'):
        load_spec(save(tmp_path/'two-field.json', bad))


def test_frozen_dependency_cannot_change_after_context_construction(tmp_path):
    script = tmp_path/'dependency.py'
    script.write_text('def archive(): return 1\n', 'utf-8')
    spec = context_spec(tmp_path)
    spec['dependencies']['archive'] = {'module_ref': pin(script), 'function': 'archive'}
    ctx = StageContext(spec, spec['cells'][0], spec['cells'][0]['stages'][0])
    script.write_text('def archive(): return 2\n', 'utf-8')
    with pytest.raises(Exception, match='changed'):
        ctx.function('archive')


def test_stage_scoped_sibling_imports_are_explicit_and_restored(tmp_path, monkeypatch):
    import sys
    from quant_research.continuity.models import period_aer
    (tmp_path/'round13_sibling_fixture.py').write_text('VALUE = 19\n', 'utf-8')
    spec = context_spec(tmp_path)
    stage = spec['cells'][0]['stages'][0]
    stage['python_paths'] = [str(tmp_path)]
    ctx = StageContext(spec, spec['cells'][0], stage)
    def imported(context, request):
        import round13_sibling_fixture
        assert context is ctx
        if request.get('fail'):
            raise LookupError('original error')
        return {'value': round13_sibling_fixture.VALUE}
    monkeypatch.setattr(period_aer, 'technical_continue', imported)
    before = list(sys.path)
    try:
        assert ctx.callable()(ctx, {}) == {'value': 19}
        assert sys.path == before
        with pytest.raises(LookupError, match='original error'):
            ctx.callable()(ctx, {'fail': True})
        assert sys.path == before
    finally:
        sys.modules.pop('round13_sibling_fixture', None)
