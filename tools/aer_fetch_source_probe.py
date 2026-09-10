"""Bounded existing-credential Tushare read, isolated from production writes."""
from pathlib import Path
import json,os,sys,time
def main():
    sys.path.insert(0,str(Path('D:/git/backtesting')))
    from common.research_mysql_profile import apply_research_mysql_profile
    import tushare as ts
    apply_research_mysql_profile('local-defaults')
    token=os.environ.get('TUSHARE_TOKEN')
    if not token:
        from scripts.research.equity_market_neutral.data.equity_market_neutral_iter50_source_gate import read_token
        token=read_token()
    if not token: raise RuntimeError('Existing authorized token unavailable')
    out=Path(sys.argv[1]);out.mkdir(exist_ok=False)
    request={'ts_code':'501300.SH','start_date':'20210701','end_date':'20260910',
        'fields':'ts_code,trade_date,open,high,low,close,pre_close,vol,amount'}
    started=time.perf_counter()
    receipt={'endpoint':'fund_daily','request':request,'calls':1,'minimum_points':5000,'lane_ceiling':8000,
        'documentation':'https://tushare.pro/document/2?doc_id=127','vintage':'current vendor revision; no historical first-publication claim',
        'production_write':False}
    try:
        frame=ts.pro_api(token,timeout=25).fund_daily(**request)
        assert len(frame)<5000 and (not len(frame) or frame.ts_code.eq('501300.SH').all())
        frame.to_parquet(out/'fund_daily.parquet',index=False)
        receipt.update(status='received',rows=len(frame))
    except Exception:
        receipt.update(status='provider_request_failed',rows=None)
    receipt['seconds']=time.perf_counter()-started
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps(receipt))
if __name__=='__main__': main()
