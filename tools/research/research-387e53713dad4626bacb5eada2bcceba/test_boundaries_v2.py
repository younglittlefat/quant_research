from common import provider
import numpy as np,pandas as pd
P=provider()
def test_external_preserves_budget_and_same_hard_boundary():
 for u in (.5,.75):
  assert P.external_q(u,-.0025,.01,'matched')==.25
  assert P.external_q(u,-.00249,.01,'matched')==u
  assert P.external_q(u,-.0025,.01,'information')==P.external_q(u,0,.01,'midpoint')
  assert .25<=P.external_q(u,-100,.01,'information')<=u
  assert .25<=P.external_q(u,100,.01,'information')<=u
 assert P.external_q(.1,0,.01,'information')==.1

def test_gmv_cross_only_and_zero_denominator():
 assert np.isclose(P.gold_fraction(.04,.01,0),.8)
 assert P.gold_fraction(0,0,0)==0
 assert 0<=P.gold_fraction(.04,.01,-.015)<=1
 b=np.array([.7,.3,0]);g=np.array([0,0,1]);S=np.array([[.04,.01,.003],[.01,.02,-.001],[.003,-.001,.01]])
 vb=float(b@S@b);assert vb!=float(b@np.diag(np.diag(S))@b)
 raw=(1-P.gold_fraction(vb,.01,0))*b+P.gold_fraction(vb,.01,0)*g;t,_,ceiling=P.risk_cap(b,raw,S);assert float(t@S@t)<=ceiling+1e-12

def test_action_known_and_occurred_cutoffs():
 a={'actions_cash_events':[{'ts_code':P.CN,'ex_date':'2022-01-02','known_date':'2022-01-04'},{'ts_code':P.GOLD,'ex_date':'2022-01-01','known_date':'2021-12-31'}],'actions_share_actions':[]}
 assert P.action_excluded(a,P.CN,pd.Timestamp('2022-01-03'))==set()
 assert P.action_excluded(a,P.CN,pd.Timestamp('2022-01-04'))=={pd.Timestamp('2022-01-02')}
 assert P.action_excluded(a,P.GOLD,pd.Timestamp('2021-12-31'))==set()
