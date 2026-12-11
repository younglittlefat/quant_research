"""Read-only Root receipt/metric acceptance and explicit C window projection."""
import json
from pathlib import Path
import time

from ops.backtest_service.service_client import ServiceClient
from ops.backtest_service.admit_research_orders import store_for
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_observatory.app import DashboardService
from quant_research.core.evaluation import metrics

ROOT = Path(__file__).resolve().parents[3]
RESTORE = Path('D:/quant-engineering/blind-oracle-r108-20261211/delivery/root-o1-restored')
VALID = RESTORE / 'validation'
OUT = Path('D:/quant-engineering/blind-oracle-r108-20261211/root-acceptance')
OUT.mkdir(exist_ok=True)


def load(path):
    return json.loads(path.read_bytes())


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def main():
    start = time.monotonic()
    projection = load(VALID / 'website-projection.json')
    documents = [load(p) for p in VALID.glob('*review*.json')]
    refs = {}
    for value in walk([projection, *documents]):
        if value.get('run_id') is not None and value.get('artifact_sha256') is not None:
            assert value['run_id'] not in refs or refs[value['run_id']] == value['artifact_sha256']
            refs[value['run_id']] = value['artifact_sha256']
    receipt_path = OUT / 'verified-receipts.json'
    receipts = load(receipt_path) if receipt_path.exists() else {}
    with ServiceClient() as client:
        store = store_for(client.settings)
        for run, artifact in refs.items():
            if run in receipts:
                assert receipts[run]['artifact']['sha256'] == artifact
                continue
            job = client.status(run)
            receipt = client.verify(run, job['trial_id'], job['definition_sha256'], tables=True)
            assert receipt['artifact']['sha256'] == artifact
            assert receipt['formation_authenticated'] and receipt['scope'] == 'engineering'
            assert receipt['verified_accounts'] == len(receipt['accounts'])
            receipts[run] = receipt
        receipt_path.write_text(json.dumps(receipts), encoding='utf8')

        def account_ref(run, role, scenario='normal'):
            receipt = receipts.get(run)
            if receipt is None:
                job = client.status(run)
                receipt = client.verify(run, job['trial_id'], job['definition_sha256'], tables=True)
                receipts[run] = receipt
            account, = [a for a in receipt['accounts'] if a['role'] == role and a['scenario'] == scenario]
            return dict(run_id=run, artifact_sha256=receipt['artifact']['sha256'],
                        scope=receipt['scope'], formation_authenticated=receipt['formation_authenticated'],
                        **{k: account[k] for k in ('role', 'scenario', 'cohort', 'computation_id', 'tables')})

        index = load(Path('D:/quant-engineering/blind-oracle-r108-20261211/combination/root-v1-final-delivery-restored/v1/account-index.json'))
        for item in projection['finalists']:
            if item['batch_id'] != 'r108c-factorial':
                continue
            windows = []
            selected = {}
            for role, stream in [('candidate', item['trial_id']), ('base', 'broad_liquid_20'), ('parent', 'P00')]:
                cell, = [a for a in index['accounts'] if a['stream'] == stream and a['scenario'] == 'normal']
                selected[role] = account_ref(cell['run_id'], cell['role'])
            windows.append(dict(id='v1-' + item['trial_id'], vault='V1', diagnostic=False,
                                start='2018-01-02', end='2024-12-31', sessions=1699, account_refs=selected))
            for name, vault in [('early', 'V3-Early'), ('recent', 'V3-Recent')]:
                review = load(VALID / f'c-{name}-review.json')
                row, = [r for r in review['candidates'] if r['candidate_id'] == item['trial_id']]
                selected = {key: row['accounts'][role]['normal']['ref']
                            for key, role in [('candidate', 'candidate'), ('base', 'base'), ('parent', 'P00')]}
                windows.append(dict(id=name + '-' + item['trial_id'], vault=vault, diagnostic=True,
                                    **review['window'], account_refs=selected))
            for window in windows:
                ref = window['account_refs']['candidate']
                window.update(status='done', receipt=ref['run_id'] + '/' + ref['artifact_sha256'])
            item['windows'] = windows
        raw = (json.dumps(projection, ensure_ascii=False, indent=2) + '\n').encode()
        projected_ref = archive_approved_bytes(store, raw)
        assert store.resolve(projected_ref['sha256']).read_bytes() == raw
        sidecar = ROOT / 'reports/blind-oracle-r108-20261211/validation/website-projection-ref.json'
        sidecar.write_text(json.dumps(projected_ref, indent=2) + '\n', encoding='utf8')
        receipt_path.write_text(json.dumps(receipts), encoding='utf8')

    service = DashboardService(workspace=ROOT, refresh_seconds=0)
    br = service.blind_research
    results = []
    for item in projection['finalists']:
        curves = br.curves(item['batch_id'], item['trial_id'])
        assert not curves['locked']
        for window in curves['windows']:
            assert 'error' not in window and 'strategy' in window['series'], (item['trial_id'], window['vault'], window.get('error'))
            if window['vault'] in ('V1', 'Continuous') or item['batch_id'] == 'r108c-factorial':
                assert 'liquidity_base' in window['series'], (item['trial_id'], window['vault'])
        assert {'V1', 'V3-Early', 'V3-Recent', 'Continuous'} <= {w['vault'] for w in curves['windows']}
        n = curves['nomination']
        for scenario in n['scenarios']:
            side = scenario['candidate']
            ref, = [r for r in n['account_refs'] if r['run_id'] == side['receipt']['run_id']
                    and r['role'] == side['account_role'] and r['scenario'] == scenario['id']]
            frame = br._review_account(ref)
            actual = metrics(frame.daily_return)
            assert len(frame) == 1679
            for k in ('annual_return', 'max_drawdown', 'total_return', 'sharpe'):
                assert abs(actual[k] - side['metrics'][k]) < 1e-9, (item['trial_id'], k)
        results.append(dict(batch=item['batch_id'], id=item['trial_id'], kind=item['kind'],
                            windows=[w['vault'] for w in curves['windows']],
                            normal=n['scenarios'][0]['metrics']))
    result = dict(projection_ref=projected_ref, verified_runs=len(receipts),
                  verified_accounts=sum(r['verified_accounts'] for r in receipts.values()),
                  table_refs=sum(len(a['tables']) for r in receipts.values() for a in r['accounts']),
                  elapsed_seconds=time.monotonic()-start, candidates=results)
    (OUT / 'summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({k:v for k,v in result.items() if k != 'candidates'}))


if __name__ == '__main__':
    main()
