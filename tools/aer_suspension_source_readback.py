"""Collect independent public disclosures without aborting on one bad download."""
from pathlib import Path
import json,os,sys,time
URLS={
 'june_result':'https://epaper.stcn.com/con/202306/01/content_2488498.html',
 'september_notice':'https://epaper.stcn.com/att/202309/06/c292d159-f6e5-4fb7-bc95-0a13c2e4caab.pdf',
 'october_result':'https://epaper.stcn.com/con/202310/13/content_2540902.html'}
def main():
    import requests,fitz,tushare as ts
    from bs4 import BeautifulSoup
    from hashlib import sha256
    out=Path(sys.argv[1]);out.mkdir(exist_ok=False);docs=[];start=time.perf_counter()
    for key,url in URLS.items():
        row={'key':key,'url':url,'issuer':'南方基金管理股份有限公司','publication_host':'证券时报公开信息披露'}
        try:
            response=requests.get(url,timeout=20);response.raise_for_status();body=response.content
            assert len(body)<8*1024*1024
            if body.startswith(b'%PDF'):
                with fitz.open(stream=body,filetype='pdf') as pdf:text='\n'.join(page.get_text() for page in pdf)
                suffix='.pdf'
            else:
                text=BeautifulSoup(body.decode('utf8'),'html.parser').get_text(' ',strip=True);suffix='.html'
            assert '创业板' in text and '停牌' in text
            (out/(key+suffix)).write_bytes(body);(out/(key+'.txt')).write_text(text,encoding='utf8')
            row.update(status='received',sha256=sha256(body).hexdigest(),bytes=len(body))
        except Exception as exc:row.update(status='unavailable',error_type=type(exc).__name__)
        docs.append(row)
    sys.path.insert(0,'D:/git/backtesting')
    from common.research_mysql_profile import apply_research_mysql_profile
    apply_research_mysql_profile('local-defaults');token=os.environ.get('TUSHARE_TOKEN')
    if not token:
        from scripts.research.equity_market_neutral.data.equity_market_neutral_iter50_source_gate import read_token
        token=read_token()
    market={'endpoint':'fund_daily','calls':1,'ts_code':'159948.SZ','start_date':'20230101','end_date':'20231231'}
    try:
        frame=ts.pro_api(token,timeout=25).fund_daily(ts_code='159948.SZ',start_date='20230101',end_date='20231231',fields='ts_code,trade_date,open,close,pre_close,vol,amount')
        assert 0<len(frame)<5000 and frame.ts_code.eq('159948.SZ').all()
        frame.to_parquet(out/'fund_daily.parquet',index=False);market.update(status='received',rows=len(frame))
    except Exception as exc:market.update(status='unavailable',error_type=type(exc).__name__)
    receipt={'documents':docs,'market':market,'calls':4,'seconds':time.perf_counter()-start,'production_changed':False}
    (out/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(receipt))
if __name__=='__main__':main()
