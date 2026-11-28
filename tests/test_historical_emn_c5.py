import pytest

from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_backtest_service import historical_emn_c5 as c5


def reference(source):
    return {'path': source[0], 'sha256': source[1]}


def test_c5_route_restricts_complete_original_definition(monkeypatch, tmp_path):
    experiment = {'item_id': 'example', 'formula_key': 'archived'}
    digest = canonical_hash(experiment)
    catalog, prior, impact = ({'path': name, 'sha256': 'b'*64} for name in ('catalog.json', 'prior.json', 'impact.json'))
    period, parent, tail, previous = map(reference, (c5._PERIOD_MODEL, c5._CASH_MODEL, c5._TAIL_MODEL, c5._LEGACY_DISPATCH))
    config = {'target_catalog_ref': catalog, 'snapshot_root': 'archived/stocks', 'source_identity': 'd'*64}
    docs = {catalog['path']: {'items': {'original-key': {'experiment': experiment, 'group': '53'}}},
            prior['path']: {'entrypoint': previous, 'config': {'original_design_hashes': {'candidate': digest}, 'original': config}},
            impact['path']: {'rows': [{'family': 'original', 'candidate_id': 'candidate', 'full_definition_sha256': digest,
                                      'routed_provider': 'emn_period_provider'}],
                             'family_summary': [{'family': 'original', 'adapter_class': 'PeriodEMN', 'module_ref': period}]}}
    provider = {'entrypoint': reference(c5._BASE_ROUTER), 'function': 'prepare', 'dependencies': [period, parent, tail],
                'config': {'candidate_entrypoint_ref': tail, 'candidate_config': {'previous_provider_ref': previous,
                            'previous_definition_ref': prior, 'family_map_ref': impact}}}
    request = {'lane': 'equity_market_neutral', 'execution': {'initial_cash': 1_000_000}, 'experiment': experiment}
    monkeypatch.setattr(c5, '_read', lambda ref, workspace: docs[ref['path']])
    monkeypatch.setattr(c5, 'verify_ref', lambda ref, workspace: workspace / ref['path'])
    monkeypatch.setattr(c5, 'candidate_identity', lambda experiment: 'candidate')
    assert c5.supports_c5_carrier('C5PeriodEMN', provider)
    assert not c5.supports_c5_carrier('PeriodEMN', provider)
    assert c5._route(provider, request, tmp_path) == (config, 'original-key', {'experiment': experiment, 'group': '53'},
                                                      {'tail': tail, 'period': period, 'cash': parent})
    with pytest.raises(EvidenceError, match='exact original registered definition'):
        c5._route(provider, {**request, 'experiment': {**experiment, 'formula_key': 'other'}}, tmp_path)
    with pytest.raises(EvidenceError, match='code dependencies differ'):
        c5._route({**provider, 'dependencies': [period, tail]}, request, tmp_path)
