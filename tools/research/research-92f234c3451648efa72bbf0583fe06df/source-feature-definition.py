"""Sealed, PIT inputs for fifteen data-native mainboard experiments.

No return outcome participates in source admission or feature construction.
"""
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import time
import numpy as np
import pandas as pd
from common.mysql_manager import MySQLManager
from common.research_mysql_profile import apply_research_mysql_profile
from common.text_io import write_json_utf8_atomic
from scripts.research.common.panel_cache import ResearchPanelCache, load_stock_research_panel
from scripts.research.common.performance import PerformanceProfile
from scripts.research.equity_market_neutral.emn52_data_inventory import OUT

START, END = '20220101', '20260908'
MAINBOARD = r'^(600|601|603|605|000|001|002|003)\d{3}\.(SH|SZ)$'
PANEL_COLUMNS = ['ts_code','trade_date','close_price','adjusted_close','amount','circ_mv','total_mv',
                 'pe_ttm','pb','turnover_rate','obs_count_to_date','is_suspended','up_limit','down_limit']
SOURCES = {
 'names': ('research_emn52_namechange','ts_code,name,start_date,end_date,ann_date','1=1'),
 'industry': ('stock_sw_industry_membership_history','ts_code,l1_code,l1_name,l3_code,in_date,out_date','1=1'),
 'listing': ('instrument_basic','ts_code,market,exchange,list_date,delist_date',"data_type='stock'"),
 'income': ('stock_income_statement','ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,n_income,n_income_attr_p,revenue,operate_profit',"end_date BETWEEN '20170331' AND '20260630' AND report_type='1'"),
 'income_versions': ('research_emn51_income_detail','ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,n_income_attr_p,revenue,operate_profit',"end_date BETWEEN '20170331' AND '20260630' AND report_type='1'"),
 'income_supplement': ('research_emn52_income_supplement','ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,n_income,n_income_attr_p,revenue,operate_profit',"report_type='1'"),
 'balance': ('research_emn51_balance_detail','ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,total_assets,inventories',"end_date BETWEEN '20170331' AND '20260630' AND report_type='1'"),
 'cashflow': ('research_emn51_cashflow_detail','ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,n_cashflow_act,c_pay_acq_const_fiolta',"end_date BETWEEN '20170331' AND '20260630' AND report_type='1'"),
 'reports': ('tushare_report_rc','report_key,ts_code,report_date,org_name,quarter,eps,create_time',"report_date BETWEEN '20180701' AND '20260908'"),
 'margin': ('margin_detail','ts_code,trade_date,rzye,rzmre,rzche',"trade_date BETWEEN '20180101' AND '20260908'"),
 'global': ('small_cap_opt19_index_global','ts_code,trade_date,close',"ts_code IN ('SPX','HSI','N225') AND trade_date BETWEEN '20170101' AND '20260908'"),
 'rates': ('tushare_us_trycr','date,y10',"date BETWEEN '20170101' AND '20260908'"),
 'dividend': ('stock_dividend','ts_code,end_date,ann_date,div_proc,stk_div,stk_bo_rate,stk_co_rate,cash_div_tax,record_date,ex_date,pay_date,div_listdate,imp_ann_date',"end_date>='20161231'"),
}

def digest(frame):
    """Content identity independent of parquet compression and row order."""
    h=pd.util.hash_pandas_object(frame.astype(str),index=False).to_numpy(dtype='uint64')
    return hashlib.sha256(np.sort(h).tobytes()+('|'.join(frame.columns)).encode()).hexdigest()

def json_safe(value):
    return json.loads(json.dumps(value,default=lambda x: str(x),ensure_ascii=False))

def source_frames(m):
    cache=ResearchPanelCache(OUT/'cache')
    evidence_path=OUT/'source_snapshots.json'
    evidence=json.loads(evidence_path.read_text(encoding='utf-8')) if evidence_path.exists() else {}
    frames={}
    for name,(table,fields,where) in SOURCES.items():
        if name in evidence:
            payload=evidence[name]['request_payload']
        else:
            stats=m._fetchone(f'SELECT COUNT(*) n,MAX(updated_at) watermark FROM {table} WHERE {where}')
            payload={'table':table,'sql_fields':fields,'where':where,'source_signature':json_safe(stats),
                     'pit_visibility':'source dates retained; strict publication cutoff in consumer','version':'emn52.v2.1'}
        raw_stats={}
        def builder():
            frame=pd.DataFrame(m._fetchall(f'SELECT {fields} FROM {table} WHERE {where}'))
            for col in frame:
                if col not in {'ts_code','report_key','name','market','exchange','org_name','quarter','report_type','update_flag','div_proc','l1_code','l1_name','l3_code'} and not any(x in col for x in ['date','time']):
                    frame[col]=pd.to_numeric(frame[col],errors='coerce').astype(float)
                else:
                    frame[col]=frame[col].fillna('').astype(str)
            raw_stats.update(rows=len(frame),content_hash=digest(frame))
            return frame
        loaded=cache.load_or_build(dataset_id='emn52_'+name,request_payload=payload,builder=builder,
                                   optimize_dtypes=False,partition_by_date=False)
        frame=loaded.frame
        actual=digest(frame)
        expected=raw_stats or evidence[name]['raw_query']
        assert len(frame)==expected['rows'] and actual==expected['content_hash'], name+' cache readback mismatch'
        evidence[name]={'table':table,'fields':list(frame),'request_payload':payload,'raw_query':expected,
                        'readback':{'rows':len(frame),'content_hash':actual,'equal':True},'cache_info':loaded.cache_info}
        write_json_utf8_atomic(evidence_path,json_safe(evidence))
        if name not in {'rates','global'}:
            frame=frame[frame.ts_code.str.match(MAINBOARD)].copy()
        frames[name]=frame
        print('source',name,len(frame),'exact_cache_readback',flush=True)
    return frames,evidence

def source_panel(m):
    chunks=[]; receipts=[]
    sealed_path=OUT/'stock_panel_cache_refs.json'
    sealed=json.loads(sealed_path.read_text(encoding='utf-8')) if sealed_path.exists() else []
    for year in range(2021,2027):
        last=min(f'{year}1231',END)
        if f'{year}0101'>END: break
        prior=[r for r in sealed if r['materialized_coverage']['min_trade_date'].startswith(str(year))]
        if prior:
            assert len(prior)==1
            original=prior[0]
            manifest=json.loads(Path(original['manifest_path']).read_text(encoding='utf-8'))
            fp=manifest['fingerprint_payload'];request=fp['request_payload']
            assert request['columns']==PANEL_COLUMNS and request['end_date']<=last
            assert request['data_source']=='research_stock_daily_panel'
            def missing(): raise RuntimeError('Sealed price source missing; explicit source repair required')
            result=ResearchPanelCache(OUT/'cache').load_or_build(dataset_id=original['dataset_id'],request_payload=request,
                builder=missing,columns=fp['fields'],optimize_dtypes=fp['optimize_dtypes'],
                partition_by_date=fp['partition_by_date'],storage_format=fp['storage_format'])
            assert result.cache_info['cache_key']==original['cache_key'] and len(result.frame)==original['row_count']
            result.cache_info.update(source_kind=original['source_kind'],materialized_coverage=original['materialized_coverage'])
        else:
            calendar_bounds=m._fetchone('SELECT MIN(trade_date) lo,MAX(trade_date) hi FROM research_stock_daily_panel WHERE trade_date BETWEEN %s AND %s',(f'{year}0101',last))
            result=load_stock_research_panel(m,start_date=calendar_bounds['lo'],end_date=calendar_bounds['hi'],columns=PANEL_COLUMNS,
                                            cache_root=OUT/'cache',optimize_dtypes=False)
        assert result.cache_info['source_kind']=='research_stock_daily_panel', 'Avoid partial-window recomputation of historical observation counts'
        part=result.frame
        part=part[part.ts_code.astype(str).str.match(MAINBOARD)].copy()
        for c in PANEL_COLUMNS[2:]: part[c]=pd.to_numeric(part[c],errors='coerce')
        part.trade_date=pd.to_datetime(part.trade_date)
        chunks.append(part)
        receipts.append(result.cache_info)
        print('price_year',year,len(part),flush=True)
    panel=pd.concat(chunks,ignore_index=True).sort_values(['trade_date','ts_code'])
    assert not panel.duplicated(['ts_code','trade_date']).any()
    write_json_utf8_atomic(OUT/'stock_panel_cache_refs.json',json_safe(receipts))
    return panel

def prepare_financial(frames):
    clean={}; conflicts=[]
    historical=frames['income_versions'].copy()
    historical['visible_date']=pd.concat([pd.to_datetime(historical.ann_date,errors='coerce'),pd.to_datetime(historical.f_ann_date,errors='coerce')],axis=1).max(axis=1)
    historical['period']=pd.PeriodIndex(pd.to_datetime(historical.end_date),freq='Q').asi8
    historical_variation=historical.groupby(['ts_code','period','visible_date'])[['n_income_attr_p','revenue','operate_profit']].nunique(dropna=False)
    ambiguous_income=historical_variation[historical_variation.gt(1).any(axis=1)].reset_index()[['ts_code','period','visible_date']]
    for source in ['income','balance','cashflow']:
        f=pd.concat([frames['income'],frames['income_supplement']],ignore_index=True) if source=='income' else frames[source].copy()
        f['visible_date']=pd.concat([pd.to_datetime(f.ann_date,errors='coerce'),pd.to_datetime(f.f_ann_date,errors='coerce')],axis=1).max(axis=1)
        f['period']=pd.PeriodIndex(pd.to_datetime(f.end_date),freq='Q').asi8
        fields=[c for c in f if c not in ['ts_code','ann_date','f_ann_date','end_date','report_type','update_flag','visible_date','period']]
        identity=['ts_code','period','visible_date']
        if source=='income' and len(ambiguous_income):
            f=f.merge(ambiguous_income.assign(ambiguous=True),on=identity,how='left')
            conflicts+=json_safe(f.loc[f.ambiguous.eq(True)].assign(source='income_archive_version_conflict').to_dict('records'))
            f=f.loc[~f.ambiguous.eq(True)].drop(columns='ambiguous')
        variation=f.groupby(identity,dropna=False)[fields].nunique(dropna=False)
        bad=variation.gt(1).any(axis=1)
        rejected=variation[bad].reset_index()[identity]
        if len(rejected):
            f=f.merge(rejected.assign(ambiguous=True),on=identity,how='left')
            conflicts+=json_safe(f.loc[f.ambiguous.eq(True)].assign(source=source).to_dict('records'))
            f=f.loc[~f.ambiguous.eq(True)].drop(columns='ambiguous')
        f=f.drop_duplicates(identity).dropna(subset=['visible_date'])
        f=f.loc[f.visible_date>pd.to_datetime(f.end_date)]
        clean[source]=f
    write_json_utf8_atomic(OUT/'financial_ambiguous_observations.json',conflicts)
    return clean

def financial_asof(clean, day):
    """Use only reports already public; all period joins retain their visible date."""
    versions=[]
    for source,f in clean.items():
        v=f[f.visible_date<day].sort_values('visible_date').drop_duplicates(['ts_code','period'],keep='last')
        keep=['ts_code','period','visible_date']+[c for c in v if c not in ['ts_code','period','visible_date','ann_date','f_ann_date','end_date','report_type','update_flag']]
        v=v[keep].rename(columns={'visible_date':'visible_'+source})
        versions.append(v)
    # Outer join preserves source-specific cohorts; each hypothesis declares its own inputs.
    f=versions[0]
    for v in versions[1:]: f=f.merge(v,on=['ts_code','period'],how='outer',validate='1:1')
    f=f.sort_values(['ts_code','period'])
    key=f.set_index(['ts_code','period'])
    def lag(field,n):
        idx=pd.MultiIndex.from_arrays([f.ts_code,f.period-n])
        return pd.Series(key[field].reindex(idx).to_numpy(),index=f.index)
    fiscal_q=(f.period%4)+1
    for col in ['n_income','n_income_attr_p','operate_profit','revenue','n_cashflow_act','c_pay_acq_const_fiolta']:
        prev_year=(f.period//4)*4-1
        annual=key[col].reindex(pd.MultiIndex.from_arrays([f.ts_code,prev_year])).to_numpy()
        f[col+'_ttm']=np.where(fiscal_q.eq(4),f[col],f[col]+annual-lag(col,4))
    assets_lag=lag('total_assets',4)
    f['profitability']=f.operate_profit_ttm/((f.total_assets+assets_lag)/2)
    f['investment']=-(f.total_assets/assets_lag-1)
    f['cash_quality']=(f.n_cashflow_act_ttm-f.n_income_ttm)/((f.total_assets+assets_lag)/2)
    f['sue']=(f.n_income_attr_p-lag('n_income_attr_p',4))/assets_lag
    sales_growth=f.revenue/lag('revenue',4)-1
    inv_growth=f.inventories/lag('inventories',4)-1
    f['inventory_cycle']=sales_growth-inv_growth
    f['inventory_cycle']=f.inventory_cycle.where(f.n_cashflow_act_ttm>0)
    f['profit_age']=(day-f.visible_income).dt.days
    f['fin_visible']=f[['visible_income','visible_balance','visible_cashflow']].max(axis=1)
    # Latest fiscal observation with the required fields, individually by mechanism.
    output=pd.DataFrame(index=sorted(f.ts_code.unique()))
    for field in ['profitability','investment','cash_quality','sue','inventory_cycle']:
        rows=f.dropna(subset=[field]).groupby('ts_code',sort=False).tail(1).set_index('ts_code')
        output[field]=rows[field]
        output[field+'_visible']=rows.fin_visible
        if field=='sue': output['profit_age']=rows.profit_age
    output.index.name='ts_code'
    return output

def build():
    started=time.perf_counter()
    apply_research_mysql_profile('local-defaults'); m=MySQLManager(initialize_schema=False)
    OUT.mkdir(parents=True,exist_ok=True)
    profile=PerformanceProfile(output_root=OUT/'feature_profile',run_id='emn52_data_native_features_v2')
    frames,evidence=source_frames(m)
    panel=source_panel(m)
    clean=prepare_financial(frames)
    dates=pd.DatetimeIndex(sorted(panel.trade_date.unique()))
    formations=dates[dates>=pd.Timestamp(START)][::5]
    formations=formations[formations<dates[-1]]
    price=panel.pivot(index='trade_date',columns='ts_code',values='adjusted_close')
    ret=price.pct_change(fill_method=None)
    amount=panel.pivot(index='trade_date',columns='ts_code',values='amount')*1000
    cap=panel.pivot(index='trade_date',columns='ts_code',values='circ_mv')
    market=ret.mean(axis=1)
    means={
      'cap20':cap.rolling(20,min_periods=16).median(), 'adv20':amount.rolling(20,min_periods=16).mean(),
      'vol120':ret.rolling(120,min_periods=100).std()*np.sqrt(252),
      'max20':ret.rolling(20,min_periods=16).max(),
      'illiq60':(ret.abs()/amount.where(amount>0)).rolling(60,min_periods=50).mean(),
      'reversal':-(price/price.shift(5)-1)*(amount/amount.rolling(60,min_periods=50).mean()).rolling(5,min_periods=4).mean(),
      'momentum':price.shift(20)/price.shift(120)-1,
      'beta120':ret.rolling(120,min_periods=100).cov(market).div(market.rolling(120,min_periods=100).var(),axis=0),
    }
    # Stale observations do not become fresh daily returns through implicit fill.
    reports=frames['reports'].copy()
    reports['known']=pd.concat([pd.to_datetime(reports.report_date,errors='coerce'),pd.to_datetime(reports.create_time,errors='coerce')],axis=1).max(axis=1).dt.normalize()
    reports.eps=pd.to_numeric(reports.eps,errors='coerce')
    margin=frames['margin'].copy(); margin.trade_date=pd.to_datetime(margin.trade_date)
    mw=margin.pivot(index='trade_date',columns='ts_code',values='rzye').sort_index()
    # A-share formation uses financing rows at least two calendar days old.
    pressure=(-(mw.shift(2)-mw.shift(7))/amount.reindex(mw.index).rolling(20,min_periods=16).mean()).where(mw/mw.shift(2)-1>=0)
    globals_=frames['global'].pivot(index='trade_date',columns='ts_code',values='close').sort_index()
    globals_.index=pd.to_datetime(globals_.index)
    gr=globals_.pct_change(5,fill_method=None)
    rates=frames['rates'].copy(); rates.date=pd.to_datetime(rates.date); rates=rates.set_index('date').sort_index()
    rate_change=rates.y10.diff(20)
    names=frames['names'].copy()
    for c in ['start_date','end_date','ann_date']: names[c]=pd.to_datetime(names[c],errors='coerce')
    inds=frames['industry'].copy()
    for c in ['in_date','out_date']: inds[c]=pd.to_datetime(inds[c],errors='coerce')
    div=frames['dividend'].copy()
    for c in ['ann_date','imp_ann_date','pay_date']: div[c]=pd.to_datetime(div[c],errors='coerce')
    div['known']=div[['ann_date','imp_ann_date','pay_date']].max(axis=1)
    div=div.loc[div.div_proc.eq('实施') & div.pay_date.notna() & (div.cash_div_tax>0)]
    # One implemented event is one payout. Ambiguous source identities are rejected, never summed.
    div=div.drop_duplicates(['ts_code','end_date','pay_date','cash_div_tax'])
    baddiv=div.duplicated(['ts_code','end_date','pay_date'],keep=False)
    assert not baddiv.any(), 'conflicting implemented dividend identity'
    output=[]; universe_audit=[]
    groups={d:g.set_index('ts_code') for d,g in panel[panel.trade_date.isin(formations)].groupby('trade_date')}
    listings=frames['listing'].set_index('ts_code')
    for n,day in enumerate(formations):
        f=groups[day].copy()
        for field,wide in means.items(): f[field]=wide.loc[day]
        nms=names[(names.start_date<=day)&(names.end_date.isna()|(names.end_date>=day))&(names.ann_date.isna()|(names.ann_date<=day))]
        nms=nms.sort_values('start_date').drop_duplicates('ts_code',keep='last').set_index('ts_code')
        f['pit_name']=nms.name
        f['listed_date']=pd.to_datetime(listings.list_date,errors='coerce')
        inds_day=inds[(inds.in_date<=day)&(inds.out_date.isna()|(inds.out_date>day))].sort_values('in_date').drop_duplicates('ts_code',keep='last').set_index('ts_code')
        f['industry']=inds_day.l1_code
        f['industry_name']=inds_day.l1_name
        valid=(f.obs_count_to_date>=252)&(f.adv20>=30_000_000)&(f.close_price>=2)&f.pit_name.notna()&~f.pit_name.str.contains('ST|退',case=False,na=True)&f.industry.notna()&f.is_suspended.eq(0)
        valid &= f.listed_date.le(day)
        f=f.loc[valid].copy()
        f=f.loc[f.cap20.rank(pct=True,method='average')>.3].copy()
        f['value']=1/f.pb.where(f.pb>0)
        f['lottery']=-f.max20
        f['liquidity_premium']=f.illiq60
        fin=financial_asof(clean,day)
        f=f.join(fin)
        f['earnings_event']=f.sue.where(f.profit_age.between(1,28))
        for field in ['profitability','investment','cash_quality','inventory_cycle']:
            f[field]=f[field].where((day-f[field+'_visible']).dt.days<=550)
        r=reports[(reports.known<day)&(reports.known>=day-pd.Timedelta(days=180))&reports.quarter.eq(str(day.year)+'Q4')].dropna(subset=['eps'])
        r=r.sort_values('known').drop_duplicates(['ts_code','org_name'],keep='last')
        rg=r.groupby('ts_code').eps.agg(['std','mean','count'])
        f['disagreement']=(-rg['std']/rg['mean'].abs().clip(lower=.1)).where(rg['count']>=3)
        md=pressure.index[pressure.index<=day-pd.Timedelta(days=3)]
        f['margin_recovery']=pressure.loc[md[-1]] if len(md) else np.nan
        d=div[(div.known<day)&div.end_date.str[:4].isin([str(day.year-i) for i in (1,2,3)])].copy()
        d['fiscal_year']=d.end_date.str[:4]
        f['payout']=(d.groupby('ts_code').fiscal_year.nunique()/3).reindex(f.index).fillna(0.)
        rd=rate_change.index[rate_change.index<=day-pd.Timedelta(days=2)]
        gd=gr.index[gr.index<=day-pd.Timedelta(days=2)]
        dr=rate_change.loc[rd[-1]] if len(rd) else np.nan
        # Duration is a registered valuation estimator, never a claimed contractual cashflow duration.
        f['real_rate']=-dr*np.log(f.pb.where(f.pb>0))
        # Fixed industry information mapping; no fitted market selection.
        mapping={'电子':'SPX','计算机':'SPX','通信':'SPX','汽车':'N225','机械设备':'N225','银行':'HSI','非银金融':'HSI','房地产':'HSI'}
        if len(gd):
            glob=gr.loc[gd[-1]]
            f['offshore']=f.industry_name.map(mapping).map(glob)
            # Within mapped industries, estimate heterogeneous transmission using lagged beta.
            f['offshore']=f.offshore*f.beta120
        else: f['offshore']=np.nan
        f['formation_date']=day
        f['foreign_source_cutoff']=day-pd.Timedelta(days=2)
        f['margin_source_cutoff']=day-pd.Timedelta(days=3)
        output.append(f.reset_index())
        universe_audit.append({'formation_date':day.strftime('%Y%m%d'),'eligible_count':len(f),
                               'industries':f.industry.nunique(),'delisted_later_count':int(listings.reindex(f.index).delist_date.ne('').sum())})
        if n%20==0: print('formation',n+1,len(formations),day.strftime('%Y%m%d'),len(f),flush=True)
    features=pd.concat(output,ignore_index=True).replace([np.inf,-np.inf],np.nan)
    cache=ResearchPanelCache(OUT/'cache')
    payload={'version':'emn52.features.v2.1','source_snapshots_hash':hashlib.sha256((OUT/'source_snapshots.json').read_bytes()).hexdigest(),
             'panel_refs_hash':hashlib.sha256((OUT/'stock_panel_cache_refs.json').read_bytes()).hexdigest(),
             'code_hash':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'start':START,'end':END,
             'fields':list(features),'cohort':'PIT mainboard upper70pct float cap; no static old pool'}
    loaded=cache.load_or_build(dataset_id='emn52_ready_features',request_payload=payload,builder=lambda:features,
                               optimize_dtypes=False,partition_by_date=False)
    assert digest(loaded.frame)==digest(features)
    write_json_utf8_atomic(OUT/'features_ref.json',json_safe({'request_payload':payload,'cache_info':loaded.cache_info,'rows':len(features),'hash':digest(features),'universe_audit':universe_audit}))
    profile.write(extra={'wall_seconds':time.perf_counter()-started,'rows':len(features),'source_count':len(frames)})
    print('FEATURES_READY',len(features),features.ts_code.nunique(),flush=True)
    return features

def load_features():
    ref=json.loads((OUT/'features_ref.json').read_text(encoding='utf-8'))
    def missing(): raise RuntimeError('Sealed feature cache missing; rerun build explicitly')
    loaded=ResearchPanelCache(OUT/'cache').load_or_build(dataset_id='emn52_ready_features',request_payload=ref['request_payload'],
                                                       builder=missing,optimize_dtypes=False,partition_by_date=False)
    assert digest(loaded.frame)==ref['hash']
    return loaded.frame

if __name__=='__main__': build()
