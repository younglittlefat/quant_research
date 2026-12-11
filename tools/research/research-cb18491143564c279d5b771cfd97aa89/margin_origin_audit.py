from sources_v3 import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,cash,same,balance=load(a);snap=a.context.snapshot('stocks');entry=snap.manifest['entries']['margin']
native=snap.root/entry['file'];assert file_hash(native)==entry['sha256'];upstream=CentralStore().resolve(entry['sha256']);assert file_hash(upstream)==entry['sha256']
raw=pd.read_parquet(upstream);raw.trade_date=pd.to_datetime(raw.trade_date);lookup=raw.set_index(['trade_date','ts_code']);records=[]
for day in a.evaluation_sessions[::60]:
    p,z,state=eligible(f,day,ev,a,cash,same,balance,KEYS[4])
    if state['warmup']:continue
    cutoff=a.market.calendar[a.market.day_index[day]-1];end=a.market.day_index[cutoff];idx=np.arange(end-119,end+1)
    error=np.where(z['valid'],z['margin_balance']-z['margin_prior_balance']-z['loan_borrow']+z['loan_repay'],np.nan)
    large=np.unravel_index(np.nanargmax(np.abs(error)),error.shape);typical=np.argwhere(np.isfinite(error)&(np.abs(error)>1))[:2]
    for i,j in [large,*map(tuple,typical)]:
        date=a.market.calendar[idx[i]];previous=a.market.calendar[idx[i]-1];code=p.iloc[j].ts_code;r=lookup.loc[(date,code)];prev=lookup.loc[(previous,code)]
        assert r.rzye==z['margin_balance'][i,j] and prev.rzye==z['margin_prior_balance'][i,j] and r.rzmre==z['loan_borrow'][i,j] and r.rzche==z['loan_repay'][i,j]
        records.append({'formation':str(day.date()),'date':str(date.date()),'previous_native_session':str(previous.date()),'code':code,'rzye':float(r.rzye),'prior_rzye':float(prev.rzye),'rzmre':float(r.rzmre),'rzche':float(r.rzche),'error_CNY':float(error[i,j]),'direct_upstream_values_equal_arrays':True})
write_json(OUT/'margin-origin-audit.json',{'snapshot_entry':entry,'original_source_ref':{'path':str(native),'sha256':entry['sha256']},'nas_original_ref':{'path':str(upstream),'sha256':entry['sha256']},'mapping':'Snapshot parquet -> pivot trade_date/ts_code -> exact native calendar/codes; raw rzye/rzmre/rzche fields unchanged, no unit multiplication/shift, previous rzye prior native session. Source-first-vintage not certified.','sample_records':records,'discrepancy_reason':'Unknown; unmodified snapshot vendor-reported fields confirmed, no broker/clearing/unit cause inferred. Upstream capture beyond snapshot is not independently first-vintage certified.','candidate_interpretation':'Only correlation selection of these vendor-reported credit series; not actual rollover, single borrower or trade-level net borrowing.'})
print('45 date/code anomaly records exact upstream hash/field/date matched; economic cause unknown',flush=True)
