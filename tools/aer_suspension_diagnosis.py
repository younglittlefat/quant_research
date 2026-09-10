"""Register source clarification before repairing a suspended holding valuation."""
from pathlib import Path
import json,subprocess,time
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-suspension-source-v1'
def ref(p):return {'path':str(p.resolve()),'sha256':file_hash(p)}
def main():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=l.status()['state'];trial='AER-SUSPENSION-SOURCE-18';prior='AER-LIQUIDITY-RISK-17'
    assert s['trials'][prior]['status']=='blocked' and not OUT.exists() and trial not in s['trials']
    partial=ROOT/'artifacts/aer-funding_liquidity-development-v1'
    write_json(partial/'failure.json',s['trials'][prior]['outcome']);old_bundle=CentralStore().freeze_tree(partial)
    l.reflect({'trial_id':prior,'observed':'Native account stopped on missing held quote159948.SZ/2023-05-31; no complete information comparison or power result.',
      'explanation':'Raw quote is absent although the source panel carries last valuation. Issuer notices identify a trading suspension; this differs from the501300 missing real-bar case.',
      'failure_boundary':'Incomplete account and source handling, not negative alpha. Full180seconds/32MiB failure reservation retained.',
      'memory_application':'Preserve partial accounts and frozen original code; require explicit suspension evidence and no tradable invented price.',
      'next_action':'Verify both missing dates against issuer notices and current daily endpoint, then separately freeze a common execution/valuation repair.'})
    l.decide({'mode':'focused','direction_id':s['current_direction'],'reason':'Resolve a concrete suspended-holding source failure under the same parent and budget.','next_action':'Bounded issuer verification before any repaired account run.'})
    OUT.mkdir()
    design={'question':'Are159948missing2023-05-31/10-12 real suspensions, and do partial-day reopening dates forbid the frozen09:30 execution?',
      'expected':'Issuer notices plus absent daily rows support suspension; current quotes alone never prove it.',
      'valuation':'Only confirmed suspended dates may carry the immediately prior known closing mark, with zero opening executable volume. Partial-day reopening uses prior close at09:30 and actual close at15:00, also no09:30 fill.',
      'constraints':'Same policy for actual Base, information and controls. No strategy targets, formulas, risk limits or statistical thresholds changed. No general missing-price fill.',
      'budget_note':'32data calls conservatively includes preceding web discovery plus5actual source requests;120compute seconds cover source triage/preparation.'}
    write_json(OUT/'design.json',design)
    l.plan({'trial_id':trial,'direction_id':s['current_direction'],'kind':'diagnostic','window':{'start':'2023-01-01','end':'2023-12-31'},
      'expected':design['expected'],'falsifier':'Issuer/date mismatch, disagreement on raw prices, or any use of a valuation mark as a tradable offer.',
      'resources':{'seconds':300.,'data_calls':32,'storage_bytes':33554432},'diagnostic_question':design['question'],
      'memory_application':design['constraints'],'diagnostic_code_ref':ref(Path(__file__)),'data_refs':[ref(OUT/'design.json'),ref(ROOT/'tools/aer_suspension_sources.py'),old_bundle]})
    token=l.claim(trial,owner='primary-agent',lease_seconds=600)['token'];started=time.perf_counter()
    try:
      p=subprocess.run(['D:/miniconda3/envs/backtesting/python.exe','-X','utf8','-B',str(ROOT/'tools/aer_suspension_sources.py'),str(OUT/'sources')],cwd='D:/git/backtesting',capture_output=True,text=True,encoding='utf8',timeout=120)
      (OUT/'process.log').write_text(p.stdout+'\n'+p.stderr,encoding='utf8');assert p.returncode==0,'source worker failed'
      new=pd.read_parquet(OUT/'sources/fund_daily.parquet');new.trade_date=pd.to_datetime(new.trade_date)
      old=pd.read_parquet(ROOT/'artifacts/snapshots-v3/etf/etf_quotes.parquet');old=old[old.ts_code.eq('159948.SZ') & old.trade_date.between('2023-01-01','2023-12-31')]
      joined=old.merge(new,on='trade_date');mismatch=joined.raw_close.notna()&((joined.raw_close-joined.close_y).abs().gt(1e-9)|(joined.raw_open-joined.open_y).abs().gt(1e-9))
      assert not mismatch.any(),'overlap price revision needs separate source review'
      missing=['2023-05-31','2023-10-12'];assert not new.trade_date.isin(pd.to_datetime(missing)).any()
      result={'status':'suspension_source_verified','provider':read_json(OUT/'sources/receipt.json'),'missing_real_rows':missing,'overlap_price_mismatches':int(mismatch.sum()),
        'candidate_returns':None,'next_action':'Read archived issuer texts, freeze exact full/partial suspension dates and same-policy provider repair; rerun only incomplete development gate.'}
      write_json(OUT/'result.json',result);bundle=CentralStore().freeze_tree(OUT)
      l.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-started+120.,'data_calls':32,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={'observed':'Both missing dates have no vendor daily rows; issuer source PDFs archived and overlapping real prices match.',
          'explanation':'Confirmed suspension permits valuation with a stale mark but never execution; partial reopening is not09:30 opening liquidity.',
          'memory_application':design['constraints'],'next_action':result['next_action']})
      print(json.dumps(result))
    except Exception as exc:l.fail(token,kind='data',reason=type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()
