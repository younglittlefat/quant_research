"""Benchmark a bounded pure date-parser cache against a completed native book."""
from pathlib import Path
from functools import lru_cache
import time,cProfile,pstats,json,sys
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.core.experiment import canonical_hash
from aer_historical_cohorts_continue import pinned_prepare
import quant_research.markets.execution_policy as policy

ROOT=Path(__file__).resolve().parents[1]
def main():
    p=read_json(ROOT/'artifacts/aer-historical-cohorts-recovery-preparation-v1/protocol.json')
    s=next(r for r in p['specs'] if r['item']=='A196-02'); provider=s['providers']['information']
    run=RunStore(ROOT/'artifacts/aer-historical-cohorts-recovery-v1/run'); matches=[]
    for path in (run.root/'accounts').glob('*/manifest.json'):
        m=read_json(path); i=m['identity']
        if i['computation_files']['provider']==canonical_hash(provider) and i['cost']==1 and i['delay']==1 and len(i['decision_dates'])==1222: matches.append(path)
    assert len(matches)==1; aid=matches[0].parent.name
    original,manifest=run.load_account(aid,required=True)
    prepared=pinned_prepare(provider,{'lane':'adaptive_etf_rotation','window':p['full_window'],
        'execution':p['execution'],'constraints':s['parent_constraints']},ROOT)
    installed='--installed' in sys.argv
    profiled='--benchmark' not in sys.argv and not installed
    out=ROOT/('artifacts/aer-historical-cohorts-installed-benchmark-v1' if installed else 'artifacts/aer-historical-cohorts-replay-profile-v1' if profiled else 'artifacts/aer-historical-cohorts-replay-benchmark-v1'); out.mkdir(exist_ok=False)
    old_parse=policy._parse_date
    cached=policy._parse_date_text if installed else lru_cache(maxsize=8192)(old_parse)
    if not installed: policy._parse_date=lambda value:cached(str(value or '').strip())
    try:
        profiler=cProfile.Profile(); started=time.perf_counter()
        if profiled: profiler.enable()
        tables,audit=prepared['adapter'].replay(prepared['targets'],prepared['details'],cost=1.,delay=1,withdrawal=False,account_id=aid)
        if profiled: profiler.disable()
        seconds=time.perf_counter()-started
    finally: policy._parse_date=old_parse
    assert audit['status']=='passed'
    frames={k:v for k,v in tables.items() if isinstance(v,pd.DataFrame)}
    assert set(frames)==set(original)
    for k,frame in frames.items(): pd.testing.assert_frame_equal(frame,original[k],check_exact=True)
    if profiled:
        profiler.dump_stats(str(out/'replay.prof'))
        with (out/'replay.txt').open('w',encoding='utf-8') as f: pstats.Stats(profiler,stream=f).sort_stats('cumulative').print_stats(30)
    events=[json.loads(x) for x in (run.root/'events.jsonl').read_text(encoding='utf-8').splitlines()]
    baseline=[x['elapsed_seconds'] for x in events if x.get('account_id')==aid and x.get('stage')=='account_replay_and_audit' and x['phase']=='completed'][0]
    result={'item':'A196-02','account_id':aid,'baseline_replay_audit_seconds':baseline,'optimized_profiled_seconds':seconds,
        'speedup':baseline/seconds,'profiled':profiled,'installed_code':installed,'cache':cached.cache_info()._asdict(),
        'execution_policy_sha256':file_hash(ROOT/'src/quant_research/markets/execution_policy.py'),
        'exact_table_parity':list(frames),'baseline_manifest_sha256':file_hash(matches[0]),
        'scope':'Isolated engineering parity replay, not an additional economic strategy, cohort or selected return.'}
    write_json(out/'result.json',result); print(json.dumps(result),flush=True)

if __name__=='__main__': main()
