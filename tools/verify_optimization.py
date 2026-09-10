"""0.4 acceptance: current wheel, unchanged decisions, real source scopes and old numerics."""
import argparse
from pathlib import Path
import sys
import time
import zipfile


def main():
    p=argparse.ArgumentParser();p.add_argument('--evidence-root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--dependencies',type=Path,default=Path(__file__).resolve().parents[1]/'.venv/Lib/site-packages')
    p.add_argument('--output',type=Path,required=True);p.add_argument('--fsta-only',action='store_true');args=p.parse_args()
    if not sys.flags.no_site:raise RuntimeError('Run with python -S to exclude the editable package')
    root=args.evidence_root.resolve();wheel=root/'dist/quant_research-0.4.0-py3-none-any.whl'
    package=args.output.parent/'isolated-package'
    if package.exists():raise RuntimeError('Use a fresh verification directory')
    package.mkdir(parents=True)
    with zipfile.ZipFile(wheel) as archive:archive.extractall(package)
    sys.path.insert(0,str(args.dependencies.resolve()));sys.path.insert(0,str(package.resolve()))
    import pandas as pd
    import numpy as np
    import quant_research
    from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
    from quant_research.adapters.source_change import projection
    from quant_research.adapters.learning import LearningJournal
    from quant_research.core.knowledge import search_memory
    from quant_research.core.audit import audit_cash_account
    from quant_research.lanes.adapters import Context,REGISTRY
    from quant_research.markets import cash_account
    from quant_research.markets.book import TargetPolicy
    from quant_research.runner import frame_identity
    assert quant_research.__version__=='0.4.0'
    memory=read_json(package/'quant_research/data/research_memory.json')
    with zipfile.ZipFile(root/'dist/quant_research-0.3.0-py3-none-any.whl') as archive:
        import json
        prior=json.loads(archive.read('quant_research/data/research_memory.json'))
    assert memory['decisions']==prior['decisions'] and len(memory['decisions'])==75
    assert memory['source_sha256']==file_hash(root/'reports/latest.json')
    for name,digest in memory['decision_sources'].items():assert file_hash(root/name)==digest
    related=search_memory(memory,query='receivables_quality',limit=10)
    assert {r['lane'] for r in related}=={'bank_fire_cashflow','equity_market_neutral'}
    checks=[]
    if not args.fsta_only:
        context=Context(root/'artifacts/snapshots-v3')
        store=RunStore(root/'artifacts/runs/initial-v2/_accounts')
        for lane,item in [('adaptive_etf_rotation','A196-12'),('trend_following','T42-05'),('bank_fire_cashflow','F40-04'),('equity_market_neutral','E53-04')]:
            adapter=REGISTRY[lane](lane,context);key=adapter.keys[int(item.split('-')[1])-1]
            scope,dates=projection(adapter,key)
            result=read_json(root/'artifacts/runs/initial-v2'/lane/'items'/item/'result.json');ref=result['accounts']['candidate']
            target,details=adapter.targets(key,1)
            assert frame_identity(target)==ref['identity']['targets']
            if adapter.is_fire:
                # Historical invalid allocation is only a numeric regression, never readmitted.
                tables=cash_account.replay(adapter.market,TargetPolicy(target,slot_limit=14),initial_cash=50000,start='2022-01-04',end='2025-12-31',cost_multiple=1.,withdrawal=False,delay=1)
                audit_cash_account(tables,initial_cash=50000)
                tables.update(frozen_targets=target,formation_receipt=details['receipt'])
            else:tables,_=adapter.replay(target,details,cost=1.,delay=1,withdrawal=False,account_id=ref['account_id'])
            before,_=store.load_account(ref['account_id'],ref['identity'],required=True)
            max_difference=0.
            for name,frame in before.items():
                actual=tables[name]
                sort=[c for c in ['trade_date','formation_date','formation','ts_code','event_id','phase','acquired'] if c in actual]
                if sort:
                    actual=actual.sort_values(sort,kind='stable').reset_index(drop=True)
                    frame=frame.sort_values(sort,kind='stable').reset_index(drop=True)
                # The pre-existing native compatibility contract allows 1e-8 CNY;
                # cash-market set iteration can change final floating summation bits.
                pd.testing.assert_frame_equal(actual,frame,check_exact=False,atol=1e-8,rtol=1e-12)
                for column in actual.select_dtypes(include='number'):
                    diff=np.abs(actual[column].to_numpy(float)-frame[column].to_numpy(float))
                    finite=diff[np.isfinite(diff)]
                    if len(finite):max_difference=max(max_difference,float(finite.max()))
            checks.append({'item':item,'tables':len(before),'exact':max_difference==0,'maximum_numeric_difference':max_difference,
                'absolute_tolerance':1e-8,'relative_tolerance':1e-12,'projection':scope,'historical_only':True})
            print(item,'native compatibility; max difference',max_difference,flush=True)
    lane='financial_sector_tactical_allocation'
    adapter=REGISTRY[lane](lane,Context(root/'artifacts/snapshots-fsta-v4',initial_cash=100000000))
    scope,dates=projection(adapter,'residual_variance')
    store=RunStore(root/'artifacts/runs/fsta-round02/_accounts')
    result=read_json(root/'artifacts/runs/fsta-round02'/lane/'items/FSTA02-06/result.json')
    for role,direction in [('candidate',1),('control',0)]:
        ref=result['accounts'][role];target,details=adapter.targets('residual_variance',direction)
        actual,_=adapter.replay(target,details,cost=1.,delay=1,withdrawal=False,account_id=ref['account_id'])
        expected,_=store.load_account(ref['account_id'],ref['identity'],required=True)
        for name,frame in actual.items():pd.testing.assert_frame_equal(frame,expected[name],check_exact=True)
        checks.append({'item':'FSTA02-06','role':role,'tables':len(actual),'exact':True,'projection':scope})
        print('FSTA02-06',role,'isolated wheel exact',flush=True)
    import pytest
    tests=pytest.main([str(root/'tests'),'-q','-p','no:cacheprovider','--basetemp',str(args.output.parent/'test-temp')])
    assert tests==0
    assert all(Path(m.__file__).is_relative_to(package.resolve()) for n,m in sys.modules.items() if n.startswith('quant_research') and getattr(m,'__file__',None))
    learning=LearningJournal(root/'reports/optimization-v1/learning',evidence_root=root).status()
    write_json(args.output,{'status':'passed','version':quant_research.__version__,'wheel_sha256':file_hash(wheel),
        'unchanged_published_decisions':75,'knowledge_annotations':len(memory['knowledge']),'checks':checks,
        'site_disabled':True,'package_path':str(package),'pytest_exit':tests,'learning':learning,
        'scope':'same-host isolated wheel, explicit local dependency directory; no offline or off-machine claim'})


if __name__=='__main__':main()
