"""Probe existing ETF minute permission only; never purchase or send orders."""
from pathlib import Path
import json,os,sys,time
def main():
    sys.path.insert(0,'D:/git/backtesting')
    import tushare as ts
    from common.research_mysql_profile import apply_research_mysql_profile
    apply_research_mysql_profile('local-defaults')
    token=os.environ.get('TUSHARE_TOKEN')
    if not token:
        from scripts.research.equity_market_neutral.data.equity_market_neutral_iter50_source_gate import read_token
        token=read_token()
    if not token:raise RuntimeError('Existing Tushare token unavailable')
    out=Path(sys.argv[1]);out.mkdir(exist_ok=False);api=ts.pro_api(token,timeout=25)
    # Dates selected from the first actual historical Base execution and the
    # last known statement close, not candidate returns or profitable episodes.
    specs=[('513500.SH','2021-07-02'),('511260.SH','2026-09-10')];receipts=[]
    for code,day in specs:
        request={'ts_code':code,'freq':'1min','start_date':day+' 09:29:00','end_date':day+' 09:31:00'}
        row={'endpoint':'etf_mins','request':request,'calls':1,'separate_permission_required':True,'documentation':'https://tushare.pro/document/2?doc_id=387'}
        started=time.perf_counter()
        try:
            f=api.etf_mins(**request);assert len(f)<8000
            if len(f):assert f.ts_code.eq(code).all()
            filename=code+'_'+day+'.parquet';f.to_parquet(out/filename,index=False)
            row.update(status='received' if len(f) else 'empty_response',rows=len(f),file=filename)
        except Exception as exc:
            # Classify without publishing provider messages or authenticated payloads.
            message=str(exc).lower()
            reason='permission_denied' if any(k in message for k in ['权限','permission','没有访问','无权']) else 'request_failed_unclassified'
            row.update(status=reason,rows=None)
        row['seconds']=time.perf_counter()-started;receipts.append(row)
        if row['status']=='permission_denied':break
    result={'requests':receipts,'calls':sum(r['calls'] for r in receipts),'credential_disclosed':False,'permission_purchased':False,'production_changed':False}
    (out/'receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
