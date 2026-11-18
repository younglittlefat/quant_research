"""Replay the five original candidate associations through the shared account cache."""
import argparse
import time
from collections import Counter
from pathlib import Path

from quant_research import runner
from quant_research.adapters import placement
from quant_research.adapters.storage import RunStore, collection_reuse, read_json, write_json, file_hash
from quant_research.continuity.contracts import verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import trend_base, trend_provider
from quant_research_signal_runtime.observation import observe_process


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--cohort', default='all')
    args = parser.parse_args()
    out = args.output.resolve()
    root = Path.cwd()
    assert out.is_relative_to(Path('//FNOS/backtesting_archive/quant_research/tests/three-lane-performance-20261118').resolve())
    assert not out.exists()
    out.mkdir(parents=True)
    run = 'research-trend-disagreement-20261118'
    session = read_json(root/'artifacts/research-sessions'/run/'session.json')['record']
    assert len(session['comparisons']) == 40
    rows = []
    audited = []
    origins = Counter()
    placed = placement.apply()
    with observe_process() as resources:
        for spec in session['comparisons']:
            start, end = spec['window']['start'], spec['window']['end']
            selected = 'continuous' if start[:4] != end[:4] else 'cash_start_' + start[:4]
            if args.cohort not in ('all', selected):
                continue
            plan = read_json(verify_ref(spec['plan_ref'],root))
            manifest = read_json(verify_ref(plan['delivery_contract']['base_provider']['config']['manifest_ref'],root))
            cohort, = [n for n, w in manifest['windows'].items() if w == spec['window']]
            assert cohort == selected
            item = manifest['items'][spec['item_id']]
            cfg = item['providers'][cohort]['deployed']['config']
            packet = read_json(verify_ref(cfg['packet_ref'],root))
            store = RunStore(out/'books'/spec['item_id']/cohort)
            before = time.perf_counter()
            with collection_reuse():
                binding = trend_base.resolve(packet['deployed_base'], item['definition'], spec['window'],root)
                assert binding == packet['cohorts'][cohort]['base_policy']
                prepared = trend_base.prepare(binding,packet['scope'],root,account_type=trend_provider.SignalTrend)
                assert prepared['source85_route']['experiment_sha256'] == canonical_hash(item['definition'])
                account, targets, details = (prepared[k] for k in ('adapter','targets','details'))
                assert account.preflight(targets,details)['status'] == 'passed'
                for scenario in ('normal','cost','delay'):
                    old = spec['accounts']['deployed:'+scenario]
                    original = old['identity']
                    kwargs = {k:original[k] for k in ('cost','delay','withdrawal')}
                    identity = runner.account_identity(account, targets, details, **kwargs)
                    # Only the economic route address may differ between releases.
                    assert {**identity,'sources':{**identity['sources'],'source85_route':original['sources']['source85_route']}} == original
                    aid = canonical_hash(identity)
                    _, ref = runner.execute_account(account,store,store,aid,identity,targets,details,
                                                     shared_cache=out/'shared',**kwargs)
                    origins[ref['cache_origin']] += 1
                    got = read_json(store.root/'accounts'/aid/'manifest.json')
                    gold = read_json(Path(spec['account_root'])/'accounts'/old['account_id']/'manifest.json')
                    assert got['audit'] == gold['audit'] and got['tables'] == gold['tables']
                    assert len(gold['tables']) == 8
                    audited.append(dict(item=spec['item_id'], cohort=cohort, scenario=scenario,
                                        original=old['account_id'], replay=aid, origin=ref['cache_origin'],
                                        tables=canonical_hash(got['tables']), audit=canonical_hash(got['audit'])))
            rows.append(dict(item=spec['item_id'],cohort=cohort,seconds=time.perf_counter()-before))
            print(rows[-1],flush=True)
    assert len(rows) == (40 if args.cohort == 'all' else 5)
    assert not resources['observation_errors'] and resources['peak_process_tree_rss_bytes']<=8*2**30
    write_json(out/'result.json',dict(rows=rows,accounts=audited,origins=dict(origins),resources=resources,placement=placed,
               source_hash=file_hash(trend_base.__file__),audited_books=3*len(rows)))


if __name__ == '__main__':
    main()
