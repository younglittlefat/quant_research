"""Source-only capture: exact annual goodwill balances within existing permissions."""
from common import *
import os,json,hashlib
from urllib.request import Request,urlopen
from urllib.error import URLError
from quant_research.adapters.storage import write_json
provider=OUT/'provider-goodwill';provider.mkdir(parents=True,exist_ok=True)
fields='ts_code,ann_date,f_ann_date,end_date,report_type,comp_type,update_flag,total_assets,goodwill,intan_assets'
token=os.environ.get('TUSHARE_TOKEN','').strip()
if not token:token=Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()
manifest={'kind':'source_only','permission_points_ceiling':8000,'endpoint':'balancesheet_vip','fields':fields,'pages':[],'errors':[],'new_api_calls':0,'targets_generated':False,'returns_observed':False}
for year in range(2019,2025):
    seen=set()
    for page in range(20):
        offset=page*2000;period=f'{year}1231';path=provider/f'balance-{period}-{offset:05}.json'
        if path.exists():body=path.read_bytes();response=json.loads(body)
        else:
            try:
                payload={'api_name':'balancesheet_vip','token':token,'params':{'period':period,'report_type':'1','limit':2000,'offset':offset},'fields':fields}
                req=Request('https://api.tushare.pro',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='POST');manifest['new_api_calls']+=1
                with urlopen(req,timeout=25)as response_file:body=response_file.read()
                response=json.loads(body)
            except (URLError,TimeoutError)as exc:
                manifest['errors'].append({'period':period,'offset':offset,'error':repr(exc)});break
            if response.get('code')!=0:manifest['errors'].append({'period':period,'offset':offset,'code':response.get('code'),'message':response.get('msg')});break
            path.write_bytes(body)
        data=response.get('data')or{};items=data.get('items')or[];sig=hashlib.sha256(json.dumps(items,sort_keys=True).encode()).hexdigest()
        if items and sig in seen:manifest['errors'].append({'period':period,'offset':offset,'error':'repeated page'});break
        seen.add(sig);manifest['pages'].append({'period':period,'offset':offset,'rows':len(items),'fields':data.get('fields')or[],'sha256':hashlib.sha256(body).hexdigest(),'path':str(path)})
        print(period,offset,len(items),flush=True)
        if not items:break
    else:manifest['errors'].append({'period':period,'error':'noemptyterminator'})
dest=OUT/'provider-goodwill-manifest.json';n=1
while dest.exists():n+=1;dest=OUT/f'provider-goodwill-manifest-v{n}.json'
write_json(dest,manifest);print('manifest',dest,'calls',manifest['new_api_calls'],'errors',manifest['errors'],flush=True)
if manifest['errors']:raise RuntimeError('source capture incomplete')
