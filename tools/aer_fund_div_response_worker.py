"""Bounded existing-SDK requests with explicit transport and dataframe shape evidence."""
from datetime import datetime,timezone
from pathlib import Path
import contextlib,hashlib,io,json,os,sys,time

FIELDS=['ts_code','ann_date','imp_anndate','base_date','div_proc','record_date','ex_date','pay_date','earpay_date','net_ex_date','div_cash','base_unit','ear_distr','ear_amount','account_date','base_year']
URL='http://api.waditu.com/dataapi/fund_div'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,v):
    raw=json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False);assert token not in raw
    Path(p).write_text(raw,encoding='utf-8',newline='\n')

root=Path(sys.argv[1]);spec=json.loads((root/'request-eligibility.json').read_text(encoding='utf-8'));out=root/'provider';assert not out.exists();out.mkdir()
token='';records=[];transports=[]
with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
    sys.path.insert(0,'D:/git/backtesting')
    from common.research_mysql_profile import apply_research_mysql_profile
    import tushare as ts
    import tushare.pro.client as client_module
    import requests,pandas as pd
    apply_research_mysql_profile('local-defaults')
    token=os.environ.get('TUSHARE_TOKEN')
    if not token:
        from scripts.research.equity_market_neutral.data.equity_market_neutral_iter50_source_gate import read_token
        token=read_token()
    assert token and isinstance(token,str)
    api=ts.pro_api(token,timeout=25)
plan=json.loads((root/'plan.json').read_text(encoding='utf-8'));assert URL==plan['source_contract']['fixed_provider_url']
for item in plan['source_contract']['runtime_code_refs'].values():assert sha(item['path'])==item['sha256']
original_post=requests.post;active=None;denied=False
def observed_post(url,**kwargs):
    assert url==URL and active and len(transports)<4 and kwargs['json']['api_name']=='fund_div' and kwargs['json']['params']=={'ts_code':active} and kwargs['json']['fields']==''
    assert not any(t['code']==active for t in transports)
    rec={'code':active,'url':url,'started_at':datetime.now(timezone.utc).isoformat(),'post_performed':True,'allow_redirects':False,'automatic_retries':0}
    transports.append(rec);save(out/'transport.json',{'posts':transports,'count':len(transports)})
    try:
        response=original_post(url,allow_redirects=False,**kwargs)
        rec.update(http_status=response.status_code,redirect_history=len(response.history),response_bytes=len(response.content),received_at=datetime.now(timezone.utc).isoformat())
        assert not response.history
        try:
            body=response.json();rec['provider_json_code']=body.get('code') if isinstance(body,dict) and isinstance(body.get('code'),(int,type(None))) else None
            data=body.get('data') if isinstance(body,dict) else None
            rec['response_data_is_dict']=isinstance(data,dict)
            if isinstance(data,dict):
                rec.update(response_fields=data.get('fields'),response_items_count=len(data['items']) if isinstance(data.get('items'),list) else None)
                if body.get('code')==0 and data.get('fields')==FIELDS and isinstance(data.get('items'),list):
                    name=active.replace('.','_')+'_provider_data.json';save(out/name,{'code':0,'data':data});rec.update(data_file=name,data_sha256=sha(out/name))
        except (ValueError,TypeError):rec['response_JSON_available']=False
        save(out/'transport.json',{'posts':transports,'count':len(transports)});return response
    except Exception as exc:
        rec['transport_error_type']=type(exc).__name__;save(out/'transport.json',{'posts':transports,'count':len(transports)});raise
requests.post=observed_post
try:
    for code in spec['query_codes']:
        assert code in ['512010.SH','513100.SH','515000.SH','588000.SH'];row={'endpoint':'fund_div','parameters':{'ts_code':code},'minimum_points_declared':2000,'points_ceiling':8000,'calls':0,'started_at':datetime.now(timezone.utc).isoformat()}
        if denied:row['status']='not_requested_after_endpoint_denial';records.append(row);continue
        active=code;started=time.perf_counter();before=len(transports)
        try:
            frame=api.query('fund_div',ts_code=code);row['return_is_None']=frame is None;row['return_type']=type(frame).__module__+'.'+type(frame).__qualname__
            assert len(transports)==before+1;transport=transports[-1]
            assert transport.get('http_status')==200 and transport.get('provider_json_code')==0 and transport.get('response_data_is_dict')
            assert isinstance(frame,pd.DataFrame),'non_dataframe_response'
            row['columns']=list(frame.columns);row['rows']=len(frame);row['dtypes']={str(k):str(v) for k,v in frame.dtypes.items()}
            assert list(frame.columns)==FIELDS and transport['response_fields']==FIELDS and transport['response_items_count']==len(frame) and len(frame)<2000
            assert frame.empty or frame['ts_code'].eq(code).all()
            body={'endpoint':'fund_div','params':{'ts_code':code},'retrieved_at':datetime.now(timezone.utc).isoformat(),'response_type':row['return_type'],'columns':FIELDS,'rows':json.loads(frame.to_json(orient='records',force_ascii=False))}
            name=code.replace('.','_')+'.json';save(out/name,body);row.update(status='empty_dataframe_verified' if frame.empty else 'nonempty_dataframe_verified',file=name,sha256=sha(out/name))
        except Exception as exc:
            message=str(exc).lower();denied=any(k in message for k in ['权限','permission','没有访问','无权'])
            row.update(status='permission_denied' if denied else 'request_or_shape_failed',error_type=type(exc).__name__)
        row.update(calls=len(transports)-before,seconds=time.perf_counter()-started,finished_at=datetime.now(timezone.utc).isoformat());records.append(row)
        save(out/'receipt.json',{'requests':records,'calls':len(transports),'credential_disclosed':False,'production_changed':False,'permission_purchased':False})
finally:
    requests.post=original_post
save(out/'receipt.json',{'requests':records,'calls':len(transports),'credential_disclosed':False,'production_changed':False,'permission_purchased':False})
print(json.dumps({'calls':len(transports),'statuses':[r['status'] for r in records]}))
