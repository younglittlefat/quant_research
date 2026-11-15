"""Frozen real-input engineering A/B; no production registration or account reuse.

Each arm is a fresh process. Output roots must be distinct NAS engineering
directories. The baseline is restored from Git, never inferred from timings.
"""
import argparse
from contextlib import contextmanager
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time

import pandas as pd

from quant_research.adapters.storage import RunStore, collection_reuse, file_hash, read_json, write_json
from quant_research.continuity.contracts import verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import trend_deployed
from quant_research.markets import trend_account
from quant_research_signal_runtime.observation import observe_process

BASELINE = '2d8fea1c6'
RESEARCH = Path('//FNOS/backtesting_archive/quant_research/research/research-legacy-top10-trend-20261115')
MANIFEST = Path('//FNOS/backtesting_archive/quant_research/tests/three-lane-native-base-20261113/trend/latest-public/base.json')


def ref(path):
    return {'path':str(path),'sha256':file_hash(path),'bytes':path.stat().st_size}


def freeze(root):
    root.mkdir(parents=True, exist_ok=True)
    assert not (root/'inputs.json').exists(), 'frozen experiment already exists'
    sources = {}
    for name, path in [('components','src/quant_research_signals/trend_components.py'),
                       ('runtime','src/quant_research_signal_runtime/trend_deployed.py')]:
        output = root/('baseline-'+name+'.py')
        output.write_bytes(subprocess.check_output(['git','show',BASELINE+':'+path]))
        sources[name] = ref(output)
    collection = read_json(RESEARCH/'collection.json')
    write_json(root/'inputs.json', {'baseline':BASELINE,'oracle':sources,'manifest':ref(MANIFEST),
        'collection':ref(RESEARCH/'collection.json'), 'account_root':str(RESEARCH/'accounts'),
        'results':{k:v['result_ref'] for k,v in collection['items']['I24-A03'].items()},
        'order':['A','B','B','A','A','B'], 'scenarios':{'normal':[1.,1],'cost':[2.,1],'delay':[1.,2]},
        'scope':'Engineering accounts, including preparation/write/readback/exact audit; no central task mutation.'})


def module(name, source):
    path = verify_ref(source, Path.cwd())
    spec = importlib.util.spec_from_file_location(name,path)
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[name] = loaded
    spec.loader.exec_module(loaded)
    return loaded


def trend(args):
    from quant_research.adapters import placement
    assert Path(trend_deployed.__file__).resolve().is_relative_to(Path.cwd()/'src')
    placement_record = placement.apply()
    frozen = read_json(args.root/'inputs.json')
    manifest = read_json(verify_ref(frozen['manifest'],Path.cwd()))
    config = read_json(verify_ref(manifest['config_ref'],Path.cwd()))
    runtime = trend_deployed
    scanner = None
    if args.arm == 'A':
        runtime = module('quant_research_signal_runtime._ab_runtime',frozen['oracle']['runtime'])
        scanner = module('quant_research_signals._ab_components',frozen['oracle']['components']).scan_component
    selected = args.cohorts.split(',') if args.cohorts else list(frozen['results'])
    assert set(selected) <= set(frozen['results'])
    assert not args.output.exists(), 'each observation must use a new output root'
    args.output.mkdir(parents=True)
    output = RunStore(args.output)
    gold = RunStore(Path(frozen['account_root']))
    paths = [Path(m.__file__) for m in (trend_deployed,trend_account,
        __import__('quant_research_signals.trend_components',fromlist=['x']),
        __import__('quant_research_signals.trend_deployed',fromlist=['x']),
        __import__('quant_research_signals.trend_orders',fromlist=['x']))]
    code = {str(p):file_hash(p) for p in paths}
    rows = []
    with observe_process() as observed, collection_reuse(components=() if args.arm=='A' else ('source','market','signal')) as caches:
        for cohort in selected:
            cell = manifest['cohorts'][cohort]
            sources = cell['references']
            source_runtime = read_json(verify_ref(sources['runtime'],Path.cwd()))
            quotes = pd.read_parquet(verify_ref(sources['quotes'],Path.cwd()))
            quotes = quotes[quotes.source_admitted & quotes.ts_code.isin(manifest['symbols'])].copy()
            quotes.trade_date = pd.to_datetime(quotes.trade_date)
            events = read_json(verify_ref(sources['events'],Path.cwd()))
            events = [e for e in events if e['symbol'] in set(manifest['symbols'])]
            original = read_json(verify_ref(frozen['results'][cohort],Path.cwd()))
            prepared_execution = trend_account.PreparedQuotes(quotes,source_runtime['dates'])
            for variant,(cost,delay) in frozen['scenarios'].items():
                record = original['accounts']['deployed:'+variant]
                assert record['identity']['initial_cash']==100000.
                assert record['identity']['account_window']==cell['window']
                assert (record['identity']['cost'],record['identity']['delay'])==(cost,delay)
                assert all(record['identity']['sources'][k]==sources[k]['sha256']
                           for k in ('quotes','events','calendar','event_proofs'))
                assert record['identity']['sources']['native_deployed_config']==manifest['config_ref']['sha256']
                started = time.perf_counter();cpu = time.process_time()
                market = runtime.prepare_market(quotes,manifest['symbols'])
                def decide(day,portfolio):
                    extra = {'scan_component':scanner} if scanner else {}
                    return runtime.decision(day,portfolio,quotes=market,symbols=manifest['symbols'],config=config,**extra)
                tables,audit = trend_account.replay(quotes,events,source_runtime['dates'],decide,
                    cost=cost,delay=delay,initial_cash=100000.,prepared=prepared_execution)
                replay = time.perf_counter()-started
                identity = {'engineering_inputs':file_hash(args.root/'inputs.json'),'code':code,
                            'arm':args.arm,'cohort':cohort,'variant':variant}
                aid = canonical_hash(identity)
                output.save_account(aid,tables,identity,audit)
                saved,_ = output.load_account(aid,identity,required=True)
                expected,gold_manifest = gold.load_account(record['account_id'],record['identity'],required=True)
                assert file_hash(gold.root/'accounts'/record['account_id']/'manifest.json')==record['manifest_sha256']
                assert set(expected)==set(tables)==set(saved)
                for name in expected:
                    pd.testing.assert_frame_equal(tables[name],expected[name],check_exact=True)
                    pd.testing.assert_frame_equal(saved[name],tables[name],check_exact=True)
                assert audit==gold_manifest['audit']==record['audit'] and audit['status']=='passed'
                row={'cohort':cohort,'variant':variant,'replay_seconds':replay,
                     'wall_seconds':time.perf_counter()-started,'cpu_seconds':time.process_time()-cpu,
                     'tables_exact':len(tables),'audit_exact':True,'account_id':aid}
                rows.append(row);write_json(args.output/'progress.json',rows)
                print(json.dumps(row),flush=True)
        counters={k:{'hits':v.hits,'misses':v.misses,'resident_bytes':v.bytes} for k,v in caches.items()}
    assert observed['peak_process_tree_rss_bytes']<=8*2**30 and not observed['observation_errors']
    assert all(file_hash(p)==code[str(p)] for p in paths), 'source changed during measurement'
    result={'arm':args.arm,'cohorts':selected,'rows':rows,'placement':placement_record,
            'measurement':observed,'cache':counters,'code_files':code,'inputs_ref':ref(args.root/'inputs.json'),
            'central_writes':0,'status':'passed'}
    write_json(args.output/'result.json',result)
    print(json.dumps({'status':'passed','measurement':observed,'cache':counters}),flush=True)


def reviews(args):
    """Same original reviews on real MySQL, enforced read-only, no PUBLIC write.

    A invokes the original five-line single-review path; B the new finite batch.
    Both use the same existing account verifier and current event-chain reader.
    """
    from quant_research.adapters import placement
    from quant_research.continuity import session, delivery
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.session_io import ReadCatalog
    lane={'aer':'adaptive_etf_rotation','emn':'equity_market_neutral','fire':'bank_fire_cashflow',
          'trend':'trend_following'}[args.lane]
    class ReadLedger(MySQLResearchLedger):
        @contextmanager
        def _transaction(self):
            with self.store.connection() as con, con.cursor() as cursor:
                yield cursor
        def _save(self,*a,**kw):
            raise AssertionError('engineering review cannot mutate the production ledger')
    ledger=ReadLedger(lane,workspace=Path.cwd(),store=ReadCatalog())
    def head():
        with ledger._transaction() as cursor:
            cursor.execute(f'SELECT seq,sha256 FROM {ledger.store.prefix}event WHERE stream_key=%s ORDER BY seq DESC LIMIT 1',
                           (ledger.stream_key,))
            return list(cursor.fetchone())
    placed=placement.apply(); before=head()
    request_path=Path(f'//FNOS/backtesting_archive/quant_research/research/research-legacy-top10-{args.lane}-20261115/review-input-final.json')
    request=read_json(request_path)
    assert not args.output.exists()
    args.output.mkdir(parents=True)
    selected=[]
    for i,entry in enumerate(request['reviews']):
        selected.append({k:entry[k] for k in ('comparison_id','analysis','evidence_refs')} |
            {'report_ref':ref(Path(request['report_path'])),'output':str(args.output/f'review-{i}.json')})
    started=time.perf_counter()
    with observe_process() as observed, collection_reuse(components=() if args.arm=='A' else ('source','market','signal')):
        if args.arm=='A':
            results=[]
            for entry in selected:
                body,_,_=session.load_session(ledger)
                spec=session._comparison(body,comparison_id=entry['comparison_id'])
                facts,_,_=delivery.inspect_comparison(spec,body,ledger.status()['state'],ledger.workspace)
                results.append(delivery.build_review(spec,**{k:entry[k] for k in
                    ('report_ref','analysis','evidence_refs','output')},workspace=ledger.workspace,observed=facts))
                del body, facts
                print(json.dumps({'lane':args.lane,'reviews':len(results),'elapsed':time.perf_counter()-started}),flush=True)
        else:
            results=session.economic_reviews(ledger,reviews=selected)
    after=head();assert before==after,'production stream changed during the comparison'
    assert observed['peak_process_tree_rss_bytes']<=8*2**30 and not observed['observation_errors']
    write_json(args.output/'result.json',{'arm':args.arm,'lane':lane,'reviews':results,
        'measurement':observed,'placement':placed,'event_head':before,'input_ref':ref(request_path),
        'source_files':{str(Path(m.__file__)):file_hash(Path(m.__file__)) for m in (session,delivery)},
        'central_writes':0,'status':'passed','scope':'Real read-only MySQL; original stream mutex writes excluded equally in A/B.'})
    print(json.dumps({'status':'passed','lane':args.lane,'measurement':observed}),flush=True)


def kernel(args):
    """Reusable small regression workload: real histories, three fixed parameter sets."""
    import numpy as np
    from quant_research_signals import trend_components
    from quant_research.adapters import placement
    placed=placement.apply();frozen=read_json(args.root/'inputs.json')
    manifest=read_json(verify_ref(frozen['manifest'],Path.cwd()))
    quotes=pd.read_parquet(verify_ref(manifest['cohorts']['continuous']['references']['quotes'],Path.cwd()))
    quotes=quotes[quotes.source_admitted & quotes.ts_code.isin(manifest['symbols'])].copy()
    market=trend_deployed.prepare_market(quotes,manifest['symbols'])
    original=module('quant_research_signals._kernel_oracle',frozen['oracle']['components'])
    inputs=[(f.high.to_numpy(),f.low.to_numpy(),f.close.to_numpy(),p,m)
            for p,m in ((10,3.5),(3,1.),(25,2.)) for f in market.frames.values()]
    expected=[original._supertrend(*row) for row in inputs]
    samples=[]
    for arm in ('A','B','B','A','A','B'):
        function=original._supertrend if arm=='A' else trend_components._supertrend
        start,cpu=time.perf_counter(),time.process_time()
        outputs=[function(*row) for row in inputs]
        row={'arm':arm,'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu}
        for a,b in zip(outputs,expected):np.testing.assert_array_equal(a,b)
        samples.append(row)
    args.output.mkdir(parents=True,exist_ok=False)
    write_json(args.output/'result.json',{'status':'passed','placement':placed,'inputs':len(inputs),
        'parameter_sets':[[10,3.5],[3,1.],[25,2.]],'samples':samples,'exact':True,
        'code_files':{str(Path(trend_components.__file__)):file_hash(Path(trend_components.__file__))},
        'inputs_ref':ref(args.root/'inputs.json'),'scope':'Kernel only; loading and exact comparisons excluded equally.'})
    print(json.dumps(samples),flush=True)


def certify_base(root, output):
    """Materialize a ready-to-freeze Base revision from verified engineering books."""
    from quant_research_signal_runtime.trend_base import native_modules
    frozen=read_json(root/'inputs.json');result=read_json(output/'result.json')
    assert result['status']=='passed' and result['arm']=='B'
    assert all(file_hash(Path(p))==digest for p,digest in result['code_files'].items())
    expected={(c,v) for c in frozen['results'] for v in frozen['scenarios']}
    assert len(result['rows'])==len(expected)==24
    assert {(r['cohort'],r['variant']) for r in result['rows']}==expected
    actual,gold=RunStore(output),RunStore(Path(frozen['account_root']))
    for row in result['rows']:
        saved,manifest=actual.load_account(row['account_id'],required=True)
        old=read_json(verify_ref(frozen['results'][row['cohort']],Path.cwd()))['accounts']['deployed:'+row['variant']]
        before,original=gold.load_account(old['account_id'],old['identity'],required=True)
        assert set(saved)==set(before) and manifest['audit']==original['audit']==old['audit']
        for name in before:pd.testing.assert_frame_equal(saved[name],before[name],check_exact=True)
    base=read_json(verify_ref(frozen['manifest'],Path.cwd()))
    code={name:file_hash(Path(m.__file__)) for name,m in native_modules().items()}
    value={'status':'passed','code_files':code,'config_sha256':base['config_ref']['sha256'],
           'symbols':base['symbols'],'inputs_ref':ref(root/'inputs.json'),'accounts':result['rows'],
           'scope':'Eight frozen cohorts x three scenarios, all tables and audits exact against prior real accounts.'}
    store=RunStore(output)
    store.freeze('base-validation.json',value)
    store.freeze('base.json',{**base,'code_files':code,'validation_ref':ref(output/'base-validation.json')})
    from quant_research_signal_runtime import trend_base, trend_provider
    original_provider=read_json(Path('//FNOS/backtesting_archive/quant_research/research/legacy-top10-migration-20261115/trend/current-engineering-providers.json'))
    packet_ref=original_provider['providers']['continuous']['base']['config']['packet_ref']
    packet=read_json(verify_ref(packet_ref,Path.cwd()))
    prepared=[]
    with observe_process() as observed:
        for cohort in frozen['results']:
            definition=packet['cohorts'][cohort]['roles']['candidate']['definition']
            binding=trend_base.resolve({'schema':'trend_deployed_base_v1','manifest_ref':ref(output/'base.json')},
                definition,base['cohorts'][cohort]['window'],Path.cwd())
            item=trend_base.prepare(binding,packet['scope'],Path.cwd(),account_type=trend_provider.SignalTrend)
            item['adapter'].preflight(item['targets'],item['details'])
            prepared.append({'cohort':cohort,'sessions':len(item['sessions']),'status':'passed'})
    write_json(output/'base-preflight.json',{'status':'passed','rows':prepared,'packet_ref':packet_ref,
        'base_ref':ref(output/'base.json'),'measurement':observed,'accounts_computed':0,'central_writes':0,
        'scope':'Existing Base resolve/prepare/preflight; complete provider freeze/release belongs to the next authorized research.'})
    print(json.dumps({'validated_base_ref':ref(output/'base.json'),'accounts_verified':len(expected)}),flush=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    p.add_argument('--freeze',action='store_true');p.add_argument('--arm',choices=['A','B'])
    p.add_argument('--cohorts');p.add_argument('--output',type=Path)
    p.add_argument('--lane',choices=['aer','emn','fire','trend'])
    p.add_argument('--kernel',action='store_true')
    p.add_argument('--certify-base',action='store_true')
    a=p.parse_args()
    from quant_research.core.nas_paths import resolved_nas_unc
    assert resolved_nas_unc(a.root) is not None
    if a.freeze:freeze(a.root)
    else:
        assert (a.arm or a.kernel or a.certify_base) and a.output and resolved_nas_unc(a.output) is not None and a.output.resolve().is_relative_to(a.root.resolve())
        try:
            if a.certify_base:certify_base(a.root,a.output)
            else:(kernel if a.kernel else reviews if a.lane else trend)(a)
        except BaseException as error:
            if a.output.is_dir():
                write_json(a.output/'failure.json',{'status':'failed','error_type':type(error).__name__,
                           'reason':str(error),'arm':a.arm,'lane':a.lane,'cohorts':a.cohorts})
            raise


if __name__=='__main__':main()
