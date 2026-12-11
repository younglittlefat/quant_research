from common import *
import pandas as pd,numpy as np
P=provider()
def test_shared_endpoint_freshness_not_individual_latest(monkeypatch):
 date=pd.Timestamp('2022-06-30');ds=pd.bdate_range(end=date-pd.Timedelta(days=20),periods=83);parts={}
 for c,last in ((P.CN,date-pd.Timedelta(days=1)),(P.MID,date-pd.Timedelta(days=2))):
  ix=ds.append(pd.DatetimeIndex([last]));x=np.sin(np.arange(len(ix)))*.01;parts[c]=pd.DataFrame({'previous_date':ix-pd.Timedelta(days=1),'x':x,'y':x*.1,'available_at':[z.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=20) for z in ix]},index=ix)
 monkeypatch.setattr(P,'adjusted_share_intervals',lambda shares,returns,actions,c,d:parts[c]);ready,_,md=P.source_signal(P.KINDS[2],date,pd.DataFrame(),pd.DataFrame(),{'shares':None,'actions':[]});assert not ready;assert md['source_reason']=='shares_common_endpoint_age10'

def test_all_kind_static_and_required_roles_exist():
 m=read_json(ART/'private-role-map-v2.json')
 for k,roles in P.ROLES.items():
  assert set(m['required'][k])==set(roles);assert m['static'][k];assert set(m['static'][k])<=set(roles)
