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
