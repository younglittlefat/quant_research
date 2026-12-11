"""Recover the original BFI33/34 formula on frozen current sources through T."""
from pathlib import Path
import importlib
import json
import sys
import traceback
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, file_hash

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round7-fire/late-target-recovery'
R6=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
LEGACY=Path('D:/git/backtesting')
NAMES={33:'bank_fire_fire_iter33_cross_cohort_walk_forward_stability_round_core',
       34:'bank_fire_fire_iter34_deployable_alpha_rebuild_or_closeout_round_core'}


def main():
    sys.path.insert(0,str(LEGACY))
    base=pd.read_parquet(R6/'reference-snapshot-v2/fire/base_targets.parquet')
    base['trade_date']=pd.to_datetime(base.formation_date).dt.strftime('%Y%m%d')
    base['sleeve']=np.where(base.ts_code.str.startswith('6'),'bank_stock','etf_or_fund')
    bank=sorted(base[base.sleeve.eq('bank_stock')].ts_code.unique())
    out=[]
    for number,name in NAMES.items():
        folder=OUT/str(number);folder.mkdir(parents=True,exist_ok=True)
        mod=importlib.import_module('scripts.research.bank_fire_cashflow.smoke.'+name)
        original=mod.fetch_frame;queries=[]
        def query(cursor,sql,params=()):
            p=folder/'raw'/f'{len(queries):02}.parquet';p.parent.mkdir(parents=True,exist_ok=True)
            frame=pd.read_parquet(p) if p.exists() else original(cursor,sql,params)
            if not p.exists():frame.to_parquet(p)
            queries.append({'sql':sql,'params':list(params),'rows':len(frame),'path':str(p),'sha256':file_hash(p)})
            write_json(folder/'queries.json',queries)
            return frame.copy()
        mod.fetch_frame=query
        sources=mod.load_candidate_sources('local-defaults',bank,'20181122','20260918')
        for key,frame in sources.items():frame.to_parquet(folder/(key+'.parquet'))
        panels=mod.build_source_panels(sources,pd.DataFrame(),mod.target_wide(base).index,bank)
        pd.DataFrame({k:v for k,v in panels.items() if isinstance(v,pd.Series)}).to_parquet(folder/'panels.parquet')
        candidates=mod.build_candidate_targets(base,panels)
        selected={s.method_id:s for s in mod.METHOD_SPECS if not s.diagnostic_only and not s.negative_control}
        old=next((ROOT/'artifacts/round7-fire/history').glob(f'*iter{number}_*/target_weight_ledger.csv'))
        historic=pd.read_csv(old,dtype={'trade_date':str})
        targets=[];recovery=[]
        for identity,spec in selected.items():
            t=candidates[identity].copy()
            a=historic[historic.method_id.eq(identity)].set_index(['trade_date','ts_code']).target_weight
            b=t[t.trade_date.le('20260605')].set_index(['trade_date','ts_code']).target_weight
            ix=a.index.union(b.index);diff=(a.reindex(ix,fill_value=0)-b.reindex(ix,fill_value=0)).abs()
            recovery.append({'strategy_id':identity,'max_overlap_abs_weight_difference':float(diff.max()),
                'overlap_different_rows_gt_1e_10':int(diff.gt(1e-10).sum()),'original_rows':len(a),
                'signal_last_nonnull':str(panels[spec.source_key].dropna().index.max()) if spec.source_key in panels else None,
                'signal_coverage':mod.source_coverage_for_spec(spec,panels,mod.target_wide(base).index),
                'definition':vars(spec)})
            t['formation_date']=pd.to_datetime(t.trade_date,format='%Y%m%d');t['strategy_id']=identity
            targets.append(t[['strategy_id','formation_date','ts_code','target_weight']])
        pd.concat(targets,ignore_index=True).to_parquet(folder/'expanded-targets.parquet')
        write_json(folder/'definitions.json',[vars(s) for s in selected.values()])
        write_json(folder/'recovery.json',recovery)
        out.extend(recovery)
        print(number,len(selected),len(pd.concat(targets)),flush=True)
    write_json(OUT/'code-refs.json',[{'path':str(Path(m.__file__)),'sha256':file_hash(m.__file__)}
       for n,m in sorted(sys.modules.items()) if n.startswith('scripts.research.bank_fire_cashflow.smoke.') and getattr(m,'__file__',None)])
    write_json(OUT/'summary.json',out)
    print(json.dumps(out,ensure_ascii=False,default=str),flush=True)


if __name__=='__main__':
    try:main()
    except Exception as exc:
        write_json(OUT/'failure.json',{'type':type(exc).__name__,'reason':str(exc),'traceback':traceback.format_exc()})
        raise
