from common import load,CODE
import numpy as np
P=load('lot_boundary',CODE/'provider_lot.py')
def test_matched_final_cap_can_destroy_raw_lot_and_projection_restores():
 vb,vg,c=.0001,.04,.001;k=.00249;a0=P.gold_fraction(vb,vg,0);v=lambda a:(1-a)**2*vb+a*a*vg+2*a*(1-a)*c
 assert a0>=k and a0*min(1,np.sqrt(vb/v(a0)))<k
 a,reason=P.feasible_gold_fraction(vb,vg,c,k,0);assert a>0 and a*min(1,np.sqrt(vb/v(a)))>=k-1e-14

def test_zero_and_empty_feasible_keep_base():
 assert P.feasible_gold_fraction(0,.1,0,.1,0)[0]==0
 assert P.feasible_gold_fraction(.0001,10.,0,.9,0)[0]==0
 assert P.feasible_gold_fraction(.01,.01,.01,.1,.01)[0]==0
 assert P.feasible_gold_fraction(.01,.1,np.nan,.1,0)[0]==0

def test_real_objective_contains_zero_and_never_increases_base_variance():
 for c in (-.001,0,.001):
  vb,vg,k=.0001,.04,.008;a,_=P.feasible_gold_fraction(vb,vg,c,k,c);v=(1-a)**2*vb+a*a*vg+2*a*(1-a)*c
  assert 0<=a<=1 and v<=vb+1e-12
  if a>0:assert a*min(1,np.sqrt(vb/v))>=k-1e-14
