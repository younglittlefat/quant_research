import json,numpy as np,pandas as pd
import provider as P
from common import ART,read_json

def valuation_frame(missing=False,bad=False):
 ds=pd.bdate_range('2022-02-01',periods=23);rows=[]
 for c in ('000300.SH','000905.SH'):
  for j,d in enumerate(ds):
   if missing and c=='000905.SH' and j==21:continue
   rows.append({'ts_code':c,'trade_date':d,'available_at':str(d.date())+' 20:00:00','pe_ttm':20+j,'pb':2+j/100})
 f=P.source_frame(pd.DataFrame(rows))
 if bad:f.loc[f.ts_code.eq('000300.SH')&f.trade_date.eq(ds[-3]),'pe_ttm']=-1
 return ds[-1],f

def test_valuation_common_underlying_dates():
 d,f=valuation_frame(missing=True);ok,_,m=P.source_signal(P.KINDS[1],d,{'valuation':f});assert ok;z=json.loads(m['source_statistics']);assert z[P.CN]['first_underlying']==z[P.MID]['first_underlying'] and z[P.CN]['last_underlying']==z[P.MID]['last_underlying']

def test_invalid_valuation_inside_common21_not_dropped():
 d,f=valuation_frame(bad=True);assert not P.source_signal(P.KINDS[1],d,{'valuation':f})[0]

def test_pmi_original_age45_and_missing_month():
 f=P.source_frame(pd.DataFrame({'month':['2022-01','2022-02'],'pmi':[50.,51.],'available_at':['2022-01-31 09:00:00','2022-02-28 09:00:00'],'release_at':['2022-01-31 09:00:00','2022-02-28 09:00:00']}));assert P.source_signal(P.KINDS[3],pd.Timestamp('2022-04-13'),{'pmi_initial':f})[0];assert not P.source_signal(P.KINDS[3],pd.Timestamp('2022-04-14'),{'pmi_initial':f})[0];f.loc[1,'month']='2022-03';assert not P.source_signal(P.KINDS[3],pd.Timestamp('2022-03-01'),{'pmi_initial':f})[0]

def test_share_units_common_date_pairing():
 ds=pd.bdate_range('2022-02-01',periods=22);rows=[]
 for c in (P.CN,P.BROAD):
  for j,d in enumerate(ds):
   if c==P.BROAD and j==20:continue
   rows.append({'ts_code':c,'trade_date':d,'available_at':str(d.date())+' 20:00:00','total_share':100. if c==P.CN else 200.})
 f=P.source_frame(pd.DataFrame(rows));v=pd.DataFrame({P.CN:1000.,P.BROAD:1000.},index=ds);ok,s,m=P.source_signal(P.KINDS[4],ds[-1],{'shares':f,'volume':v});assert ok;z=json.loads(m['source_statistics']);assert abs(z[P.CN]['turnover_fraction_mean20']-.1)<1e-12 and abs(z[P.BROAD]['turnover_fraction_mean20']-.05)<1e-12;assert max(s['information'],key=s['information'].get)==P.BROAD

def synthetic_base():
 ds=pd.bdate_range('2022-01-03',periods=70);cs=list(P.DOM)+[P.TEN];b=pd.DataFrame(0.,index=ds,columns=cs);b[P.TEN]=1.;b.loc[ds[62],P.TEN]=0.;b.loc[ds[62],P.BROAD]=1.;b.loc[ds[64],P.TEN]=0.;b.loc[ds[64],P.RED]=1.;r=pd.DataFrame(np.random.default_rng(719).normal(0,.01,(70,len(cs))),index=ds,columns=cs);o=r.notna();panels={'eligible':o};return ds,b,r,o,panels

def test_domestic_zero_budget_and_positive_subset_mean():
 ds,b,r,o,p=synthetic_base();t,rr=P.generate(b,r,o,P.KINDS[0],'information',p);row=rr.loc[rr.formation_date.eq(ds[64])].iloc[0];raw=json.loads(row.raw_weights);assert raw[P.BROAD]==.5 and raw[P.RED]==.5 and row.domestic_positive_base_observations==2;assert t.loc[ds[63]].equals(b.loc[ds[63]]) and not bool(rr.loc[rr.formation_date.eq(ds[63]),'base_fallback'].iloc[0]);fixed,_=P.generate(b,r,o,P.KINDS[0],'fixed_cn',p);assert fixed.loc[ds[63],P.BROAD]>0

def test_domestic_historical_leg_source_needed():
 ds,b,r,o,p=synthetic_base();p['eligible'].loc[ds[64],'515000.SH']=False;t,rr=P.generate(b,r,o,P.KINDS[0],'information',p);assert rr.loc[rr.formation_date.eq(ds[64]),'base_fallback'].iloc[0] and t.loc[ds[64]].equals(b.loc[ds[64]])

def test_full_role_and_analysis_kind_mapping():
 m=read_json(ART/'private-role-map.json');assert set(m['roles'])==set(m['analysis_kind_mapping'])==set(P.KINDS);assert all(set(m['roles'][k])==set(P.ROLES[k])==set(m['required'][k])==set(m['per_role_empty_or_holding_reasons'][k]) for k in P.KINDS);assert all(P.REQUIRED[k]['fixed']=={c:'holding' for c in P.FOCUS[k]} for k in P.KINDS[1:])
