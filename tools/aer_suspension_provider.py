"""Explicit valuation marks and no opening fills for six proven suspension dates."""
from copy import deepcopy
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,file_hash
from quant_research.continuity.contracts import require,verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research.lanes import aer_actual
import aer_funding_provider

def prepare(request):
    config=request['config'];policy=read_json(verify_ref(config['suspension_ref'],request['workspace']))
    require(policy['code']=='159948.SZ' and policy['reviewed'] is True,'unreviewed suspension source')
    for r in policy['source_refs']:verify_ref(r,request['workspace'])
    role=config['role'];p=aer_actual.prepare(request) if role=='deployed' else aer_funding_provider.prepare(request)
    adapter=p['adapter'];original={k:v.copy() for k,v in adapter.quotes.items()};marks=[];code=policy['code']
    for row in policy['events']:
        day=pd.Timestamp(row['date'])
        if day not in adapter.quotes['close'].index:continue
        i=adapter.quotes['close'].index.get_loc(day);require(i>0,'suspension mark lacks preceding session')
        last=float(adapter.quotes['close'].iloc[i-1][code]);require(np.isfinite(last) and last>0,'missing prior valuation')
        require(row['kind'] in ['full_session','opening_hour'],'unknown suspension type')
        if row['kind']=='full_session':
            require(pd.isna(adapter.quotes['close'].at[day,code]),'full suspension conflicts with observed close')
            adapter.quotes['close'].at[day,code]=last
        else:require(np.isfinite(adapter.quotes['close'].at[day,code]),'partial suspension lacks actual closing mark')
        adapter.quotes['open'].at[day,code]=last
        adapter.quotes['pre_close'].at[day,code]=last
        adapter.quotes['volume'].at[day,code]=0.
        marks.append({**row,'valuation_only_open':last,'opening_executable_volume':0.,'closing_mark':float(adapter.quotes['close'].at[day,code])})
    allowed=pd.DatetimeIndex([r['date'] for r in policy['events']]);other=[c for c in original['close'] if c!=code]
    for k in original:
        pd.testing.assert_frame_equal(original[k][other],adapter.quotes[k][other],check_exact=True)
        pd.testing.assert_series_equal(original[k].loc[~original[k].index.isin(allowed),code],adapter.quotes[k].loc[~adapter.quotes[k].index.isin(allowed),code],check_exact=True)
    adapter.sources['suspension_execution_projection']=canonical_hash({'policy_ref':config['suspension_ref'],'provider_sha256':file_hash(Path(__file__)),'marks':marks})
    p['suspension_receipt']=marks
    return p
