from common import *
import json,numpy as np,pandas as pd
from quant_research.core.admission import DecisionClock
CLOCK=DecisionClock(); l=MySQLResearchLedger(LANE,workspace=ROOT)
def known(f,d,code=None):
 z=f.loc[f.available_at.le(CLOCK.at(pd.DatetimeIndex([d]))[0])]
 if code is not None:z=z.loc[z.ts_code.eq(code)]
 return z.sort_values(["trade_date","available_at"]).drop_duplicates("trade_date",keep="last")
with session.session_scope(l) as timer,timer.stage("source_units_lookbacks_and_clock_without_targets"):
 r=pd.read_parquet(ART/"restored-originals/return-library44.parquet").set_index("trade_date");o=pd.read_parquet(ART/"restored-originals/observed-components44.parquet").set_index("trade_date");r.index=pd.to_datetime(r.index);o.index=pd.to_datetime(o.index);idx=r.loc["2021-07-01":"2023-12-29"].index;assert len(idx)==609 and len(r.columns)==44
 q=pd.read_parquet(ART/"restored-originals/snapshot-etf-quotes.parquet");q.trade_date=pd.to_datetime(q.trade_date);basic=pd.read_parquet(ART/"restored-originals/etf-basic.parquet");codes=["510300.SH","510500.SH","512100.SH","510880.SH","515000.SH","159919.SZ","159922.SZ","515210.SH","512170.SH","511260.SH"];assets={}
 for c in codes:
  z=q.loc[q.ts_code.eq(c)&q.trade_date.isin(idx)];assets[c]={"identity":basic.loc[basic.ts_code.eq(c)].astype(str).to_dict("records"),"quote_rows":len(z),"observed_days":int(o[c].reindex(idx).fillna(False).sum()),"missing_returns":int(r[c].reindex(idx).isna().sum()),"missing_or_nonpositive":{f:int((~np.isfinite(z[f])|z[f].le(0)).sum()) for f in ["raw_open","raw_close","raw_volume","raw_amount"]},"lot_close_min":float(z.raw_close.min()*100),"lot_close_max":float(z.raw_close.max()*100)}
 source={};rows=[]
 for key in ["valuation","margin","pmi_initial","shares"]:
  f=pd.read_parquet(ART/"restored-originals"/(key+".parquet"));f.available_at=CLOCK.publications(f.available_at)
  if key=="pmi_initial":
   f.release_at=CLOCK.publications(f.release_at);f=f.sort_values("available_at");source[key]={"ref":ref(ART/"restored-originals"/(key+".parquet")),"distinct_months":f.loc[f.available_at.between(CLOCK.at(idx)[0]-pd.Timedelta(days=100),CLOCK.at(idx)[-1]),"month"].nunique(),"units":"PMI diffusion index points, first releases; change is monthly pp, not surprise","sample":f[["month","pmi","release_at","available_at"]].head(4).astype(str).to_dict("records")};continue
  f.trade_date=pd.to_datetime(f.trade_date).dt.normalize();source[key]={"ref":ref(ART/"restored-originals"/(key+".parquet")),"rows":len(f),"columns":list(f.columns),"sample":f.head(2).astype(str).to_dict("records")};local=[]
  for d in idx:
   good=True;parts={}
   if key=="valuation":
    for c in ["000300.SH","000905.SH"]:
     z=known(f,d,c);last=z.iloc[-1] if len(z) else None;valid=len(z)>=21 and last is not None and 0<=(d-last.trade_date).days<=10 and 0<=(CLOCK.at(pd.DatetimeIndex([d]))[0]-last.available_at).total_seconds()<=864000 and np.isfinite(z.tail(21)[["pe_ttm","pb"]].to_numpy()).all() and z.tail(21)[["pe_ttm","pb"]].gt(0).all().all();good=good and valid;parts[c]={"known_rows":len(z),"valid":bool(valid),"underlying":str(last.trade_date.date()) if last is not None else None,"available_at":str(last.available_at) if last is not None else None}
   elif key=="margin":
    z=known(f,d);last=z.iloc[-1] if len(z) else None;valid=len(z)>=21 and last is not None and 0<=(d-last.trade_date).days<=10 and 0<=(CLOCK.at(pd.DatetimeIndex([d]))[0]-last.available_at).total_seconds()<=864000 and np.isfinite(z.tail(21)[["rzye","rqye","rzmre","rzche"]].to_numpy()).all() and z.tail(21).rzye.gt(0).all() and z.tail(21).rqye.ge(0).all();good=bool(valid);parts={"known_rows":len(z),"underlying":str(last.trade_date.date()) if last is not None else None,"available_at":str(last.available_at) if last is not None else None}
   else:
    for c in ["159919.SZ","510300.SH"]:
     z=known(f,d,c).set_index("trade_date");last=z.iloc[-1] if len(z) else None;ds=z.index.intersection(q.loc[q.ts_code.eq(c),"trade_date"]).sort_values()[-20:];valid=len(ds)==20 and np.isfinite(z.loc[ds,"total_share"]).all() and z.loc[ds,"total_share"].gt(0).all() and 0<=(d-ds[-1]).days<=10 and 0<=(CLOCK.at(pd.DatetimeIndex([d]))[0]-z.loc[ds[-1],"available_at"]).total_seconds()<=864000;good=good and valid;parts[c]={"paired20":len(ds),"valid":bool(valid),"underlying":str(ds[-1].date()) if len(ds) else None}
   local.append({"date":str(d.date()),"valid":bool(good),"parts":parts})
  write_json(ART/(key+"-source-clock.json"),local);source[key].update(valid_days=sum(x["valid"] for x in local),first=next((x["date"] for x in local if x["valid"]),None),clock_ref=ref(ART/(key+"-source-clock.json")))
 value={"return_columns":44,"quote_codes":q.ts_code.nunique(),"contract_quote_intersection":len(set(r.columns)&set(q.ts_code)),"old_precheck28_not_permission":True,"index":"trade_date columns explicitly indexed, never RangeIndex","assets":assets,"sources":source,"candidate_targets_or_returns_computed":False,"timing_and_units":"Each retained available_at cutoff23:59AsiaShanghai applied. Valuation PE/PB dimensionless ratio is price-cancelled aggregate proxy, not audited ROE; margin rqye/total monetarybalances is composition, not shortflow/shares; ETF raw_volume100share lots and total_share10000shares to verify in original contract, turnoverfraction100*volume/(10000*shares); PMI monthly firstreleased diffusion changes not surprise. Retained-vintage/PIT limits remain."}
 write_json(ART/"draft-source-audit.json",value);print(json.dumps({"ref":ref(ART/"draft-source-audit.json"),"assets":{c:{k:v[k] for k in ["quote_rows","observed_days","missing_returns","lot_close_min","lot_close_max"]} for c,v in assets.items()},"source_validity":{k:{"valid_days":v.get("valid_days"),"first":v.get("first"),"months":v.get("distinct_months")} for k,v in source.items()}},ensure_ascii=False))
