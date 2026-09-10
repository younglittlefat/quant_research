"""Rebuild only source-affected prefixes; preserve the actually observed Base."""
from pathlib import Path
import json,shutil,subprocess,time
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'artifacts/aer-repaired-input-v1'
OLD=ROOT/'artifacts/aer-full-prefix-v1'
CAP=ROOT/'artifacts/aer-continuous-v1/AER-BASE-RECOVERY-05/current-deployment'
def ref(p):return {'path':str(p.resolve()),'sha256':file_hash(p)}
def main():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=l.status()['state'];trial='AER-SOURCE-REPLAY-13'
    assert s['lease'] is None and trial not in s['trials'] and not OUT.exists()
    source=ROOT/'artifacts/aer-broad-search-v1';gap=read_json(source/'result.json')['consumption_gap']
    assert gap['missing_bars']==109 and gap['changed_overlap_rows']==0
    OUT.mkdir();shutil.copytree(CAP,OUT/'capture')
    path=OUT/'capture/fetch_daily_3.parquet';old=pd.read_parquet(path);missing=pd.read_parquet(source/'missing-real-bars.parquet')
    new=pd.DataFrame({'trade_date':pd.to_datetime(missing.trade_date),'open_price':missing.open,'close_price':missing.close,
        'adj_factor':float('nan'),'adj_factor_available':False,'exec_open':missing.open,'signal_close':missing.close})
    frame=pd.concat([old,new],ignore_index=True).sort_values('trade_date').reset_index(drop=True);frame.attrs=dict(old.attrs)
    assert not frame.trade_date.duplicated().any() and set(frame.columns)==set(old.columns)
    pd.testing.assert_frame_equal(old.reset_index(drop=True),frame[frame.trade_date.isin(old.trade_date)].reset_index(drop=True))
    frame.to_parquet(path,index=False)
    calls=read_json(OUT/'capture/read_calls.json');next(r for r in calls if r['code']=='501300.SH')['rows']=len(frame);write_json(OUT/'capture/read_calls.json',calls)
    dates=read_json(OLD/'dates.json')['dates'];first=str(new.trade_date.min().date());changed=[d for d in dates if d>=first];reused=[d for d in dates if d<first]
    write_json(OUT/'dates.json',{'dates':changed,'first_changed_input':first})
    design={'source_repair':gap,'reused_dates':len(reused),'recomputed_dates':len(changed),
        'reuse_proof':'Every original row equals its patched counterpart; added rows begin2025-01-06, so physical prefixes before that date are identical. Reuse original immutable decisions with explicit parent bundle.',
        'interpretation':'Supplementary repaired-input replay of unchanged current code. Original observed deployment input, Base and all returns remain preserved; never call the patched input current production state.',
        'frozen_execution':'same snapshot-v3, official calendar,50000cash,whole lots,5/20bps,T+1/T+2; no candidate and no alpha claim',
        'comparison_requirement':'Any future candidate must beat the exact original deployment comparator and survive repaired-input comparison; do not pick the weaker reference.'}
    write_json(OUT/'design.json',design)
    l.plan({'trial_id':trial,'direction_id':s['current_direction'],'kind':'diagnostic','window':{'start':first,'end':dates[-1]},
        'expected':'The109real missing501300bars repair the global price clock and may alter later ridge histories; direction and magnitude of return changes are not selected.',
        'falsifier':'Original rows change, early reuse lacks identical prefixes, patched source exceedsas-of, or original production/capture is overwritten.',
        'resources':{'seconds':1900.,'data_calls':0,'storage_bytes':100663296},
        'memory_application':'Source repair only; preserves current observed Base as primary and adds a stricter robustness comparison. It does not reopen any closed alpha formula.',
        'diagnostic_question':'What is the current algorithm path with only independently retrieved missing real input bars supplied?',
        'diagnostic_code_ref':ref(Path(__file__)),'data_refs':[ref(OUT/'design.json'),ref(path),ref(source/'artifact_bundle.json'),ref(OLD/'artifact_bundle.json'),ref(ROOT/'tools/aer_replay_daily_prefix.py')]})
    token=l.claim(trial,owner='primary-agent',lease_seconds=600)['token'];started=heartbeat=time.perf_counter()
    try:
        with (OUT/'worker.log').open('x',encoding='utf-8') as log:
            worker=subprocess.Popen(['D:/miniconda3/envs/backtesting/python.exe','-X','utf8','-B',str(ROOT/'tools/aer_replay_daily_prefix.py'),
                '--capture',str(OUT/'capture'),'--environment',str(ROOT/'artifacts/aer-continuous-v1/legacy-environment-observed.json'),
                '--dates',str(OUT/'dates.json'),'--out',str(OUT/'computed'),'--max-seconds','1800'],cwd='D:/git/backtesting',stdout=log,stderr=subprocess.STDOUT)
            while worker.poll() is None:
                time.sleep(2)
                if time.perf_counter()-heartbeat>180:
                    l.heartbeat(token,lease_seconds=600);heartbeat=time.perf_counter();print(json.dumps({'running_seconds':heartbeat-started}),flush=True)
                if time.perf_counter()-started>1870:
                    worker.terminate();worker.wait(timeout=20);raise RuntimeError('bounded source replay deadline reached')
        assert worker.returncode==0
        receipt=read_json(OUT/'computed/receipt.json');assert not receipt['failures'] and receipt['completed_dates']==len(changed)
        old_rows=[json.loads(line) for line in (OLD/'prefix/decisions.jsonl').read_text(encoding='utf-8').splitlines()]
        new_rows=[json.loads(line) for line in (OUT/'computed/decisions.jsonl').read_text(encoding='utf-8').splitlines()]
        combined=[r for r in old_rows if r['as_of_date']<first]+new_rows;assert len(combined)==len(dates)
        (OUT/'decisions.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in combined),encoding='utf-8')
        oldmap={r['as_of_date']:r for r in old_rows};diffs=[]
        for row in new_rows:
            day=row['as_of_date'];a=oldmap[day]['decision'];b=row['decision'];codes=set(a['target_weights'])|set(b['target_weights'])
            diffs.append({'date':day,'target_l1':sum(abs(a['target_weights'].get(c,0)-b['target_weights'].get(c,0)) for c in codes),
                'old_basis':a['metadata']['latest_decision_basis_date'],'new_basis':b['metadata']['latest_decision_basis_date'],
                'old_score':a['metadata']['model_score'],'new_score':b['metadata']['model_score']})
        write_json(OUT/'decision-differences.json',diffs)
        result={'complete':True,'worker':{**receipt,'completed_dates':len(combined),'computed_dates':len(changed),'reused_dates':len(reused),'requested_dates':len(dates)},
            'original_base_preserved':True,'production_changed':False,'target_changed_dates':sum(r['target_l1']>1e-12 for r in diffs),
            'data_calls':0,'alpha_research_round_advanced':False,'parent_bundle':ref(OLD/'artifact_bundle.json'),
            'evidence_class':'unchanged current rule on explicitly repaired retrospective input, supplementary comparator; not historical live data',
            'next_action':'Native same-condition repaired-input account audit and exact attribution against original Base before further candidate research.'}
        write_json(OUT/'result.json',result);bundle=CentralStore().freeze_tree(OUT)
        l.finish(token,outcome={'finding':read_json(OUT/'result.json'),'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f'{len(changed)} prefixes recomputed,{len(reused)} exact input-prefix reuses; changed target dates={result["target_changed_dates"]}.',
                'explanation':'Adding only real missing input bars separates source truncation from unchanged model logic. Current production data not overwritten.',
                'memory_application':'Preserve original Base, current-vintage limitations, old research boundaries and budget.',
                'next_action':result['next_action']})
        print(json.dumps(result),flush=True)
    except Exception as exc:
        l.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()
