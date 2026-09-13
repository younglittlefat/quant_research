"""Restore original price doubles and extend the original component formulas."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import json
import shutil
import sys
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref,read_reference


def main():
    root=Path(__file__).resolve().parents[1]/'artifacts/trend-history-capital-v1'
    sys.path.insert(0,str(root/'input-preparation/extended-inputs-v2/native_runtime'))
    from scripts.research.trend_following import trend_iter03_cleanroom_base_candidate_replay as engine
    from scripts.research.trend_following.smoke import trend_daily_signal_execution_hygiene_wf_replay_core as core
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args()
    out=Path(args.out);assert not out.exists();out.mkdir(parents=True);shutil.copyfile(__file__,out/Path(__file__).name)
    started=time.perf_counter()
    prior_ref=file_ref(root/'input-preparation/extended-inputs-v2/extension.json');prior=read_reference(prior_ref)
    assert file_ref(prior['new_input_ref']['path'])==prior['new_input_ref']
    inputs=pd.read_pickle(prior['new_input_ref']['path'])
    precision_ref=file_ref(root/'input-preparation-final/covariance-precision-v1/diagnostic.json');precision=read_reference(precision_ref)
    matched=next(r for r in precision['results'] if r['mode']=='round_trip_csv')
    assert matched['original_matrix_matches']==matched['matrices'] and matched['price_panel_hash']==matched['original_price_panel_hash']
    assert file_ref(matched['inputs_ref']['path'])==matched['inputs_ref']
    exact=pd.read_pickle(matched['inputs_ref']['path']);assert exact['symbols']==inputs['symbols']
    bridges=[]
    for symbol,old in exact['data_dict'].items():
        current=inputs['data_dict'][symbol];bridge=old.index[-1]
        ratio=float(old.loc[bridge,'adj_close'])/float(current.loc[bridge,'adj_close'])
        tail=current[current.index>bridge].copy()
        for column in ['open','high','low','close','adj_close']:tail[column]*=ratio
        inputs['data_dict'][symbol]=pd.concat([old,tail]).sort_index()
        assert not inputs['data_dict'][symbol].index.duplicated().any()
        bridges.append(dict(symbol=symbol,bridge_date=str(bridge.date()),precision_scale=ratio,old_rows=len(old),new_rows=len(tail)))
    registration_ref=file_ref(root/'input-preparation/cleanroom_base_registration.json.envelope.json')
    mix=read_reference(registration_ref)['body']['input_snapshot']['family_mix_config']
    cache=core.build_component_signal_cache(manifest=SimpleNamespace(family_mix_config=mix),data_dict=inputs['data_dict'])
    calendar=inputs['calendar'];states={};score=pd.DataFrame(0.,index=calendar,columns=inputs['symbols']);checks=[]
    for component in mix['components']:
        cid=component['component_id']
        frame=pd.DataFrame({s:engine.holding_state(cache[cid][s]).reindex(calendar).ffill().fillna(0.) for s in inputs['symbols']},index=calendar)
        old=inputs['component_states'][cid]
        past=old.index<=pd.Timestamp(prior['old_end'])
        assert np.array_equal(frame.loc[old.index[past]].to_numpy(),old.loc[old.index[past]].to_numpy())
        checks.append(dict(component_id=cid,historical_different_cells=0,recent_different_cells=int((frame.to_numpy()!=old.to_numpy()).sum())))
        states[cid]=frame;score+=frame*component['weight']
    inputs['component_states']=states;inputs['base_score']=score
    def panel(column,ffill=False):
        result=pd.DataFrame({s:inputs['data_dict'][s][column].reindex(calendar) for s in inputs['symbols']},index=calendar)
        return result.ffill() if ffill else result
    inputs['open_prices']=panel('raw_open');inputs['close_prices']=panel('raw_close');inputs['adjusted_close']=panel('adj_close');inputs['adj_factors']=panel('adj_factor',True)
    inputs['log_returns']=np.log(inputs['adjusted_close']/inputs['adjusted_close'].shift(1))
    parts=[]
    for symbol,frame in inputs['data_dict'].items():
        frame=frame.loc[frame.index.intersection(calendar)]
        parts.append(pd.DataFrame(dict(trade_date=frame.index,ts_code=symbol,open=frame.raw_open.to_numpy(),close=frame.raw_close.to_numpy(),adj_close=frame.adj_close.to_numpy())))
    # Original panel hash uses the declared symbol order, not dictionary order.
    panels={part.ts_code.iloc[0]:part for part in parts}
    inputs['price_panel']=pd.concat([panels[s] for s in inputs['symbols']],ignore_index=True)
    oldpanel=inputs['price_panel'][inputs['price_panel'].trade_date<=pd.Timestamp(prior['old_end'])].reset_index(drop=True)
    digest=engine.frame_hash(oldpanel,['trade_date','ts_code','open','close','adj_close'])
    assert digest==matched['original_price_panel_hash']
    inputs['input_fingerprint']=dict(symbols=inputs['symbols'],calendar_hash=engine.stable_hash([d.date().isoformat() for d in calendar]),
        price_panel_hash=engine.frame_hash(inputs['price_panel'],['trade_date','ts_code','open','close','adj_close']),
        family_mix_hash=engine.stable_hash(mix),base_score_hash=engine.frame_hash(score),component_state_hashes={k:engine.frame_hash(v) for k,v in states.items()})
    pd.to_pickle(inputs,out/'inputs.pkl')
    body=dict(status='prepared_not_admitted',new_input_ref=file_ref(out/'inputs.pkl'),old_input_ref=prior['old_input_ref'],
        prior_extension_ref=prior_ref,precision_ref=precision_ref,registration_ref=registration_ref,
        source_refs=precision['source_refs']+prior['source_refs'],bridges=bridges,component_state_checks=checks,
        old_end=prior['old_end'],new_end=prior['new_end'],historical_price_panel_hash=digest,
        original_historical_price_panel_hash=matched['original_price_panel_hash'],candidate_returns_computed=0,network_calls=0,
        seconds=time.perf_counter()-started,code_refs=[file_ref(__file__),file_ref(engine.__file__),file_ref(core.__file__)],
        boundary='Exact original historical price-panel doubles recovered from unchanged provider CSV bytes. Original targets and prior cache-derived diagnostics remain retained. Recent raw source rows and original unit conventions continue with the exact historical adjustment bridge.')
    (out/'extension.json').write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:body[k] for k in ['status','historical_price_panel_hash','component_state_checks','seconds']}),flush=True)


if __name__=='__main__':main()
