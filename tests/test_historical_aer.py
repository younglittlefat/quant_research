import pytest

from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_backtest_service import historical_aer as aer


ITEM = {'item_id': 'archive-example', 'formula_key': 'example'}
WINDOW = {'start': '2020-01-02', 'end': '2020-12-31'}
REQUEST = {'lane': 'adaptive_etf_rotation', 'execution': {'initial_cash': 50000}, 'window': WINDOW,
           'experiment': ITEM}


def ref(name):
    return {'path': name, 'sha256': aer._ROUTERS[name][1]}


def provider(name, config):
    return {'entrypoint': ref(name), 'function': aer._ROUTERS[name][2], 'config': config,
            'dependencies': [] if name == aer._ANNUAL else [ref(aer._ANNUAL)]}


def test_aer_route_binds_basename_digest_function_and_engine():
    node = provider(aer._FINITE, {})
    assert aer.supports_aer_carrier('FiniteC889PeriodAER', node)
    assert aer.supports_aer_carrier('PeriodAER', node)
    assert not aer.supports_aer_carrier('FiniteC889PeriodAER', {**node, 'function': 'other'})
    assert not aer.supports_aer_carrier('FiniteC889PeriodAER', {**node, 'entrypoint': {**ref(aer._FINITE), 'sha256': '0'*64}})


def test_available_and_finite_choose_exact_historical_definitions(monkeypatch, tmp_path):
    observed = []

    def verify(ref, workspace):
        observed.append(ref['path'])
        return workspace / ref['path']

    monkeypatch.setattr(aer, 'verify_ref', verify)
    monkeypatch.setattr(aer, 'candidate_identity', lambda _: 'frozen-candidate')
    definition = canonical_hash(ITEM)
    old, available, finite = ({'catalog_ref': {'path': item}} for item in ('ordinary', 'available', 'finite'))
    original = {'original_design_hashes': {'frozen-candidate': definition}, 'original': old,
                'i70_design_hashes': {}, 'i70': {'catalog_ref': {'path': 'unused'}}}
    route = provider(aer._AVAILABLE, {'previous_entrypoint_ref': ref(aer._DISPATCH), 'previous_config': original,
                                    'available_window': {**WINDOW, 'end': '2020-12-30'}, 'available_config': available,
                                    'available_design_hashes': {'frozen-candidate': definition}})
    assert aer._route(route, REQUEST, 'PeriodAER', tmp_path)[0] == old
    shortened = {**REQUEST, 'window': route['config']['available_window']}
    assert aer._route(route, shortened, 'PeriodAER', tmp_path)[0] == available
    assert aer._DISPATCH in observed
    finite_route = provider(aer._FINITE, {'finite_routes': [{'candidate_id': 'frozen-candidate', 'window': WINDOW,
                                                           'experiment_sha256': definition, 'config': finite}]})
    assert aer._route(finite_route, REQUEST, 'FiniteC889PeriodAER', tmp_path)[0] == finite
    changed = {**REQUEST, 'experiment': {**ITEM, 'extra': 'tampered'}}
    with pytest.raises(EvidenceError, match='complete original experiment'):
        aer._route(finite_route, changed, 'FiniteC889PeriodAER', tmp_path)
    with pytest.raises(EvidenceError, match='complete archived experiment'):
        aer._route(route, changed, 'PeriodAER', tmp_path)
    with pytest.raises(EvidenceError, match='original experiment and cohort'):
        aer._route(finite_route, shortened, 'FiniteC889PeriodAER', tmp_path)
    fallback = provider(aer._FINITE, {'finite_routes': finite_route['config']['finite_routes'], 'previous_provider': route})
    assert aer._route(fallback, shortened, 'PeriodAER', tmp_path)[0] == available
    with pytest.raises(EvidenceError, match='original experiment and cohort'):
        aer._route(fallback, REQUEST, 'PeriodAER', tmp_path)


def test_recovery_cannot_repurpose_an_existing_file(tmp_path):
    source, target = tmp_path / 'origin', tmp_path / 'archive' / 'verified'
    source.write_bytes(b'original')
    aer._copy_verified(source, target, aer.file_hash(source))
    assert target.read_bytes() == source.read_bytes()
    target.write_bytes(b'changed!')
    with pytest.raises(EvidenceError, match='recovered file differs'):
        aer._copy_verified(source, target, aer.file_hash(source))
