"""Read-only census and unchanged production preflight for ordinary AER cells."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import time

from round13_all_lane_history import ReadOnlyLedger
from round13_fixture_storage import ReadOnlyProduction
from validate_round13_aer_preparation import load, read, reference, save


def run(config_path):
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.continuity.contracts import runtime_identity
    q = read(reference(config_path))
    root = Path(q['output_root'])
    assert str(root).lower().startswith('\\\\fnos\\backtesting_archive\\quant_research\\maintenance\\')
    assert not root.exists() and q['author'] == '/root'
    root.mkdir(parents=True)
    save(root/'input-reference.json', reference(config_path))
    (root/'executed-inventory.py').write_bytes(Path(__file__).read_bytes())
    started = time.perf_counter()
    guard = load('_ordinary9_original_guard', q['guard_ref']['path'])
    assert reference(guard.__file__) == q['guard_ref']
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    classification = read(q['classification_ref'])
    catalog = read(q['catalog_ref'])
    rows = []
    for cell in classification['rows']:
        if cell['classification'] != 'requires_new_M':
            continue
        item = catalog['items'][cell['item']]
        assert item['candidate_id'] == cell['candidate_id']
        controls = item['controls']
        original_roles = ['candidate', *controls]
        if len(controls) == 1:
            original_roles.append('deployed_base')
        category = ('ordinary9_explicit_Base' if len(controls) == 1 else
                    'native9_Base_equivalence_pending' if len(controls) == 2 else
                    'more_than9_native_roles')
        rows.append({**cell, 'controls': controls, 'roles': original_roles,
                     'native_account_slots': 3*len(original_roles),
                     'category': category,
                     'cohort_in_current_catalog': cell['cohort'] in catalog['cohorts']})
    assert len(rows) == 420 and len({r['cell_key'] for r in rows}) == 420
    store = ReadOnlyProduction()
    with read_evidence_operation(), store.batch_connections():
        ledger = ReadOnlyLedger('adaptive_etf_rotation', workspace=Path.cwd(), store=store)
        before = ledger.status()
        body, revision = store.get('research_session',
                                  'adaptive_etf_rotation/research-period-aer-20261006')
        actual_runtime = runtime_identity()
        registered = before['state']['versions'][before['state']['active_version']]['runtime']
        deltas = [{ 'file': key, 'registered': registered.get(key), 'current': actual_runtime.get(key)}
                  for key in sorted(set(registered)|set(actual_runtime))
                  if registered.get(key) != actual_runtime.get(key)]
        try:
            preflight = ledger._preflight(before['state'])
        except Exception as exc:
            preflight = dict(status='STOP', error_type=type(exc).__name__, error=str(exc),
                             details=getattr(exc, 'details', None))
        after_body, after_revision = store.get('research_session', body['lane']+'/'+body['run_id'])
        assert after_body == body and after_revision == revision and ledger.status() == before
    save(root/'registered-runtime.json', registered)
    save(root/'current-runtime.json', actual_runtime)
    save(root/'production-checkpoint-readonly.json', dict(
        head=before['sha256'], sequence=before['sequence'],
        active_version=before['state']['active_version'],
        active_runtime=registered, session_revision=revision,
        lease=before['state'].get('lease'), pending=before['state'].get('pending')))
    result = dict(schema='round13_AER_newM_ordinary9_census', author='/root',
        recorded_at=datetime.now().astimezone().isoformat(),
        classification_ref=q['classification_ref'], catalog_ref=q['catalog_ref'],
        count=len(rows), category_counts=dict(Counter(r['category'] for r in rows)),
        cohort_counts=dict(Counter(r['cohort'] for r in rows)), rows=rows,
        original_provider_ref=q['original_provider_ref'],
        account_slot_evidence='Unchanged PeriodAER role/account_jobs rules; explicit Base is an original native role. Full NI and admission still required before dispatch.',
        production_Source=before['state']['active_version'],
        production_head=before['sha256'], production_sequence=before['sequence'],
        production_session_revision=revision, original_preflight=preflight,
        runtime_differences=deltas, production_writes=0, financial_calls=0,
        wall_seconds=time.perf_counter()-started)
    save(root/'result.json', result)
    print(json.dumps({k:v for k,v in result.items() if k != 'rows'}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    run(parser.parse_args().input)
