"""Bounded issuer evidence and existing-permission quote check for a failed account."""
from pathlib import Path
import json, os, sys, time

URLS={
 'may_notice':'https://www.nffund.com/DownLoader.java?filePath=%252Fmain%252Ffiles%252F2023%252F05%252F30%252F357263094241.pdf&utf8=1',
 'june_result':'https://pdf.dfcfw.com/pdf/H2_AN202306011587449056_1.pdf',
 'september_notice':'https://www.nffund.com/main/files/2023/09/07/725338453983.pdf',
 'october_result':'https://pdf.dfcfw.com/pdf/H2_AN202310121601269021_1.pdf'}

def main():
    import requests, fitz, tushare as ts
    from hashlib import sha256
    sys.path.insert(0,'D:/git/backtesting')
    from common.research_mysql_profile import apply_research_mysql_profile
    apply_research_mysql_profile('local-defaults')
    token=os.environ.get('TUSHARE_TOKEN')
    if not token:
        from scripts.research.equity_market_neutral.data.equity_market_neutral_iter50_source_gate import read_token
        token=read_token()
    out=Path(sys.argv[1]);out.mkdir(exist_ok=False); started=time.perf_counter();docs=[]
    for key,url in URLS.items():
        response=requests.get(url,timeout=20);response.raise_for_status();body=response.content
        assert body.startswith(b'%PDF') and len(body)<8*1024*1024
        p=out/(key+'.pdf');p.write_bytes(body)
        with fitz.open(p) as pdf:text='\n'.join(page.get_text() for page in pdf)
        (out/(key+'.txt')).write_text(text,encoding='utf8')
        assert '创业板' in text and '停牌' in text
        docs.append({'name':key,'url':url,'sha256':sha256(body).hexdigest(),'bytes':len(body),'issuer':'南方基金管理股份有限公司','mirror':key in ['june_result','october_result']})
    frame=ts.pro_api(token,timeout=25).fund_daily(ts_code='159948.SZ',start_date='20230101',end_date='20231231',fields='ts_code,trade_date,open,close,pre_close,vol,amount')
    assert len(frame)<5000 and frame.ts_code.eq('159948.SZ').all()
    frame.to_parquet(out/'fund_daily.parquet',index=False)
    receipt={'documents':docs,'provider_calls':1,'document_calls':4,'rows':len(frame),'seconds':time.perf_counter()-started,'vintage':'current vendor revision, not a replacement for contemporaneous issuer notices','production_changed':False}
    (out/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(receipt))
if __name__=='__main__':main()
