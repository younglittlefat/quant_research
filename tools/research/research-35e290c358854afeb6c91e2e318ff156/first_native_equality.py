from common import *
import pandas as pd,json
from quant_research.adapters.storage import RunStore
l=MySQLResearchLedger(LANE,workspace=ROOT);f=ART/'candidates/AER251-01';rp=REPORT/'candidates/AER251-01'
with session.session_scope(l) as timer,timer.stage('exact_base_matched_native_economic_equality'):
 t=pd.read_parquet(f/'targets-matched.parquet');b=pd.read_parquet(ART/'actual-base-targets.parquet');assert t.equals(b);acc=read_json(f/'evaluation/accounts.json');store=RunStore(f/'evaluation/run');rows=[]
 for s in ('normal','cost','delay'):
  a,z=acc['matched:'+s],acc['deployed:'+s];ta,_=store.load_account(a['account_id'],a['identity'],required=True);tz,_=store.load_account(z['account_id'],z['identity'],required=True);eq={k:ta[k].drop(columns=['item_id'],errors='ignore').equals(tz[k].drop(columns=['item_id'],errors='ignore')) for k in ta if k in tz and k!='formation_receipt'};assert all(eq.values()),(s,eq);rows.append({'scenario':s,'same_economic_tables':eq,'matched_id':a['account_id'],'Base_id':z['account_id']})
 write_json(REPORT/'receipts/01-Base-matched-economic-equality.json',{'target_shape':[609,44],'maximum_target_difference':0.,'target_exact_equal':True,'native_equal_excluding_identity_item_labels':True,'excluded':'item_id label andformation_receipt provider audit schema; economicfields compared','rows':rows,'accounts_rerun':0,'original_review_ref':ref(rp/'review.md')});print(json.dumps({'native_economic_equal':True,'target_gap':0,'replays':0}))
