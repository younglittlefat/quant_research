"""Parent read-only Round8 acceptance of an already closed lane task."""
import argparse
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json, json_value
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash


ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT/'reports/research-efficiency-round8/receipts'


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
    refs = []
    rows = []
    for spec in body['comparisons']:
        row = {'candidate_id': spec['candidate_id'], 'name': spec['name'],
               'comparison_id': spec['comparison_id'], 'window': spec['window'],
               'initial_cash': spec['initial_cash'], 'roles': {}}
        pair_key = ('base:'+spec['candidate_role'] if spec.get('kind') == 'campaign'
                    else spec['base_role']+':normal')
        candidate_role, base_role = spec['pairs'][pair_key]
        for role in dict.fromkeys([candidate_role, base_role]):
            account = spec['accounts'][role]
            original = Path(spec['account_root'])/'accounts'/account['account_id']/'manifest.json'
            # Run while the executor's checkout is still present; retirement
            # is permitted only after these original bytes have been checked.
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
           'scope': 'Original completed closeout verified; every normal candidate/Base account recomputed and table hashes checked against NAS. Other scenario completion bound by original closeout gate.'}
    dest = REPORT/(lane+'-acceptance.json')
    assert not dest.exists(), 'preserve original acceptance receipt'
    write_json(dest, out)
    store.archive_evidence([reference(dest)], ROOT)
    print(lane, run_id, progress['N'], progress['R'], len(rows), 'parent acceptance passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('lane')
    parser.add_argument('run_id')
    args = parser.parse_args()
    audit(args.lane, args.run_id)
