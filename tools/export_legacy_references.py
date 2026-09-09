"""Explicit read-only legacy bridge for migration parity and deployed references."""
from pathlib import Path
import json,hashlib,time
import pandas as pd
from scripts.research.adaptive_etf_rotation import broad194_run as aer
from scripts.research.bank_fire_cashflow import fire_iter39_market as fm,fire_iter39_account as fa
from common.mysql_manager import MySQLManager
from common.research_mysql_profile import apply_research_mysql_profile
from common.research_artifact_repository import ResearchArtifactRepository
from common.research_artifact_reader import ResearchArtifactReader

root=Path(__file__).resolve().parents[1];out=root/'artifacts/legacy/references';out.mkdir(parents=True,exist_ok=True)
manifest={'source':'old process native replay, no production changes','accounts':{},'code_files':{}}
for module in [aer,fm,fa]:
    p=Path(module.__file__);manifest['code_files'][str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,tables):
    dest=out/name;dest.mkdir(exist_ok=True);entries={}
    for key,f in tables.items():
        if not isinstance(f,pd.DataFrame):continue
        f=f.copy()
        if 'split_ratio' in f:f['split_ratio']=f.split_ratio.astype('string')
        p=dest/(key+'.parquet');f.to_parquet(p,index=False)
        entries[key]={'file':str(p.relative_to(out)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'rows':len(f)}
    manifest['accounts'][name]=entries
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(name,'reference saved',flush=True)
t,q,div,splits,events,lag,post=aer.inputs('BASE')
for cost in [5,20]:
    r=aer.replay_account(t,q,dividends=div,split_events=splits,target_event_dates=events,item_id='BASE',cost_bps=cost,dividend_share_actions=post,execution_lag=lag)
    save('aer_base_cost'+str(cost),r)
fm.save=lambda name,value:(out/('old_constructor_'+name)).write_text(json.dumps(value,default=str),encoding='utf-8')
market=fm.Market()
for start,label in [('20190102','full'),('20220104','study')]:
    for withdrawal in [False,True]:
        name=f'fire_base_{label}_'+('withdrawal' if withdrawal else 'investment')
        r=fa.replay(market,fm.Policy(market,fm.BASE),start=start,end='20251231',withdrawal=withdrawal)
        save(name,r)
apply_research_mysql_profile('local-defaults');repo=ResearchArtifactRepository(MySQLManager(initialize_schema=False));reader=ResearchArtifactReader(repo)
run='20260909_deployment_base_cohorts_v2'
for name in ['base_contract','code_identity','cohort_review']:
    value=reader.read_json(run,'artifact_paths/'+name)
    (out/('trend_v2_'+name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
for name in ['continuous_daily_account','continuous_targets','continuous_fills','cohort_metrics']:
    value=reader.read_table(run,'artifact_paths/'+name)
    save('trend_v2_'+name,{name:value})
