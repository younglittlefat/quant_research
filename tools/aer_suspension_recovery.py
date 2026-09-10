"""Final bounded source recovery with explicit failure receipts and no fake rows."""
from pathlib import Path
import json,subprocess,time,shutil
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-suspension-recovery-v1'
def ref(p):return {'path':str(p.resolve()),'sha256':file_hash(p)}
def main():
    l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=l.status()['state'];trial='AER-SUSPENSION-SOURCE-20';prior='AER-SUSPENSION-SOURCE-19'
    assert s['trials'][prior]['status']=='blocked' and not OUT.exists() and trial not in s['trials']
    failed=ROOT/'artifacts/aer-suspension-public-source-v1';write_json(failed/'failure.json',s['trials'][prior]['outcome']);old=CentralStore().freeze_tree(failed)
    l.reflect({'trial_id':prior,'observed':'First public issuer newspaper PDF retrieved. The second endpoint returned non-PDF content and strict worker stopped before other documents or market request.',
      'explanation':'Source transport/content failure, no source permission or account success inferred. A fail-fast worker prevented useful independent source receipts.',
      'failure_boundary':'Full300seconds/16calls/32MiB reservation retained; no alpha result.',
      'memory_application':'Keep the one actual document and failed payload boundary. Use separately published issuer HTML, record every status, do not retry denied endpoints.',
      'next_action':'One final bounded independent public-document and market readback; stop with explicit source block if incomplete.'})
    l.decide({'mode':'focused','direction_id':s['current_direction'],'reason':'Remaining bounded recovery for the same interrupted liquidity diagnostic.','next_action':'Verify three publicly published disclosures plus one existing-permission daily request.'})
    OUT.mkdir();shutil.copy2(failed/'sources/may_notice.pdf',OUT/'initial-notice.pdf');shutil.copy2(failed/'sources/may_notice.txt',OUT/'initial-notice.txt')
    l.plan({'trial_id':trial,'direction_id':s['current_direction'],'kind':'diagnostic','window':{'start':'2023-01-01','end':'2023-12-31'},
      'expected':'Independent primary issuer disclosures provide complete suspension dates; the provider returns no traded bars on full suspensions.',
      'falsifier':'Missing/revised source or ambiguous reopening leaves the account blocked, with no generic forward filling.',
      'resources':{'seconds':180.,'data_calls':6,'storage_bytes':33554432},'diagnostic_question':'Can concrete full/partial suspensions be archived without interpreting website failures as economic results?',
      'memory_application':'Same policy for all roles; original funds, targets, costs and thresholds unchanged. Preserve all failures and no new economic quota.',
      'diagnostic_code_ref':ref(Path(__file__)),'data_refs':[old,ref(ROOT/'tools/aer_suspension_source_readback.py')]})
    token=l.claim(trial,owner='primary-agent',lease_seconds=600)['token'];start=time.perf_counter()
    try:
      p=subprocess.run(['D:/miniconda3/envs/backtesting/python.exe','-X','utf8','-B',str(ROOT/'tools/aer_suspension_source_readback.py'),str(OUT/'sources')],cwd='D:/git/backtesting',capture_output=True,text=True,encoding='utf8',timeout=120)
      (OUT/'process.log').write_text(p.stdout+'\n'+p.stderr,encoding='utf8');assert p.returncode==0,'source worker failed'
      receipt=read_json(OUT/'sources/receipt.json');complete=all(d['status']=='received' for d in receipt['documents']) and receipt['market']['status']=='received'
      result={'status':'suspension_source_complete_for_review' if complete else 'blocked_qualification','receipt':receipt,'candidate_returns':None,'next_action':'Inspect precise dates in source texts before freezing same-policy repair.' if complete else 'Retain source block; no speculative valuation or candidate return conclusion.'}
      if receipt['market']['status']=='received':
        new=pd.read_parquet(OUT/'sources/fund_daily.parquet');new.trade_date=pd.to_datetime(new.trade_date)
        oldq=pd.read_parquet(ROOT/'artifacts/snapshots-v3/etf/etf_quotes.parquet');oldq=oldq[oldq.ts_code.eq('159948.SZ') & oldq.trade_date.between('2023-01-01','2023-12-31')]
        joined=oldq.merge(new,on='trade_date');bad=joined.raw_close.notna()&((joined.raw_close-joined.close_y).abs().gt(1e-9)|(joined.raw_open-joined.open_y).abs().gt(1e-9))
        assert not bad.any() and not new.trade_date.isin(pd.to_datetime(['2023-05-31','2023-10-12'])).any()
        result['overlap_price_mismatches']=0;result['absent_days']=['2023-05-31','2023-10-12']
      write_json(OUT/'result.json',result);bundle=CentralStore().freeze_tree(OUT)
      l.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-start+60.,'data_calls':6,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={'observed':result['status'],'explanation':'Direct issuer publication receipts and raw daily observations are separate from inferred valuation marks; no candidate result calculated.',
          'memory_application':'Preceding attempts18/19 failures remain; full/partial suspensions require explicit no09:30execution for all roles.','next_action':result['next_action']})
      print(json.dumps(result))
    except Exception as exc:l.fail(token,kind='data',reason=type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()
