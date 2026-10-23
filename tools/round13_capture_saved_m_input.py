"""Capture the actual saved-M pre-signature inputs into independent NAS fixtures."""
import argparse
from pathlib import Path

from round13_fixture_storage import NASFixtureLedger, NASFixtureStore, ReadOnlyProduction, fixture_output_root
from validate_round13_aer_preparation import read, reference, save
from quant_research.core.experiment import canonical_hash


def run(config_ref):
    q = read(config_ref)
    assert q['author'] == '/root' and q['automatic_retry'] is False
    seed = read(q['complete_current_seed_ref'])
    production = ReadOnlyProduction()
    results = []
    with production.batch_connections():
        for case in q['cases']:
            original = read(case['original_M_result_ref'])
            context = read(original['context_ref'])
            request = read(context['bootstrap_ref'])
            assert original['status'] == 'passed_STOP_before_saved_N_Root_six_independent_review_and_PUBLIC'
            assert original['item'] == request['item'] == case['item']
            assert request['helper_ref'] == q['original_M_entry_ref']
            checkpoint = context['checkpoint']
            assert checkpoint['Source_version'] == 190
            body, revision = production.get('research_session',
                'adaptive_etf_rotation/'+checkpoint['run_id'], revision=checkpoint['session_revision'])
            assert canonical_hash(body) == checkpoint['metadata_body_sha256'] == revision
            assert len(body['comparisons']) == checkpoint['comparisons']
            assert len(body['deliveries']) == checkpoint['deliveries']
            root = fixture_output_root(case['output_root'])
            assert not root.exists()
            root.mkdir(parents=True)
            save(root/'input-reference.json', config_ref)
            (root/'executed-saved-M-input-capture.py').write_bytes(Path(__file__).read_bytes())
            store = NASFixtureStore(root/'central', body, revision, production=production)
            rows = seed['rows'][:checkpoint['ledger_sequence']]
            assert rows[-1][0] == checkpoint['ledger_sequence']
            ledger = NASFixtureLedger('adaptive_etf_rotation', workspace=Path.cwd(), store=store, seed_rows=rows)
            status = ledger.status()
            assert status['sha256'] == checkpoint['ledger_sha256']
            assert status['sequence'] == checkpoint['ledger_sequence']
            assert canonical_hash(status['state']) == checkpoint['full_state_sha256']
            proof = dict(status='passed_original_saved_M_before_signature_inputs',
                item=case['item'], original_M_result_ref=case['original_M_result_ref'],
                original_bootstrap_ref=context['bootstrap_ref'], original_context_ref=original['context_ref'],
                checkpoint=checkpoint, source_body_ref=save(root/'original-body.json', body),
                original_M_entry_ref=q['original_M_entry_ref'],
                production_SQL_writes=0, financial_calls=0, normal_samples_added=0,
                M_migration_admitted=False)
            result_ref = save(root/'capture-proof.json', proof)
            results.append(dict(item=case['item'], proof_ref=result_ref))
    print(results, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    run(reference(args.input))
