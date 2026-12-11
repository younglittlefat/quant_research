"""Post-return actual label coverage and original-book attribution, never rerank."""
from sources import *
from paths import result_path,account_cache
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from datetime import datetime,timezone
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,m=load(a);items={}
labels=f[['ts_code','industry','industry_name']].drop_duplicates('ts_code').set_index('ts_code')
for i in (2,3,4):
    item=f'FIRE74-{i:02}';key=KEYS[i-1];formations=[];codes=set()
    for day in a.evaluation_sessions[::60]:
        pool,z,state=eligible(f,day,ev,a,A,same,m,key)
        q=pool[pool.industry_name.fillna('').eq('非银金融')];codes.update(q.ts_code)
        formations.append({'formation':str(day.date()),'pool_size':len(pool),'nonbank_financial_count':len(q),'codes':sorted(q.ts_code)})
    counts={c:sum(c in v['codes'] for v in formations) for c in sorted(codes)};roles={};r=read_json(result_path(item));cache=account_cache(item)
    for role,ref in {**r['accounts'],**r['base_accounts']}.items():
        t,_=cache.load_account(ref['account_id'],ref['identity'],required=True);p=t['positions'];held=p[p.position_after.gt(0)];actual=set(held.ts_code)&set(labels[labels.industry_name.eq('非银金融')].index);con=p.groupby('ts_code').pnl_contribution_cny.sum()
        roles[role]={'account_id':ref['account_id'],'codes':[{'code':c,'source_pool_formations':counts.get(c,0),'positive_quantity_sessions':int(held[held.ts_code.eq(c)].trade_date.nunique()),'net_contribution_cny':float(con.get(c,0)),'industry_name':labels.loc[c,'industry_name'],'industry_id':labels.loc[c,'industry']} for c in sorted(actual)],'net_contribution_cny':float(con.reindex(sorted(actual),fill_value=0).sum())}
    body={'item':item,'formations':formations,'source_code_formation_counts':counts,'roles':roles,'scope':'All actual 非银金融 labels in each frozen pool and original positivequantity holdings; inherited regex does not universally exclude financialfirms. No code deletion/target/account change; source legalcontract does not promise complete nonfinancial exclusion. Findings firstnoticed after03 returns.'}
    path=OUT/'analysis'/item/'classification-gap.json';write_json(path,body);items[item]=reference(path)
    print(item,'sourcecodes',counts,'heldroles',{k:v for k,v in roles.items() if v['codes']},flush=True)
receipt={'run_id':RUN,'observed_at_utc':datetime.now(timezone.utc).isoformat(),'item_refs':items,'not_applicable':['FIRE74-01','FIRE74-05'],'not_applicable_reason':'01/05 use history/base and do not apply financial() nonfinancial flag/regex; this finding does not add a retrospective restriction.','origin_ref':reference(ROOT/'tools/research/research-1794955741af479ebd122f6c96d10f39/source_checkpoint_v2.py'),'scope':'Source/account diagnostic only; financial firms consolidated CFO/CE interpretation limited; not a new hypothesis or candidate.'}
write_json(REPORT/'receipts/classification-gap.json',receipt)
