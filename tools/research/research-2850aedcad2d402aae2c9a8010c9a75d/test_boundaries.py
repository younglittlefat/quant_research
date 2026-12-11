import json,numpy as np,pandas as pd
import provider as P
from common import ART,read_json,load,CODE

def records(delta=0):
 return [{'period':m,'available_at':a,'source_sha256':m,'values':{'china':c,'worldwide':w}} for m,a,c,w in [('2021-12','2022-01-15T00:00:00Z',20,100),('2022-01','2022-02-15T00:00:00Z',20+delta,100)]]

def test_semiconductor_cutoff_zero_and_missing_adjacent():
 p={'semiconductor':records(1)};assert not P.source_signal(P.KINDS[0],pd.Timestamp('2022-02-14'),p,None)[0]
 ok,s,m=P.source_signal(P.KINDS[0],pd.Timestamp('2022-02-15'),p,None);assert ok and s['information'][P.SEMI]==1 and s['matched'][P.SEMI]==0 and m['prior_period']=='2021-12'
 assert P.source_signal(P.KINDS[0],pd.Timestamp('2022-02-15'),{'semiconductor':records()},None)[1]['information'][P.SEMI]==0
 p['semiconductor'][0]['period']='2021-11';assert not P.source_signal(P.KINDS[0],pd.Timestamp('2022-02-15'),p,None)[0]

def test_semiconductor_denominator():
 r=records();r[-1]['values']['worldwide']=0;assert not P.source_signal(P.KINDS[0],pd.Timestamp('2022-02-15'),{'semiconductor':r},None)[0]

def navpanels():
 ds=pd.bdate_range('2022-02-01',periods=24);rs=[]
 for c in (P.CN,P.BROAD):
  for i,d in enumerate(ds):
   if c==P.BROAD and i==22:continue
   rs.append({'ts_code':c,'trade_date':d,'available_at':str(d.date())+' 20:00:00','nav':1})
 return ds,{'shares':P.source_frame(pd.DataFrame(rs)),'close':pd.DataFrame({P.CN:1.1,P.BROAD:1.},index=ds)}

def test_nav_common20_pairing_positive_and_age():
 ds,p=navpanels();ok,s,m=P.source_signal(P.KINDS[1],ds[-1],p,None);assert ok and s['matched'][P.CN]<s['matched'][P.BROAD];assert m['source_last_underlying']==str(ds[-1].date())
 p['shares'].loc[p['shares'].trade_date.eq(ds[-3]),'nav']=0;assert not P.source_signal(P.KINDS[1],ds[-1],p,None)[0]

def test_shibor_nonoverlap_sample_std_zero_and_age():
 ds=pd.bdate_range('2022-01-03',periods=64);rates=np.r_[2.,2.+np.cumsum(np.r_[np.zeros(42),np.tile([.1,-.1],11)[:21]])];p={'shibor':P.source_frame(pd.DataFrame({'trade_date':ds,'available_at':[str(d.date())+' 20:00:00' for d in ds],'rate_on':rates}))};ok,s,m=P.source_signal(P.KINDS[2],ds[-1],p,None);assert ok and abs(m['previous42_quote_change_std_pp'])<1e-12 and m['recent21_quote_change_std_pp']>0 and s['information'][P.FIVE]==1
 p['shibor'].rate_on=2.;assert P.source_signal(P.KINDS[2],ds[-1],p,None)[1]['information'][P.TEN]==1;assert not P.source_signal(P.KINDS[2],ds[-1]+pd.Timedelta(days=8),p,None)[0]

def test_gold_condition_keeps_bad_gold_days_and_sample_minimum():
 ds=pd.bdate_range('2022-01-03',periods=63);r=pd.DataFrame({P.TEN:np.r_[np.repeat(-.01,20),np.repeat(.01,43)],P.GOLD:np.r_[np.repeat(-.001,20),np.repeat(-.002,43)]},index=ds);ok,s,m=P.source_signal(P.KINDS[3],ds[-1],{},r);assert ok and m['GOLD_conditional_mean']<0 and s['information'][P.GOLD]==1 and s['matched'][P.GOLD]==0;r[P.TEN]=.01;assert not P.source_signal(P.KINDS[3],ds[-1],{},r)[0]

def test_reversal_allnegative_and_deterministic_ties():
 ds=pd.bdate_range('2022-01-03',periods=63);r=pd.DataFrame({c:-.01 for c in P.COMMODITIES},index=ds);ok,s,_=P.source_signal(P.KINDS[4],ds[-1],{},r);assert ok and all(v<0 for v in s['matched'].values()) and sorted(s['information'],key=lambda c:(-s['information'][c],c))[0]==min(P.COMMODITIES)

def test_full_risk_cap_and_role_analysis_branches():
 c=np.diag([1.,4.]);b=np.array([1.,0]);w,f,v=P.risk_cap(b,np.array([.5,.5]),c);assert f<1 and w@c@w<=v+1e-12
 m=read_json(ART/'private-role-map.json');a=load('analysis_boundary_check',CODE/'analyze.py');assert set(a.NOTES)==set(P.KINDS)==set(m['roles']);assert all(set(P.ROLES[k])==set(m['required'][k])==set(m['per_role_empty_or_holding_reasons'][k]) for k in P.KINDS)
 for k in P.KINDS:assert a.judgment_change(k,lambda r:[0,0,0],str)


def test_decimal_equal_ratio_and_older_report_arrives_late():
 r=records();r[0]['values']={'china':'0.1','worldwide':'0.3'};r[1]['values']={'china':'0.2','worldwide':'0.6'};r.append({'period':'2021-11','available_at':'2022-02-16T00:00:00Z','source_sha256':'old','values':{'china':'1','worldwide':'2'}})
 ok,s,m=P.source_signal(P.KINDS[0],pd.Timestamp('2022-02-16'),{'semiconductor':r},None);assert ok and s['information'][P.SEMI]==0 and s['matched'][P.SEMI]==1 and m['source_period']=='2022-01' and m['source_age_days']>0 and m['source_report_month_age_days']==16
