from common import *
import numpy as np,ast,pytest
p=provider()
import multi_control_evaluation as m
from quant_research.core.experiment import EvidenceError

def test_nonzero_leg_cost_and_projection():
 assert p.nominal_cost([0,0],1)==0 and p.nominal_cost([.2,.2],0)==0
 assert abs(p.nominal_cost([.2,.2],1)-.00028)<1e-12
 w=p.project([1,10,100],.1,.6);assert abs(w.sum()-1)<1e-10 and w.min()>=.1-1e-12 and w.max()<=.6+1e-12

def test_rc_diagonal_and_singular_fallback():
 z=p.rc_balance(np.diag([1.,4.,9.]));assert z is not None
 w,res=z;assert res<1e-10 and np.allclose(w,[6/11,3/11,2/11],atol=1e-6)
 assert p.rc_balance(np.ones((3,3))) is None

def test_original_scientific_activity_and_gates_ast_identical():
 old=ast.parse((ROOT/'tools/aer_development_evaluation.py').read_text(encoding='utf-8'));new=ast.parse((CODE/'multi_control_evaluation.py').read_text(encoding='utf-8'))
 def assignments(tree,name):return [ast.dump(n,include_attributes=False) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)]
 for name in ('activity','target_passed','gates','implementation','feasibility','passed','scenarios','identities'):assert assignments(old,name)==assignments(new,name),name
 for name in ('target_activity','required_sleeve_feasibility','required_sleeve_participation'):
  a=next(n for n in old.body if isinstance(n,ast.FunctionDef) and n.name==name);b=next(n for n in new.body if isinstance(n,ast.FunctionDef) and n.name==name);assert ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False)

def test_additional_control_is_required(monkeypatch):
 mandate=read_json(ART/'contract.json');providers={'deployed':mandate['benchmarks']['deployed'],'information':{'id':'candidate'},'matched':{'id':'primary'},'fixed':{'id':'extra'}}
 plan={'trial_id':'fixture','comparison_protocol':'descriptive_comparison_v1','kind':'diagnostic','stage':'development','candidate':providers['information'],'controls':{k:providers[k] for k in ('matched','fixed')}}
 class Ledger:
  def status(self):return {'state':{'trials':{'fixture':plan}}}
 refs=[{'sha256':file_hash(x)} for x in (CODE/'multi_control_evaluation.py',Path(m.effectiveness.__code__.co_filename),Path(m.account_pnl.__code__.co_filename))]
 req={'mandate':mandate,'data_refs':refs};monkeypatch.setattr(m,'request_for',lambda *args:req)
 assert m.descriptive_request(Ledger(),ROOT,mandate,providers,plan,'matched')==req
 with pytest.raises(EvidenceError):m.descriptive_request(Ledger(),ROOT,mandate,{k:v for k,v in providers.items() if k!='fixed'},plan,'matched')


def test_rc_invariant_to_daily_covariance_unit_scale():
 a=p.rc_balance(np.diag([1.,4.,9.]))[0];b=p.rc_balance(np.diag([1.,4.,9.])*1e-4)[0]
 assert np.allclose(a,b,atol=1e-7)


def test_daily_covariance_utility_does_not_gain_an_extra_252(monkeypatch):
 import pandas as pd
 columns=[p.TEN,p.CN,*p.SECTORS];dates=pd.bdate_range('2020-01-01',periods=64);rng=np.random.RandomState(4)
 returns=pd.DataFrame(rng.normal(0,.005,(64,len(columns))),index=dates,columns=columns);returns[p.SECTORS[0]]*=2
 observed=returns.notna();base=returns*0;base[p.TEN]=.5;base[p.CN]=.5
 old=np.array([.35,.13,.13,.13,.13,.13]);desired=np.repeat(1/6,6);counter=[0]
 def optimum(cov):
  counter[0]+=1;return old.copy() if counter[0]==1 else desired.copy()
 monkeypatch.setattr(p.PARENT,'_sector_minvar',optimum)
 _,receipt=p.generate(base,returns,observed,p.KINDS[0]);row=receipt.iloc[-1]
 assert 0<row.risk_utility_proxy<row.nominal_update_cost<row.risk_utility_proxy*252
 assert row.selected=='retain' and not row.updated


def test_style_first_positive_gross_initializes_half_then_single_delta(monkeypatch):
 import pandas as pd
 dates=pd.bdate_range('2020-01-01',periods=85);rng=np.random.RandomState(11)
 returns=pd.DataFrame({p.CN:rng.normal(0,.02,85),p.MID:np.repeat(.01,85),p.RED:np.zeros(85)},index=dates);observed=returns.notna();base=returns*0;base.loc[dates[83]:,p.CN]=1.
 monkeypatch.setattr(p.PARENT,'ols',lambda *args:(0.,0.))
 _,receipt=p.generate(base,returns,observed,p.KINDS[1]);zero,first,later=receipt.iloc[82],receipt.iloc[83],receipt.iloc[84]
 assert zero.mid_share==.5 and not zero.updated and zero.nominal_update_cost==0
 assert first.mid_share==.5 and not first.updated
 assert later.mid_share==.7 and later.updated
 assert abs(later.opportunity_proxy-.04)<1e-12 and abs(later.nominal_update_cost-.00028)<1e-12