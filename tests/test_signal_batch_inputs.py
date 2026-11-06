"""Batch inputs are rejected before data loading, accounts or central writes."""
import argparse
import inspect
import json
from types import SimpleNamespace

import pytest

from quant_research.adapters.storage import RunStore
from quant_research.continuity import cli
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research_signal_runtime import batch_inputs, workflow
from quant_research_signal_runtime.provider import reference


def test_wrong_argument_names_point_to_the_accepted_name(tmp_path):
    result = batch_inputs.check('batch-run', {'ref': {}}, tmp_path)
    assert result['status'] == 'failed'
    assert any(error.startswith('ref:') and 'plan_ref' in error for error in result['errors'])
    assert any(error.startswith('plan_ref:') and 'requires' in error for error in result['errors'])


def test_canonical_content_hash_is_not_a_file_reference(tmp_path):
    semantic = RunStore(tmp_path).freeze('reviews.json', {'run_id': 'fixture', 'reviews': []})
    path = tmp_path/'reviews.json'
    data = {'run_id': 'fixture', 'input_ref': {'path': str(path), 'sha256': semantic, 'bytes': path.stat().st_size}}
    result = batch_inputs.check('batch-review', data, tmp_path)
    assert any('canonical content hash' in error for error in result['errors'])
    with pytest.raises(ValueError, match='rejected before dispatch'):
        batch_inputs.require_valid('batch-review', data, tmp_path)


def _review_input(root, analysis, **extra):
    store = RunStore(root)
    store.freeze('result.json', {'fixture': 'saved comparison'})
    entry = {'label': 'one continuous', 'comparison_id': 'c1', 'classification': 'variant',
             'result_ref': reference(root/'result.json'), 'analysis': analysis,
             'evidence_refs': [reference(root/'result.json')], 'output': str(root/'review.json')}
    store.freeze('reviews.json', {'run_id': 'fixture', 'reviews': [entry], **extra})
    return {'run_id': 'fixture', 'input_ref': reference(root/'reviews.json')}


def test_review_input_needs_written_sections_and_one_report_source(tmp_path):
    empty = {field: '' for field in ANALYSIS_FIELDS}
    result = batch_inputs.check('batch-review', _review_input(tmp_path, empty, report_path=str(tmp_path/'r.md')), tmp_path)
    text = '\n'.join(result['errors'])
    assert 'write the researcher analysis' in text and 'title and introduction' in text
    written = (tmp_path/'written')
    written.mkdir()
    data = _review_input(written, {field: 'text' for field in ANALYSIS_FIELDS},
                         report_path=str(written/'r.md'), title='T', introduction='I')
    result = batch_inputs.check('batch-review', data, written)
    assert result['status'] == 'passed', result


def test_missing_bytes_resolve_only_for_the_named_file(tmp_path):
    (tmp_path/'data.json').write_text('{"a": 1}', encoding='utf-8')
    ref = reference(tmp_path/'data.json')
    ref.pop('bytes')
    assert batch_inputs.resolve({'x': [ref]}, tmp_path)['x'][0]['bytes'] == (tmp_path/'data.json').stat().st_size
    with pytest.raises(ValueError, match='does not name this file'):
        batch_inputs.resolve({'x': {**ref, 'sha256': '0'*64}}, tmp_path)


def test_freeze_reports_every_configuration_error_before_loading_data(tmp_path, monkeypatch):
    from quant_research_signal_runtime import adapter

    monkeypatch.setattr(adapter, 'read_inputs', lambda *args: pytest.fail('checker loaded data'))
    store = RunStore(tmp_path)
    store.freeze('card.json', dict(parent_mechanism='parent', history_refs=[], source_status='available',
        coverage='fixture', publication_frequency='monthly', effective_events=None, vintage_status='unknown_value',
        question='question', decision='proceed_historical', reason='reason', next_step='next'))
    (tmp_path/'panel.json').write_text('[]', encoding='utf-8')
    panel = reference(tmp_path/'panel.json')
    panel.pop('bytes')
    store.freeze('input.json', {'base_metadata': {'other': 1}, 'base_config': {'role': 'candidate'},
        'output_root': str(tmp_path/'output'), 'account_cache': str(tmp_path/'accounts'), 'item_ids': ['one'],
        'feasibility_refs': {'one': reference(tmp_path/'card.json')}, 'references': {'panel': panel},
        'formats': {}, 'limitations': [], 'snapshot_root': 'snapshot', 'scope': {}, 'source_refs': {},
        'specifications': [{'definition': {'item_id': 'one'}, 'mechanism': 'quant_research_signals.sector.absent'}]})
    (tmp_path/'batch').mkdir()
    result = batch_inputs.check('batch-freeze', {'run_id': 'fixture', 'input_ref': reference(tmp_path/'input.json'),
                                                 'destination': str(tmp_path/'batch')}, tmp_path)
    text = '\n'.join(result['errors'])
    for expected in ('base_metadata', 'base_config', 'unknown vintage qualification', 'reader formats',
                     'reference lacks bytes', 'not a frozen signal function', 'destination already exists'):
        assert expected in text, expected


def test_representative_reference_from_another_cohort_is_rejected(tmp_path):
    store = RunStore(tmp_path)
    store.freeze('plan.json', {'run_id': 'fixture'})
    store.freeze('request.json', {'window': {'start': '2020', 'end': '2026'}, 'execution': {'initial_cash': 100}})
    identity = {'account_window': {'start': '2019', 'end': '2026'}, 'initial_cash': 100}
    data = {'plan_ref': reference(tmp_path/'plan.json'), 'request_ref': reference(tmp_path/'request.json'),
            'output': str(tmp_path/'out'), 'reference_root': str(tmp_path), 'reference_account': {'identity': identity}}
    result = batch_inputs.check('batch-validate', data, tmp_path)
    assert any('reference cohort' in error for error in result['errors'])


def test_review_template_takes_identities_from_registered_results(tmp_path, monkeypatch):
    windows = {'continuous': {'start': '2020-01-02', 'end': '2021-12-31'}}
    store = RunStore(tmp_path)
    store.freeze('result.json', {'comparison': {}})
    result_ref = reference(tmp_path/'result.json')
    body = {'run_id': 'fixture', 'period_plan_ref': {'path': 'period.json', 'sha256': 'period'},
            'comparisons': [{'item_id': 'one', 'comparison_id': 'c1', 'window': windows['continuous'],
                             'result_path': str(tmp_path/'result.json')}],
            'deliveries': [{'item_id': 'c1', 'status': 'completed', 'classification': 'variant',
                            'result_ref': result_ref}]}
    store.freeze('collection.json', {'run_id': 'fixture', 'period_plan_ref': body['period_plan_ref'], 'prior_attempts': [],
        'items': {'one': {'continuous': {'comparison_id': 'c1', 'result_ref': result_ref,
                                         'window': windows['continuous'], 'sessions': 2, 'normal': {'excess': 0.1}}}}})
    monkeypatch.setattr(workflow, 'task', lambda *args: body)
    monkeypatch.setattr(workflow, 'period_windows', lambda *args: ({}, windows))
    ledger = SimpleNamespace(workspace=tmp_path)
    arguments = dict(run_id='fixture', collection_ref=reference(tmp_path/'collection.json'),
                     output_root=str(tmp_path/'reviews'), destination=str(tmp_path/'draft.json'))
    assert batch_inputs.check('batch-review-template', arguments, tmp_path)['status'] == 'passed'
    out = workflow.review_template(ledger, **arguments)
    assert out['reviews'] == 1 and out['sections_to_write'] == len(ANALYSIS_FIELDS)
    entry = json.loads((tmp_path/'draft.json').read_text(encoding='utf-8'))['reviews'][0]
    assert entry['classification'] == 'variant' and entry['result_ref'] == result_ref
    assert entry['evidence_refs'] == [arguments['collection_ref']] and not any(entry['analysis'].values())
    unedited = batch_inputs.check('batch-review', {'run_id': 'fixture', 'input_ref': out['draft_ref']}, tmp_path)
    assert any('write the researcher analysis' in error for error in unedited['errors'])
    with pytest.raises(ValueError, match='already exists'):
        workflow.review_template(ledger, **arguments)
    body['deliveries'] = []
    with pytest.raises(ValueError, match='register the completed campaign'):
        workflow.review_template(ledger, **{**arguments, 'destination': str(tmp_path/'second.json')})


def test_research_cli_checks_the_same_action_table_before_dispatch():
    parser = argparse.ArgumentParser()
    cli.configure(parser.add_subparsers())
    research = parser._subparsers._group_actions[0].choices['research']
    choices = next(action for action in research._actions if action.dest == 'action').choices
    assert {choice for choice in choices if choice.startswith('batch-')} == set(batch_inputs.operations())
    source = inspect.getsource(cli.dispatch)
    assert source.index('require_valid') < source.index('operations()[args.action]')


def _representative_fixture(root, accounts):
    window = {'start': '2020-01-02', 'end': '2021-12-31'}
    store = RunStore(root)
    for name in ('base-source', 'other-source', 'policy', 'plan'):
        store.freeze(name+'.json', {'fixture': name})
    sources = {'base': reference(root/'base-source.json'), 'other': reference(root/'other-source.json')}
    market = RunStore(root/'market')
    market.freeze('market.json', {'cohorts': {'continuous': {'window': window, 'locked_source_refs': sources}}})
    market.freeze('result.json', {'market_ref': reference(root/'market'/'market.json'),
                                  'valuation_policy_refs': {'base': reference(root/'policy.json')}})
    store.freeze('packet.json', {'cohorts': {'continuous': window}, 'market_ref': reference(root/'market'/'market.json'),
                                 'specifications': [{'definition': {'item_id': 'base'}}]})
    store.freeze('provider.json', {'config': {'role': 'control', 'item_id': 'base', 'packet_ref': reference(root/'packet.json')}})
    store.freeze('batch.json', {'run_id': 'fixture', 'provider_ref': reference(root/'provider.json')})
    rows = [{'account_id': name, 'root': str(root/'accounts'), 'identity': {
        'account_window': window if same_window else {'start': '2024-01-02', 'end': '2024-12-31'},
        'initial_cash': 100, 'sources': {'locked_valuation_source': sources[item]['sha256']}}}
        for name, same_window, item in accounts]
    store.freeze('receipt.json', {'account_refs': rows})
    mandate = {'lane': 'financial_sector_tactical_allocation', 'target': 'base', 'benchmarks': {'base': {}},
               'valuation_policy_refs': {}, 'execution': {'initial_cash': 100}, 'constraints': {}}
    bodies = {'fixture': {'status': 'active'}, 'prior': {'validation_ref': reference(root/'receipt.json')}}
    ledger = SimpleNamespace(workspace=root, status=lambda: {'state': {}}, mandate=lambda state: mandate)
    arguments = dict(run_id='fixture', plan_ref=reference(root/'batch.json'), reference_run_id='prior',
                     destination=str(root/'representative-inputs'), output=str(root/'base-representative'),
                     reason='fixture revision', authorization_ref=reference(root/'plan.json'))
    return ledger, bodies, arguments


def test_representative_template_locates_the_same_cohort_and_source_account(tmp_path, monkeypatch):
    ledger, bodies, arguments = _representative_fixture(
        tmp_path, [('other-source', True, 'other'), ('other-cohort', False, 'base'), ('exact', True, 'base')])
    monkeypatch.setattr(workflow, 'task', lambda ledger, run_id: bodies[run_id])
    assert batch_inputs.check('batch-representative-template', arguments, tmp_path)['status'] == 'passed'
    out = workflow.representative_template(ledger, **arguments)
    assert out['reference_account'] == 'exact' and out['item_id'] == 'base'
    data = json.loads((tmp_path/'representative-inputs'/'representative-input.json').read_text(encoding='utf-8'))
    assert 'root' not in data['reference_account'] and data['reference_root'] == str(tmp_path/'accounts')
    request = json.loads((tmp_path/'representative-inputs'/'base-request.json').read_text(encoding='utf-8'))
    assert request['mandate']['benchmarks']['base']['config']['item_id'] == 'base'
    assert request['mandate']['valuation_policy_refs'] == {'base': reference(tmp_path/'policy.json')}
    assert batch_inputs.check('batch-validate', data, tmp_path)['status'] == 'passed'
    repeated = batch_inputs.check('batch-representative-template', arguments, tmp_path)
    assert any('already exists' in error for error in repeated['errors'])


def test_representative_template_names_the_item_whose_source_an_account_uses(tmp_path, monkeypatch):
    ledger, bodies, arguments = _representative_fixture(
        tmp_path, [('other-source', True, 'other'), ('other-cohort', False, 'base')])
    monkeypatch.setattr(workflow, 'task', lambda ledger, run_id: bodies[run_id])
    with pytest.raises(ValueError, match='no single validated account') as error:
        workflow.representative_template(ledger, **arguments)
    accounts = {row['account_id']: row for row in error.value.context['accounts']}
    assert accounts['other-source']['source_matches_items'] == ['other']
    assert accounts['other-cohort']['source_matches_items'] == ['base']
    assert not (tmp_path/'representative-inputs').exists()


def test_review_facts_project_collected_figures_without_new_metrics():
    from quant_research_signal_runtime.reporting import review_facts
    period = lambda value, pnl=None: {'metrics': {'annual_return': value}, **({'asset_pnl_cny': pnl} if pnl else {})}
    metrics = {'window': {'start': 'a', 'end': 'b'}, 'sessions': 3, 'normal': {'annual_return_gap': 0.01},
               'scenario_base_comparisons': {'base:candidate_cost': {'annual_return_gap': -0.002}},
               'controls': {'reverse': {'annual_return_gap': 0.03}},
               'accounts': {'candidate': {'total_cost_cny': 5., 'max_daily_adv_participation': 0.04, 'adv_coverage': 0.99},
                            'control': {'total_cost_cny': 2.}},
               'period_analysis': {
                   'candidate': {'periods': {'regime_a': period(0.10), 'regime_b': period(0.02),
                                             'continuous': period(0.05, {'x': 3., 'y': -1.})}},
                   'control': {'periods': {'regime_a': period(0.05), 'regime_b': period(0.04),
                                           'continuous': period(0.04, {'x': 1., 'y': 2.})}}},
               'pnl_difference_cny': {'x': 2., 'y': -3.}}
    facts = review_facts(metrics, ranked=1)
    assert facts['annual_return_gap'] == {'normal': 0.01, 'base:candidate_cost': -0.002}
    assert facts['control_annual_return_gap'] == {'reverse': 0.03} and facts['total_cost_cny'] == {'candidate': 5., 'control': 2.}
    regime = facts['period_annual_return_difference']['regime']
    assert regime['windows'] == 2 and regime['candidate_higher'] == 1 and list(regime['lowest']) == ['regime_b']
    assert facts['continuous_pnl_difference_cny'] == {
        'net': -1., 'largest_shortfalls': [{'asset': 'y', 'difference': -3., 'candidate': -1., 'control': 2.}],
        'largest_gains': [{'asset': 'x', 'difference': 2., 'candidate': 3., 'control': 1.}]}
    assert review_facts({'normal': {}})['new_rule'] == {'annual_return_gap': None, 'exposure_status': None}


def _freeze_fixture(root, candidate_definition):
    store = RunStore(root)
    snapshot = RunStore(root/'market'/'snapshot')
    (root/'market'/'snapshot'/'prices.parquet').write_bytes(b'fixture prices')
    snapshot.freeze('manifest.json', {'entries': {'prices': {'file': 'prices.parquet'}}})
    store.freeze('plan.json', {'fixture': 'plan'})
    store.freeze('review.json', {'fixture': 'review'})
    RunStore(root/'market').freeze('market.json', {'fixture': 'market'})
    RunStore(root/'market').freeze('result.json', {'snapshot_root': str(root/'market'/'snapshot'),
        'market_ref': reference(root/'market'/'market.json'), 'source_review_ref': reference(root/'review.json')})
    definition = {'item_id': 'BASE', 'lane': 'financial_sector_tactical_allocation', 'mechanism': 'Base',
                  'formula': 'base formula', 'formula_key': 'base:v1', 'hypothesis': 'base hypothesis',
                  'historical_delta': 'none', 'comparison': 'none', 'round_number': 1}
    spec = {'definition': definition, 'mechanism': 'quant_research_signals.sector.downside_clustering',
            'preparation': 'quant_research_signal_runtime.adapter.prepare_sector_prices', 'parameters': {},
            'roles': ['candidate', 'control'], 'code_files': {'x': 'y'}, 'input_hashes': {}, 'environment': {}}
    store.freeze('packet.json', {'specifications': [spec], 'references': {'prices': {'path': 'old', 'sha256': 'old'}},
                                 'formats': {'prices': {'format': 'parquet'}}, 'limitations': ['kept'],
                                 'scope': {'process_tree_rss_bytes': 1}})
    store.freeze('provider.json', {'config': {'packet_ref': reference(root/'packet.json')}, 'strategy_id': 'base',
                                   'reference_refs': []})
    card = dict(classification='variant', parent_mechanism='parent', history_refs=[reference(root/'plan.json')],
                source_status='available', coverage='fixture', publication_frequency='monthly', effective_events=None,
                vintage_status='conditional', question='question', decision='proceed_historical', reason='reason',
                next_step='next')
    store.freeze('draft.json', {'market_result_ref': reference(root/'market'/'result.json'), 'base_item': 'BASE',
        'template_provider_ref': reference(root/'provider.json'), 'source_refs': [reference(root/'plan.json')],
        'scope': {'budget_basis': 'fixture budget'}, 'feasibility_common': card,
        'candidates': [{'item_id': 'NEW', 'declaration': {'mechanism': 'quant_research_signals.sector.peer_lead_lag'},
                        'definition': candidate_definition, 'feasibility': {'question': 'own question'}}]})
    ledger = SimpleNamespace(workspace=root)
    arguments = dict(run_id='fixture', input_ref=reference(root/'draft.json'),
                     destination=str(root/'freeze-inputs'), batch_destination=str(root/'batch'))
    return ledger, arguments


def test_freeze_template_builds_a_checked_configuration_from_the_draft(tmp_path, monkeypatch):
    import quant_research_signals.sector  # noqa: F401 - frozen functions must be loaded
    import quant_research_signal_runtime.adapter  # noqa: F401
    written = {'mechanism': 'Peer lead', 'formula': 'corr lead', 'formula_key': 'new:v1', 'hypothesis': 'new idea',
               'historical_delta': 'new delta', 'comparison': 'Base', 'round_number': 2}
    ledger, arguments = _freeze_fixture(tmp_path, written)
    monkeypatch.setattr(workflow, 'task', lambda *args: {'status': 'active'})
    assert batch_inputs.check('batch-freeze-template', arguments, tmp_path)['status'] == 'passed'
    out = workflow.freeze_template(ledger, **arguments)
    assert out['items'] == ['NEW'] and out['base_item'] == 'BASE'
    config = json.loads((tmp_path/'freeze-inputs'/'batch-configuration.json').read_text(encoding='utf-8'))
    assert config['references']['prices'] == reference(tmp_path/'market'/'snapshot'/'prices.parquet')
    assert config['base_config'] == {'item_id': 'BASE', 'role': 'control', 'match_experiment': True}
    assert [row['definition']['item_id'] for row in config['specifications']] == ['BASE', 'NEW']
    assert all('code_files' not in row for row in config['specifications'])
    assert config['specifications'][1]['definition']['hypothesis'] == 'new idea'
    assert config['scope']['budget_basis'] == 'fixture budget' and config['scope']['process_tree_rss_bytes'] == 1
    assert config['source_refs'][-1] == reference(tmp_path/'market'/'result.json')
    card = json.loads((tmp_path/'freeze-inputs'/'NEW-feasibility.json').read_text(encoding='utf-8'))
    assert card['question'] == 'own question' and card['vintage_status'] == 'conditional'


def test_freeze_template_refuses_a_candidate_that_repeats_the_template(tmp_path, monkeypatch):
    copied = {'mechanism': 'Peer lead', 'formula': 'base formula', 'formula_key': 'new:v1',
              'hypothesis': 'new idea', 'historical_delta': 'new delta', 'comparison': 'Base'}
    ledger, arguments = _freeze_fixture(tmp_path, copied)
    monkeypatch.setattr(workflow, 'task', lambda *args: {'status': 'active'})
    with pytest.raises(ValueError, match='none may repeat the template') as error:
        workflow.freeze_template(ledger, **arguments)
    assert error.value.context['missing'] == ['round_number'] and error.value.context['repeated'] == ['formula']
    assert not (tmp_path/'freeze-inputs').exists()


def test_input_command_writes_checked_wrappers_with_file_references(tmp_path, capsys):
    RunStore(tmp_path).freeze('batch.json', {'run_id': 'fixture', 'item_ids': ['one', 'two']})
    output = tmp_path/'run-one.json'
    code = batch_inputs.main(['input', '--output', str(output), '--action', 'batch-run', '--workspace', str(tmp_path),
                              'plan_ref=@batch.json', 'item_ids=["one"]'])
    assert code == 0
    data = json.loads(output.read_text(encoding='utf-8'))
    assert data == {'plan_ref': reference(tmp_path/'batch.json'), 'item_ids': ['one']}
    capsys.readouterr()
    rejected = tmp_path/'run-three.json'
    assert batch_inputs.main(['input', '--output', str(rejected), '--action', 'batch-run', '--workspace', str(tmp_path),
                              'ref=@batch.json']) == 1
    assert 'did you mean plan_ref' in capsys.readouterr().out and not rejected.exists()
    assert batch_inputs.build_input(['run_id=fixture-1', 'cost=1.0']) == {'run_id': 'fixture-1', 'cost': 1.0}
    with pytest.raises(ValueError, match='distinct KEY=VALUE'):
        batch_inputs.build_input(['run_id'])
