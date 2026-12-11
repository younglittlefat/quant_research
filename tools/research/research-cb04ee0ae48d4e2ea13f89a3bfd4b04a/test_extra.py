from common import *
import numpy as np,pandas as pd
P=load('aer247_extra_test',CODE/'provider-extra.py')
def fixture():
 codes=sorted({P.CN,*[c for x in P.SOURCE_CODES.values() for c in x]});dates=pd.bdate_range('2021-01-01',periods=170);rng=np.random.RandomState(9);r=pd.DataFrame(rng.normal(0.,.002,(170,len(codes))),index=dates,columns=codes);r[P.CN]*=10;b=r*0;b[P.CN]=1;o=pd.DataFrame(True,index=dates,columns=codes);return b,r,o,{'eligible':o.copy()}
def test_empty_commodity_basket_is_ten_and_nonempty_reallocates_half():
 b,r,o,q=fixture();r[list(P.COMMODITIES)]=-0.001;r[P.TEN]=0.0001+np.linspace(-1e-6,1e-6,len(r));t,x=P.generate(b,r,o,P.KINDS[0],'information',q);assert x.iloc[62].selected=='ten_only' and t.iloc[62][P.TEN]==1.
 r[P.COMMODITIES[1]]=0.001+np.linspace(-1e-6,1e-6,len(r));t,x=P.generate(b,r,o,P.KINDS[0],'information',q);assert x.iloc[62].selected==P.COMMODITIES[1];assert t.iloc[62][P.TEN]==.5 and t.iloc[62][P.COMMODITIES[1]]==.5
 defunct=t.loc[:,[P.COMMODITIES[0],P.COMMODITIES[2]]];assert not defunct.to_numpy().any()
def test_duration_external_confirmation_changes_choice_without_future_and_gap_anchor():
 b,r,o,q=fixture();r[P.TEN]=-0.001;r[P.SHORT]=.0001;r[list(P.COMMODITIES[:2])]=.0001;r[P.COMMODITIES[1]]=-.0001
 ti,xi=P.generate(b,r,o,P.KINDS[1],'information',q);tm,xm=P.generate(b,r,o,P.KINDS[1],'matched',q);assert xi.iloc[62].selected==P.TEN and xm.iloc[62].selected==P.SHORT
 q['eligible'].loc[r.index[82],P.SHORT]=False;_,x=P.generate(b,r,o,P.KINDS[1],'information',q);assert x.iloc[82].base_fallback and x.iloc[83].selection_updated and x.iloc[102].scheduled_reset and x.iloc[102].selection_updated
 short,_=P.generate(b.iloc[:107],r,o,P.KINDS[1],'information',q);assert short.equals(P.generate(b,r,o,P.KINDS[1],'information',q)[0].iloc[:107])