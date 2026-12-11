"""Regression for the real DataFrame metadata output failure using synthetic quotes."""
import hashlib
import numpy as np
import pandas as pd
import pytest
import provider
import provider_v2

BRIDGE = '''import pandas as pd
class TrendAccount:
 def __init__(self, request):
  self.quotes=request['fixture_quotes']
  self.sessions=pd.DatetimeIndex(sorted(self.quotes.trade_date.unique()))[100:]
def assemble(request, weights, dates):
 return {'targets':weights,'details':{'receipt':pd.DataFrame({'fixture':['row1','row2']})}}
'''

def request(tmp_path,model):
 bridge=tmp_path/'receipt_bridge.py';bridge.write_text(BRIDGE,encoding='utf8')
 dates=pd.date_range('2020-01-01',periods=180);frames=[];x=np.arange(180)
 for j in range(7):
  close=100*np.exp(.001*x+.008*np.sin(x/(j+1)))
  op=close*(1+.002*np.sin(x+1))
  frames.append(pd.DataFrame({'trade_date':dates,'ts_code':'s'+str(j),'adjusted_close':close,'open':op,'close':close,'volume_shares':100000.,'amount_cny':100000.*(op+close)/2}))
 return {'workspace':str(tmp_path),'fixture_quotes':pd.concat(frames,ignore_index=True),'config':{'bridge_ref':{'path':str(bridge),'sha256':hashlib.sha256(bridge.read_bytes()).hexdigest()},'symbols':['s'+str(j) for j in range(7)],'model':model,'arm':'trend'}}


def test_original_failure_is_reproduced(tmp_path):
 with pytest.raises(ValueError,match='scalar values'):
  provider.prepare(request(tmp_path,'coloss_budget'))


@pytest.mark.parametrize('model',provider_v2.MODELS)
def test_each_real_provider_branch_assigns_dataframe_metadata(tmp_path,model):
 result=provider_v2.prepare(request(tmp_path,model));receipt=result['details']['receipt']
 assert isinstance(receipt,pd.DataFrame)
 assert list(receipt['fixture'])==['row1','row2']
 assert list(receipt.model)==[model,model]
 assert receipt.arm.eq('trend').all()
 assert receipt.signal_clock.eq('T close to next raw open').all()
