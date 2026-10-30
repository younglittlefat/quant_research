"""Read the original observation barrier before preparing another FIRE batch.

This moves no authorization gate: provider_binding.extend_binding remains the
authority. It exposes the same missing-observation condition before expensive
Source/Pure work. It does not dispatch, append deliveries or certify accounts.
"""
import argparse
import json
from pathlib import Path

from quant_research.adapters.central import CentralStore, read_evidence_operation
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from run_native_fire_batch import read, reference, save


def missing_observations(body):
    delivered = {row.get('comparison_id') for row in body.get('deliveries', [])}
    return [row['comparison_id'] for row in body.get('comparisons', [])
            if row['comparison_id'] not in delivered]


def preflight(request_path, output_path):
    request_ref = reference(request_path)
    request = read(request_ref)
    assert request['author'] == '/root' and request['purpose'] == 'production'
    workspace = Path(__file__).resolve().parents[1]
    assert Path.cwd().resolve() == workspace
    with read_evidence_operation():
        ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=workspace,
                                     store=CentralStore())
        state = ledger.status()['state']
        body, _, revision = session.load_session(ledger, state=state,
                                                  materialize_accounts=False)
        assert body['run_id'] == request['run_id']
        assert body['started_at'] == request['started_at']
        missing = missing_observations(body)
        result = dict(schema='Root_original_FIRE_observation_preflight_v1',
            author='/root', status='passed' if not missing else 'STOP',
            request_ref=request_ref, Source=state['active_version'],
            body_revision=revision, unobserved_comparison_ids=missing,
            financial_calls=0, production_SQL_writes=0,
            scope='Only the unchanged original existing-comparison observation barrier; all original binding, pending/lease, financial and CAS gates remain required.')
        result_ref = save(output_path, result)
    print(json.dumps(dict(result_ref=result_ref, status=result['status'],
                         unobserved=len(missing)), ensure_ascii=False))
    return 0 if not missing else 3


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(preflight(args.input, args.output))
