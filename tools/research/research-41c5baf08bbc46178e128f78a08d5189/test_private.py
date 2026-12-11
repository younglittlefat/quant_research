"""Necessary causal, pairing and state boundary checks."""
from pathlib import Path
import importlib.util,numpy as np,pandas as pd,pytest
spec=importlib.util.spec_from_file_location('aer249_test',Path(__file__).with_name('provider.py'));P=importlib.util.module_from_spec(spec);spec.loader.exec_module(P)
def source(rows):return P.source_frame(pd.DataFrame(rows))
def test_fx_old_endpoint_not_replaced_by_new_release_and_seven_day_age():
 x=source([{'trade_date':'2020-01-01','available_at':'2020-01-02 08:00','ts_code':'USDCNH.FXCM','mid_close':7.},{'trade_date':'2020-01-02','available_at':'2020-01-10 08:00','ts_code':'USDCNH.FXCM','mid_close':9.}]);assert P.fx_endpoint(x,pd.Timestamp('2020-01-03')).mid_close==7.;assert P.fx_endpoint(x,pd.Timestamp('2020-01-09')) is None;assert P.fx_endpoint(x,pd.Timestamp('2020-01-10')) is None

def test_nav_underlying_price_pair_and_twenty_valid_pairs():
 dates=pd.bdate_range('2020-01-01',periods=21);rows=[]
 for c in (P.CN,P.OTHER):
  for d in dates[:20]:rows.append({'trade_date':d,'available_at':str(d.date())+' 20:00','ts_code':c,'nav':10.})
 close=pd.DataFrame({P.CN:10.1,P.OTHER:10.2},index=dates);close.loc[dates[-1],P.CN]=100.;z=source(rows);ok,s,m=P.source_signal(P.KINDS[2],dates[-1],None,None,{'shares':z,'close':close});assert ok;assert m['paired_premiums'][P.CN]==pytest.approx(.01);assert s[P.CN]>s[P.OTHER];ok,_,_=P.source_signal(P.KINDS[2],dates[18],None,None,{'shares':z,'close':close});assert not ok

def test_real_rate_negative_zero_and_percentage_point_difference():
 dates=pd.bdate_range('2020-01-01',periods=21);z=source([{'trade_date':d,'available_at':str(d.date())+' 20:00','y10_real':0. if i==0 else -1.} for i,d in enumerate(dates)]);ok,s,m=P.source_signal(P.KINDS[3],dates[-1],None,None,{'treasury':z});assert ok and s[P.GOLD]==1. and m['real_rate_delta_pp']==-1.

def fixture():
 dates=pd.bdate_range('2020-01-01',periods=108);codes=list(dict.fromkeys(c for v in P.SOURCE_CODES.values() for c in v))+['fixture%02d'%i for i in range(38)];rng=np.random.default_rng(43);r=pd.DataFrame(rng.normal(0,.01,(108,44)),index=dates,columns=codes);r[P.TEN]*=.1;b=r*0.;b[P.TEN]=1.;o=pd.DataFrame(True,index=dates,columns=codes);e=pd.DataFrame(True,index=dates,columns=codes);e.loc[dates[82],P.TEN]=False;return dates,r,b,o,{'eligible':e}

def test_initial_erc_not_reestimated_on_pending_recovery_exact_rolling():
 dates,r,b,o,p=fixture();_,fixed=P.generate(b,r,o,P.KINDS[0],'information',p);_,roll=P.generate(b,r,o,P.KINDS[0],'matched',p);assert fixed.selection_updated.fillna(False).sum()==1;assert fixed.loc[82,'base_fallback'] and fixed.loc[82,'pending_selection'];assert not fixed.loc[83,'selection_updated'];assert fixed.loc[62,'raw_weights']==fixed.loc[83,'raw_weights'];assert roll.loc[83,'selection_updated'] and roll.loc[102,'selection_updated'];short,_=P.generate(b.iloc[:99],r,o,P.KINDS[0],'information',p);full,_=P.generate(b,r,o,P.KINDS[0],'information',p);assert short.equals(full.iloc[:99])

def test_no_gold_selection_preserves_twenty_session_phase(monkeypatch):
 dates,r,b,o,p=fixture();p['eligible'].loc[dates[82],P.TEN]=True
 monkeypatch.setattr(P,'source_signal',lambda *args:(True,{P.GOLD:float(args[1]>dates[62])},{}));t,z=P.generate(b,r,o,P.KINDS[3],'information',p);assert t.loc[dates[63],P.GOLD]==0.;assert t.loc[dates[81],P.GOLD]==0.;assert t.loc[dates[82],P.GOLD]>0

def test_erc_diagonal_relative_contribution_and_full_cap():
 s=np.diag([.0004,.000025,.0001]);w,m=P.erc_weights(s);assert np.allclose(w,[1/7,4/7,2/7]);assert m['relative_rc_residual']<1e-8;t,f,c=P.risk_cap(np.array([0.,1.,0.]),w,s);assert t.sum()<=1 and float(t@s@t)<=c+1e-12

def test_receipt_json_encoding_keeps_targets_and_public_hash(monkeypatch):
 from quant_research.runner import frame_identity
 spec=importlib.util.spec_from_file_location('aer249_receipt_test',Path(__file__).with_name('provider-v2.py'));V=importlib.util.module_from_spec(spec);spec.loader.exec_module(V);dates,r,b,o,p=fixture();signal=lambda *args:(True,{P.GOLD:1.},{'source_available_at':{'left':'2020-01-01 20:00','right':'2020-01-02 20:00'},'source_valid_count':{'left':21,'right':21}});monkeypatch.setattr(P,'source_signal',signal);monkeypatch.setattr(V,'source_signal',signal);a,old=P.generate(b,r,o,P.KINDS[3],'information',p);z,new=V.generate(b,r,o,V.KINDS[3],'information',p);assert a.equals(z)
 with pytest.raises(TypeError):frame_identity(old)
 assert len(frame_identity(new))==64 and isinstance(new.loc[62,'source_available_at'],str)
