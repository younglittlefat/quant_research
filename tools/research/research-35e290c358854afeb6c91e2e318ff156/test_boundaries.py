from common import *
import numpy as np,pandas as pd,pytest
P=provider()
def test_maxdiv_diagonal_and_erc_risk_budget():
 S=np.diag([.01,.0001,.0025]);w,m=P.maxdiv_weights(S);iv=1/np.sqrt(np.diag(S));iv/=iv.sum();assert np.allclose(w,iv,atol=1e-7)
 e,_=P.erc_weights(S);rc=e*(S@e)/(e@S@e);assert np.max(abs(rc-1/3))<1e-8

def test_minimax_geometry_and_negative_loss():
 w,m=P.minimax_weights(np.array([[-.1,.02],[.02,-.1]]));assert np.allclose(w,[.5,.5],atol=1e-8);assert abs(m['max_loss']-.04)<1e-8
 w,m=P.minimax_weights(np.array([[.01,.02],[.01,.03]]));assert m['max_loss']<0;assert np.allclose(w,[0,1])

def test_zero_variance_rejected():
 with pytest.raises(Exception):P.maxdiv_weights(np.zeros((3,3)))

def shares_fixture():
 ds=pd.bdate_range('2022-02-16',periods=5);r=pd.DataFrame({P.MID:[0,.01,.02,-.01,.01]},index=ds);s=pd.DataFrame({'trade_date':ds,'ts_code':P.MID,'total_share':[100,100,200,202,204],'available_at':[str(x.date())+' 20:00:00' for x in ds],'flow_fraction':0.});return ds,r,P.source_frame(s)

def test_split_raw_share_direction_and_no_double_adjust():
 ds,r,s=shares_fixture();a=[{'ts_code':P.MID,'effective_date':str(ds[2].date()),'known_date':str(ds[1].date()),'ratio':2.,'status':'confirmed'}];z=P.adjusted_share_intervals(s,r,a,P.MID,ds[-1]);assert abs(z.loc[ds[2],'y'])<1e-12;assert abs(z.loc[ds[3],'y']-np.log(1.01))<1e-12;assert np.isclose(z.loc[ds[2],'x'],np.log1p(.02));assert z.loc[ds[2],'previous_date']==ds[1]

def test_missing_official_share_interval_is_excluded():
 ds,r,s=shares_fixture();s=s.loc[s.trade_date.ne(ds[1])];z=P.adjusted_share_intervals(s,r,[],P.MID,ds[-1]);assert ds[2] not in z.index

def test_unknown_action_excludes_affected_interval():
 ds,r,s=shares_fixture();a=[{'ts_code':P.MID,'effective_date':str(ds[2].date()),'known_date':str((ds[-1]+pd.Timedelta(days=1)).date()),'ratio':2.,'status':'confirmed'}];z=P.adjusted_share_intervals(s,r,a,P.MID,ds[-1]);assert ds[2] not in z.index

def test_macro_15_endpoint_does_not_see_same_day_20_publication():
 ds=pd.bdate_range('2022-03-01',periods=3);r=pd.DataFrame({P.GOLD:0.,P.ENERGY:0.},index=ds);t=P.source_frame(pd.DataFrame({'trade_date':[ds[0]-pd.Timedelta(days=1),ds[0],ds[1]],'available_at':[str((ds[0]-pd.Timedelta(days=1)).date())+' 20:00:00',str(ds[0].date())+' 20:00:00',str(ds[1].date())+' 20:00:00'],'y10_real':[1.,2.,3.],'breakeven_10y':[2.,2.5,2.]}));f,e=P.rate_intervals(t,r);assert e[0]['real10_pp']==1.;assert f.loc[ds[1],'real_delta']==1.;assert pd.Timestamp(f.loc[ds[1],'right_publication'])<pd.Timestamp(f.loc[ds[1],'right_cutoff'])

def test_compression_preserves_other_budget_and_matched_exact():
 ds=pd.bdate_range('2021-07-01',periods=80);cols=sorted(set(P.DOM)|set(P.SOURCE_CODES[P.KINDS[0]])|{'513100.SH'});rng=np.random.default_rng(21);r=pd.DataFrame(rng.normal(0,.01,(80,len(cols))),index=ds,columns=cols);b=r*0.;b['510500.SH']=.4;b['513100.SH']=.6;o=b*0.+True;panels={'eligible':pd.DataFrame(True,index=ds,columns=cols)};t,rr=P.generate(b,r,o,P.KINDS[0],'information',panels);m,mr=P.generate(b,r,o,P.KINDS[0],'matched',panels);assert m.equals(b);ready=rr.risk_ready;raw=rr.loc[ready,'raw_weights'].map(__import__('json').loads);assert all(x[P.BROAD]==.4 and x['513100.SH']==.6 and '510500.SH' not in x for x in raw);assert rr.loc[ready,'raw_vs_base_l1'].eq(.8).all();assert (t.sum(axis=1)<=1+1e-12).all()
