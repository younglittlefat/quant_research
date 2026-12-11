"""Refresh representative delivery after summary v2 without replaying an account."""
from pathlib import Path
import json
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.execution import prepare
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.session import session_scope, record_validation, reference
from quant_research.continuity.contracts import require
from workflow import context, WINDOW

root, out, report, ledger = context(Path(__file__).resolve().parents[3])
old_path = out/'representative-v2/representative.json'
old = read_json(old_path)
row = old['account_refs'][0]
new_root = out/'representative-v3'
new_cache = RunStore(new_root/'accounts')
new_cache.copy_account_from(RunStore(row['root']), row['account_id'], row['identity'])
write_json(new_root/'previous-validation-ref.json', reference(old_path))
state = ledger.status()['state']; mandate = ledger.mandate(state)
request = {'mandate':mandate,'lane':'trend_following','execution':mandate['execution'],
           'constraints':mandate['constraints'],'window':WINDOW}
with session_scope(ledger):
    prepared = prepare(mandate['benchmarks']['deployed'], request, root)
    receipt = validate_delivery(lambda: prepared, root=new_root,
        reference_root=out/'representative-reference',
        reference_account={'account_id':row['account_id'],'identity':row['identity']},
        cost=1., delay=1, store=ledger.store, bindings=old['bindings'])
    refreshed = read_json(Path(receipt['path']))
    require(refreshed['account_refs'][0]['reused'] and refreshed['account_refs'][0]['cache_origin']=='run',
            'representative account was unexpectedly recomputed')
    require(refreshed['account_refs'][0]['account_id']==row['account_id'], 'representative account changed')
    record_validation(ledger, receipt)
    write_json(new_root/'refresh-summary.json', {'previous_ref':reference(old_path), 'new_ref':receipt,
        'reused_account_id':row['account_id'], 'old_manifest_sha256':row['manifest_sha256'],
        'new_manifest_sha256':refreshed['account_refs'][0]['manifest_sha256'],
        'new_accounts_computed':0, 'runtime_refresh_only':True})
print(json.dumps({'new_ref':receipt,'new_accounts_computed':0}))
