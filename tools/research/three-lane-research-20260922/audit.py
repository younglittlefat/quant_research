"""Parent acceptance including honestly retained partial and unexecuted attempts."""
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json, json_value
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT/'reports/three-lane-research-20260922/receipts'


def audit(lane, run_id):
    store = CentralStore()
    body, revision = store.get('research_session', lane+'/'+run_id)
    assert body['status'] == 'completed' and body['scope'] == 'research'
    closeout = read_json(store.resolve(body['closeout_ref']['sha256']))
    assert closeout['task_status'] == 'completed' and closeout['run_id'] == run_id
    assert store.get('operational_review', lane+'/'+run_id)[1] == closeout['publication_revision']
    frozen = read_json(store.resolve(closeout['result_ref']['sha256']))
    assert frozen['run_id'] == run_id and frozen['lane'] == lane
    progress = frozen['delivery_progress']
    assert progress['ready'] and progress['N'] >= 5 and progress['M'] == progress['R'] > 0
    results = {r['comparison_id']: r for r in progress['candidates']}
    refs, rows = [], []
    for spec in body['comparisons']:
        status = results[spec['comparison_id']]
        assert not status['backtested'] or status['economic_review']
        row = {'candidate_id': spec['candidate_id'], 'name': spec['name'],
               'comparison_id': spec['comparison_id'], 'window': spec['window'],
               'initial_cash': spec['initial_cash'], 'backtested': status['backtested'],
               'comparable': status['comparable'], 'economic_review': status['economic_review'],
               'missing_roles': status['missing_roles'], 'roles': {}}
        pair_key = ('base:'+spec['candidate_role'] if spec.get('kind') == 'campaign'
                    else spec['base_role']+':normal')
        candidate_role, base_role = spec['pairs'][pair_key]
        # Complete candidates: normal pair. Failed/cancelled attempts: all
        # actually present accounts, preserving absence rather than inventing it.
        roles = list(dict.fromkeys([candidate_role, base_role])) if status['comparable'] else list(spec['accounts'])
        for role in roles:
            account = spec['accounts'][role]
            original = Path(spec['account_root'])/'accounts'/account['account_id']/'manifest.json'
            if not original.exists():
                assert not status['comparable'] and role in status['missing_roles']
                continue
            manifest = read_json(original)
            assert manifest['identity'] == account['identity']
            assert canonical_hash(manifest['identity']) == account['account_id']
            assert manifest['audit']['status'] == 'passed'
            manifest_ref = reference(original)
            refs.append(manifest_ref)
            for table in manifest['tables'].values():
                path = original.parent/table['file']
                assert file_hash(path) == table['sha256']
                refs.append({'path': str(path), 'sha256': table['sha256']})
            daily = pd.read_parquet(original.parent/manifest['tables']['daily_equity']['file'])
            row['roles'][role] = {'manifest_ref': manifest_ref,
                                 'metrics': json_value(metrics(daily.daily_return))}
        if candidate_role in row['roles'] and base_role in row['roles']:
            candidate = row['roles'][candidate_role]['metrics']
            base = row['roles'][base_role]['metrics']
            assert candidate['sessions'] == base['sessions']
            row['delta_vs_base_pp'] = {
                'annual_return': 100*(candidate['annual_return']-base['annual_return']),
                'annual_volatility': 100*(candidate['annual_volatility']-base['annual_volatility']),
                'drawdown_magnitude': 100*(abs(candidate['max_drawdown'])-abs(base['max_drawdown']))}
        rows.append(row)
    store.resolve_many(r['sha256'] for r in refs)
    out = {'lane': lane, 'run_id': run_id, 'session_revision': revision,
           'closeout_ref': body['closeout_ref'], 'closeout_result_ref': closeout['result_ref'],
           'N': progress['N'], 'M': progress['M'], 'R': progress['R'],
           'ready': progress['ready'], 'reference_matrix': progress['reference_matrix'],
           'reference_inheritance': body.get('reference_inheritance'),
           'storage_measurements': closeout.get('storage_measurements'),
           'evidence_archive': closeout.get('evidence_archive'),
           'normal_account_comparisons': rows, 'checked_refs': refs,
           'scope': 'Completed normal candidate/Base accounts recomputed; every present account of partial/cancelled attempts checked. Table hashes and NAS checked; full scenario and economic review coverage bound by completed central closeout.'}
    dest = REPORT/(lane+'-acceptance.json')
    assert not dest.exists()
    write_json(dest, out)
    store.archive_evidence([reference(dest)], ROOT)
    ledger = MySQLResearchLedger(lane, workspace=ROOT)
    state = ledger.status()['state']
    assert body['round_key'] == 'task:'+run_id
    assert state['rounds'][body['round_key']] == body['round_number']
    assert not state['lease'] and not any(t['status'] in ('planned','retryable','running') for t in state['trials'].values())
    identities = []
    for comparison in body['comparisons']:
        if comparison.get('trial_id'):
            trial = state['trials'][comparison['trial_id']]
            assert trial['round_key'] == body['round_key']
            assert trial['experiment']['round_number'] == body['round_number']
            identities.append({'candidate': comparison['candidate_id'], 'round_number': trial['experiment']['round_number']})
    for item in body['campaigns']:
        plan = read_json(store.resolve(item['plan_ref']['sha256']))
        assert plan['round_number'] == body['round_number']
        for experiment in plan['experiments']:
            assert experiment['round_number'] == body['round_number']
            identities.append({'candidate': experiment['item_id'], 'round_number': experiment['round_number']})
    assert len({r['candidate'] for r in identities}) >= 5
    assert frozen['round_number'] == body['round_number'] and frozen['round_key'] == body['round_key']
    numbering = REPORT/(lane+'-round-numbering.json')
    assert not numbering.exists()
    write_json(numbering, {'lane': lane, 'run_id': run_id, 'session_revision': revision,
        'round_key': body['round_key'], 'round_number': body['round_number'], 'candidates': identities,
        'next_new_task_round': ledger.handoff(compact=True)['next_round'], 'status': 'passed'})
    store.archive_evidence([reference(numbering)], ROOT)
    print(lane, 'parent acceptance passed', progress['N'], progress['M'], progress['R'], flush=True)
