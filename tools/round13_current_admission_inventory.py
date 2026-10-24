"""Run the unchanged admitted AER preparation against read-only production.

This freezes current full NI before a technical migration. All generated files
are in an independent NAS test namespace; no account or ledger writes exist.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import time
from unittest.mock import patch

from round13_all_lane_history import ReadOnlyLedger
from round13_fixture_storage import ReadOnlyProduction, fixture_output_root
from validate_round13_aer_preparation import load, read, reference, save


def run(input_ref):
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.continuity import central_ledger
    from quant_research.continuity.contracts import environment_identity, runtime_identity

    config = read(input_ref)
    assert config['author'] == '/root' and config['automatic_retry'] is False
    root = fixture_output_root(config['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    (root/'executed-inventory-driver.py').write_bytes(Path(__file__).read_bytes())
    save(root/'input-reference.json', input_ref)
    started = time.perf_counter()
    identity = dict(code_identity=runner.code_identity(), runtime_identity=runtime_identity(),
                    environment_identity=environment_identity())
    identity_ref = save(root/'current-identity.json', identity)
    request = deepcopy(read(config['original_request_ref']))
    request.update(actual_owner_PID=os.getpid(), Source_version=config['Source_version'],
                   expected_body_revision=config['expected_body_revision'],
                   identity_ref=identity_ref, guard_receipt_ref=config['guard_receipt_ref'],
                   output_root=str(root/'original-readonly-output'))
    if config.get('selection'):
        selection = config['selection']
        assert set(selection) == {'items', 'cohort', 'window', 'remaining_classification_ref'}
        catalog = read(request['ordinary_catalog_ref'])
        assert selection['window'] == catalog['cohorts'][selection['cohort']]['window']
        assert len(selection['items']) == len(set(selection['items']))
        assert all(item in catalog['items'] for item in selection['items'])
        remaining = read(selection['remaining_classification_ref'])
        assert any(row['classification'] == 'requires_new_M'
                   and row['item'] in selection['items'] and row['cohort'] == selection['cohort']
                   for row in remaining['rows'])
        request.update(items=selection['items'], cohort=selection['cohort'], window=selection['window'])
    assert all(request[key] is False for key in (
        'funds_authorized', 'PUBLIC_authorized', 'Source_adopted', 'automatic_retry'))
    request_ref = save(root/'current-request.json', request)
    production = ReadOnlyProduction()

    def ledger_factory(lane, *, workspace, store):
        assert lane == 'adaptive_etf_rotation' and store is production
        return ReadOnlyLedger(lane, workspace=workspace, store=production)

    entry = read(config['original_owner_result_ref'])
    actual_stage = next(row['stage'] for row in entry['stage_records']
                        if row['stage'].get('entrypoint_ref') == config['original_reader_ref'])
    assert actual_stage['request_ref'] == config['original_request_ref']
    assert actual_stage['call_style'] == 'reference' and actual_stage['function'] == 'main'
    reader = load('_round13_original_current_admission_reader',
                  config['original_reader_ref']['path'])
    assert reference(reader.__file__) == config['original_reader_ref']
    with patch.object(central, 'CentralStore', lambda *a, **k: production), \
            patch.object(central_ledger, 'MySQLResearchLedger', ledger_factory), \
            central.read_evidence_operation():
        ledger = ReadOnlyLedger('adaptive_etf_rotation', workspace=Path.cwd(), store=production)
        before = ledger.status()
        before_body, revision = production.get('research_session',
                                               'adaptive_etf_rotation/research-period-aer-20261006')
        assert revision == config['expected_body_revision']
        assert before['state']['active_version'] == config['Source_version']
        reader.main(request_ref)
        result_ref = reference(root/'original-readonly-output/result.json')
        result = read(result_ref)
        after_body, after_revision = production.get('research_session',
                                                   'adaptive_etf_rotation/research-period-aer-20261006')
        assert after_body == before_body and after_revision == revision and ledger.status() == before
        assert result['Source_version'] == config['Source_version']
        assert all(result[key] == 0 for key in (
            'financial_calls', 'PUBLIC_calls', 'research_ledger_writes',
            'new_accounts', 'normal_samples_added', 'new_subagents'))
    proof = dict(schema='round13_current_original_full_NI_inventory', status='passed',
                 Source_version=config['Source_version'], original_reader_ref=config['original_reader_ref'],
                 result_ref=result_ref, request_ref=request_ref, identity_ref=identity_ref,
                 production_SQL_writes=0, financial_calls=0, new_PUBLIC=0, new_normal_samples=0,
                 wall_seconds=time.perf_counter()-started)
    save(root/'result.json', proof)
    print(json.dumps(proof, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    run(reference(args.input))
