from sources import *
from quant_research.adapters.storage import write_json,read_json,file_hash
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a);rows=[];details=[]
raw=pd.read_parquet(OUT/'cashcomponents-annual.parquet')
for day in a.evaluation_sessions[::60]:
    for key in KEYS:
        bp=base(f,day,ev);p,z,state=eligible(f,day,ev,a,A,same,C,key)
        assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10,(key,day,len(p))
        row={'key':key,'formation':str(day.date()),'base_pool':len(bp),'common_pool':len(p),'industry_slot_capacity':int(p.groupby('industry').size().clip(upper=2).sum()),**state}
        if key in (KEYS[1],KEYS[4]):
            fields=['n_cashflow_act',*CONSUMPTION]+(['im_net_cashflow_oper_act','net_profit','prov_depr_assets'] if key==KEYS[4] else [])
            q=p.merge(raw,on=['ts_code','end_date'],how='left',validate='many_to_one',suffixes=('','_raw'))
            for col in ['cash75_'+c for c in fields]+['cash75_visible','cash75_available']:assert q[col].eq(q[col+'_raw']).all(),(key,day,col)
            if key==KEYS[1]:assert p.cash75_n_cashflow_act.eq(p.fin_n_cashflow_act).all()
            row.update({'perfield_missing_base':{c:int(bp['cash75_'+c].isna().sum()) for c in fields},'common_zero':{c:int(p['cash75_'+c].eq(0).sum()) for c in fields},'common_negative':{c:int(p['cash75_'+c].lt(0).sum()) for c in fields},'industry_counts':p.industry_name.value_counts().to_dict(),'actual_codes':p.ts_code.tolist(),'raw_value_and_own_dates_equal':True,'direct_vs_indirect_CFO_different':int((~p.cash75_n_cashflow_act.eq(p.cash75_im_net_cashflow_oper_act)).sum()) if key==KEYS[4] else None})
            cols=['ts_code','industry','industry_name','cash75_comp_type','end_date','available_at','prior64_balance_fiscal_end','prior64_balance_total_assets','prior64_balance_visible','cash75_visible','cash75_available',*['cash75_'+c for c in fields]]
        else:
            cols=['ts_code','industry','industry_name','formation_date','available_at','close_price']
            if not state['warmup']:
                r=z['return'];v=z['valid'];row['zero_price_change_count_range']=[int(((r==0)&v).sum(0).min()),int(((r==0)&v).sum(0).max())]
                row['nativeclose_precision_max_error']=float(np.max(np.abs(z['close'][v]*100-np.round(z['close'][v]*100))))
                if key==KEYS[0]:row['previous_sign_pair_counts_min']={str(sign):int(((r[:-1]*sign>0)&z['pairs']).sum(0).min()) for sign in (-1,1)}
                if key==KEYS[2]:row['min_valid_own_sector_peers']=int(z['sector_peer_counts'][z['valid']].min());row['minimum_partial_regression_det_ratio']=float(z['determinant_ratio'].min());row['maximum_standardized_condition_number']=float(z['standardized_condition_number'].max())
        df=p[cols].copy();df['key']=key;df['formation']=day;details.append(df);rows.append(row)
pd.concat(details,ignore_index=True).to_parquet(OUT/'source-common-pool-v2.parquet',index=False)
write_json(OUT/'source-audit-v2.json',{'run_id':RUN,'rows':rows,'detail_ref':reference(OUT/'source-common-pool-v2.parquet'),'financial_source_ref':reference(OUT/'cashcomponents-reuse.json'),'snapshot_sources':a.sources,'rankings_generated':False,'targets_generated':False,'returns_observed':False,'previous_audit_ref':reference(OUT/'source-audit-draft-v1.json'),'source_precorrection':'Exact zero now uses both centquoted rawclose pairs; standardized twofactor condition number<=100 frozen for identification; previous draft source pools retained, no targets/accounts existed.','scope':'All five provisional actual shared source/control pools, not fullmarketcounts. Industrylabels at actualformation; financial mask local to02/05, no globalcontractchange. Financialrawvalue dates checked, assetprevious fiscal inheritedsnapshot path preserved.'})
print('FIRE75 source common pools',[(x['key'],x['formation'],x['common_pool']) for x in rows],flush=True)
