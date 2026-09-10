"""Broad-search triage and a concrete source-gap falsifier; no alpha returns."""
from pathlib import Path
import json,subprocess,time
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-broad-search-v1'
def ref(p):return {'path':str(p.resolve()),'sha256':file_hash(p)}
def main():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=l.status()['state'];m=l.mandate(s)
    assert s['lease'] is None and 'AER-BROAD-SOURCE-12' not in s['trials']
    l.reflect({'trial_id':'AER-A12-INFORMATION-RISK-11','observed':'A12 has28/29effective events but1pp power1.91%/5.01% and80%power MDE18.28pp/5.16pp versusactualBase/no-information. Three development accounts only; full metrics N/A.',
        'explanation':'Exposure/ranking paths remain materially different after common ex-ante scaling. Historical development sample cannot resolve the frozen small improvement; observed activity alone is not power.',
        'failure_boundary':'This exact common-risk information diagnostic is underpowered, not a negative alpha result. Full-history return replay prohibited.',
        'memory_application':'Preserve A196-12 watch and R07/R15 risk/persistence limits; do not tune allocations or lower MDE after results.',
        'next_action':'Broad source and mechanism feasibility; inspect actual Base global-clock staleness before more candidate returns.'})
    l.converge({'direction_id':'a12-information-risk','verdict':'inconclusive','reason':'Development power insufficient under frozen1pp/80% requirements.',
        'failure_boundary':'Current-risk-matched A12 historical sample only; not economic refutation.',
        'reopen_condition':'Independent new qualified observations support original MDE/power; changing weights/windows is not reopening evidence.',
        'next_action':'Broad economic mechanisms and source feasibility without full A12 replay.'})
    l.revise({'mandate':m,'reason':'Freeze the narrowly tested inconclusive direction transition so insufficient evidence can return to broad search without a false negative or budget reset.',
        'authorization_ref':ref(ROOT/'docs/adaptive-etf-cohort-reconstruction.md')})
    d='broad-source-mechanism-feasibility'
    l.direction({'direction_id':d,'mechanism':'Broad ETF allocation and implementation mechanisms: source-clock integrity, persistence net of cost, equivalent-carrier execution, cross-market calendar pricing',
        'difference':'Mechanism triage only, no independent strategy count. Current actual Base input gap is a concrete source repair question, not a new alpha formula.',
        'scope':{'assets':m['constraints']['assets'],'holding_sessions':20,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'History closes the proposed definition, required timing/permission evidence is absent, or provider cannot distinguish a real nontrading interval from a local missing-data gap.',
        'priority_reason':'A12 is underpowered and actual prefix source dispersion reaches84official sessions; source correctness precedes another return claim.',
        'memory_query':'stale','memory_application':'Read iter52 lifecycle failure, iter107 execution rejection, five-round75power stops and iter194/195 scope. No search miss proves novelty.'})
    l.decide({'mode':'focused','direction_id':d,'reason':'Inspect sources and mechanisms after genuine insufficient-evidence convergence.',
        'next_action':'One bounded501300fund_daily query and exact raw consumption-gap comparison; no production writes.'})
    l.plan({'trial_id':'AER-BROAD-SOURCE-12','direction_id':d,'kind':'diagnostic','window':{'start':'2021-07-01','end':'2026-09-10'},
        'expected':'Current frozen501300input lacks84sessions in2025; a bounded authorized provider query distinguishes backfillable daily data from actual no-trade history.',
        'falsifier':'Provider offers no missing dated real bars, or source disagrees without a defensible version/provenance resolution.',
        'resources':{'seconds':240.,'data_calls':2,'storage_bytes':33554432},
        'diagnostic_question':'Which economically different research designs survive source/history feasibility, and is the actual Base input gap repairable?',
        'memory_application':'Broad search files, retrieved original decisions,17passing continuity tests and preparatory queries are conservatively charged120seconds; no confirmation count or budget reset.',
        'diagnostic_code_ref':ref(Path(__file__)),'data_refs':[ref(ROOT/'tools/aer_fetch_source_probe.py'),ref(ROOT/'artifacts/aer-a12-decomposition-v1/artifact_bundle.json')]})
    token=l.claim('AER-BROAD-SOURCE-12',owner='primary-agent',lease_seconds=600)['token'];started=time.perf_counter()
    try:
        p=subprocess.run(['D:/miniconda3/envs/backtesting/python.exe','-X','utf8','-B',str(ROOT/'tools/aer_fetch_source_probe.py'),str(OUT/'provider')],cwd='D:/git/backtesting',capture_output=True,text=True,encoding='utf-8',timeout=60)
        (OUT/'provider-process.log').write_text(p.stdout+'\n'+p.stderr,encoding='utf-8');assert p.returncode==0,'provider worker failed before a durable receipt'
        receipt=read_json(OUT/'provider/receipt.json'); gap={}
        if receipt['status']=='received':
            raw=pd.read_parquet(OUT/'provider/fund_daily.parquet');raw.trade_date=pd.to_datetime(raw.trade_date)
            capture=ROOT/'artifacts/aer-continuous-v1/AER-BASE-RECOVERY-05/current-deployment/fetch_daily_3.parquet'
            old=pd.read_parquet(capture);old.trade_date=pd.to_datetime(old.trade_date)
            missing=raw[~raw.trade_date.isin(old.trade_date)].sort_values('trade_date');missing.to_parquet(OUT/'missing-real-bars.parquet',index=False)
            overlap=old.merge(raw,on='trade_date');changed=overlap[(overlap.exec_open-overlap.open).abs().gt(1e-9)|(overlap.signal_close-overlap.close).abs().gt(1e-9)]
            changed.to_parquet(OUT/'revised-overlap.parquet',index=False)
            gap={'missing_bars':len(missing),'missing_positive_trade_bars':int((missing.vol.gt(0)&missing.open.gt(0)&missing.close.gt(0)).sum()),
                'missing_dates':[str(d.date()) for d in missing.trade_date],'overlap_rows':len(overlap),'changed_overlap_rows':len(changed),
                'old_ref':ref(capture),'new_ref':ref(OUT/'provider/fund_daily.parquet')}
        result={'status':'source_feasibility_diagnostic','provider':receipt,'consumption_gap':gap,
            'candidate_returns':None,'no_new_economic_round':True,'production_changed':False,
            'next_action':'If real missing bars are retrieved, repair only a separately frozen research input projection and requalify actual Base; preserve original capture and numerical differences. Otherwise classify timing evidence insufficiency.'}
        write_json(OUT/'result.json',result);bundle=CentralStore().freeze_tree(OUT)
        l.finish(token,outcome={'finding':read_json(OUT/'result.json'),'evidence_refs':[bundle]},
            usage={'seconds':time.perf_counter()-started+120.,'data_calls':receipt['calls'],'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f'Provider status={receipt["status"]}; consumption gap={gap.get("missing_bars")}; no candidate returns.',
                'explanation':'Global min-price date causes a nontraded model-input instrument to affect the whole decision clock; source availability must be audited before attributing performance.',
                'memory_application':'Original current-vintage Base and all old failed/partial designs remain intact; source repair is not a strategy winner.',
                'next_action':result['next_action']})
        print(json.dumps(result))
    except Exception as exc:
        l.fail(token,kind='data',reason=type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()
