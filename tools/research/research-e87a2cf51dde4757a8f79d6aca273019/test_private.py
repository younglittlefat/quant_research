from pathlib import Path
import importlib.util,numpy as np,pandas as pd,pytest
from quant_research.core.experiment import EvidenceError
path=Path(__file__).with_name('provider.py');spec=importlib.util.spec_from_file_location('aer248_test',path);P=importlib.util.module_from_spec(spec);spec.loader.exec_module(P)
def test_erc_diagonal_and_scalar_relative_risk():
 s=np.diag([.0004,.000025,.0001]);w,r=P.erc_weights(s);assert np.allclose(w,[1/7,4/7,2/7],atol=1e-10);assert r['relative_rc_residual']<1e-8;scaled=w*.23;assert np.allclose(scaled*(s@scaled)/float(scaled@s@scaled),[1/3]*3)
def test_residual_full_window_zero_recent_window_not_zero():
 x=np.linspace(-.02,.02,63);e=np.sin(np.arange(63)*.37)*.003;y=np.column_stack([.0007+1.3*x+e,.0002-.7*x+np.cos(np.arange(63)*.17)*.002]);score,a,b,res=P.residual_scores(y,x);assert np.max(np.abs(res.sum(axis=0)))<1e-12;assert np.max(np.abs(res[-20:].sum(axis=0)))>.001;assert np.isfinite(score).all()
def test_amount_units_and_zero_return():
 v=np.array([[.1,0],[-.2,.1],[.1,-.1]]);a=np.array([[1,1],[9,2],[1,3]]);assert np.allclose(P.volume_scores(v,a),P.volume_scores(v,a*1000));assert np.allclose(P.volume_scores(v,a),[-7/11,-1/6])
def test_variance_budget_boundary():
 assert P.equity_budget(.04,.01)==pytest.approx(.075);assert P.equity_budget(.01,.04)==.3
 with pytest.raises(EvidenceError):P.equity_budget(0.,.04)
def test_cushion_raw_proxy_bound_and_recovery():
 v,peak,share=P.cushion_step(1.,1.,.3,[-.2,0]);assert v==pytest.approx(.94) and peak==1. and 0<share<.3
 v,peak,share=P.cushion_step(v,peak,share,[.7,.2]);assert v>1 and share==pytest.approx(.3)
 with pytest.raises(EvidenceError):P.cushion_step(1.,1.,.3,[np.nan,0])
 with pytest.raises(EvidenceError):P.cushion_step(1.,1.,.3,[-1.,0])
def test_fixed_phase_after_fallback_and_prefix():
 dates=pd.bdate_range('2020-01-01',periods=108);codes=list(dict.fromkeys(c for v in P.SOURCE_CODES.values() for c in v));codes+=['fixture%02d'%i for i in range(44-len(codes))];rng=np.random.default_rng(43);r=pd.DataFrame(rng.normal(0,.01,(108,44)),index=dates,columns=codes);r[P.TEN]*=.1;b=r*0.;b[P.TEN]=1.;o=pd.DataFrame(True,index=dates,columns=codes);eligible=pd.DataFrame(True,index=dates,columns=codes);eligible.loc[dates[82],P.TEN]=False;panels={'eligible':eligible,'amount':pd.DataFrame(1.,index=dates,columns=codes)}
 t,z=P.generate(b,r,o,P.KINDS[0],'information',panels);short,_=P.generate(b.iloc[:99],r,o,P.KINDS[0],'information',panels);assert short.equals(t.iloc[:99]);assert z.loc[82,'base_fallback'] and z.loc[82,'pending_selection'];assert z.loc[83,'selection_updated'];assert z.loc[102,'scheduled_reset'] and z.loc[102,'selection_updated'];assert np.all(t.sum(axis=1)<=1+1e-10)