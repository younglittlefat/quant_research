"""Extend the original 20-ETF signal inputs using previously admitted sources.

Old input rows and calendars stay fixed. No account or new NAV is evaluated.
"""
from pathlib import Path
from types import SimpleNamespace
import argparse
import importlib
import json
import sys
import time
import zipfile

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref,read_reference


def main():
    from scripts.research.trend_following import trend_iter03_cleanroom_base_candidate_replay as engine
    parser=argparse.ArgumentParser()
    parser.add_argument('--input-audit',required=True)
    parser.add_argument('--registration',required=True)
    parser.add_argument('--admission-latest',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args();started=time.perf_counter()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    audit=json.loads(Path(args.input_audit).read_text(encoding='utf-8'))
    assert file_ref(audit['input_ref']['path'])==audit['input_ref']
    original=pd.read_pickle(audit['input_ref']['path'])
    registration=json.loads(Path(args.registration).read_text(encoding='utf-8'))['body']
    latest=json.loads(Path(args.admission_latest).read_text(encoding='utf-8'))
    admission=read_reference(latest['admission_ref']);runtime=read_reference(admission['runtime_ref'])
    assert file_ref(runtime['engine'])['sha256']==runtime['engine_sha256']
    native=root/'native_runtime';native.mkdir()
    with zipfile.ZipFile(runtime['engine']) as archive:
        for name in archive.namelist():
            assert name and not name.startswith(('/','\\')) and ':' not in name
            assert '..' not in Path(name).parts
        archive.extractall(native)
    sys.path.insert(0,str(native.resolve()))
    engine.iter134.ensure_trend_runtime=lambda:native
    core=importlib.import_module('scripts.research.trend_following.smoke.trend_daily_signal_execution_hygiene_wf_replay_core')
    old_end=original['calendar'][-1]
    sessions=pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
    calendar=sessions[sessions>=original['calendar'][0]]
    assert calendar[calendar<=old_end].equals(original['calendar'])
    symbols=original['symbols'];frames={};source_refs=[];unit_audits=[]
    for symbol in symbols:
        name=symbol+'.csv'
        source=Path(runtime['root'])/'new-market/etf'/name
        reference=file_ref(source);assert reference['sha256']==runtime['new_market_identity'][name]
        raw=pd.read_csv(source,float_precision='round_trip')
        assert raw.source_admitted.all()
        new=core._normalize_ohlcv(raw)
        old=original['data_dict'][symbol]
        joint=old.index.intersection(new.index)
        bridge=joint[joint<=old_end][-1]
        assert abs(float(old.loc[bridge,'raw_close'])-float(new.loc[bridge,'raw_close']))<=1e-9
        scale=float(old.loc[bridge,'adj_close'])/float(new.loc[bridge,'adj_close'])
        assert np.isfinite(scale) and scale>0
        recent=new.loc[new.index>old_end].copy()
        # The original instrument_daily provider used volume in 100-share lots
        # and amount in thousands of CNY. Admitted execution CSVs use shares/CNY.
        recent['volume']/=100.
        recent['amount']/=1000.
        for key in ['open','high','low','close','adj_close']:
            recent[key]*=scale
        frame=pd.concat([old.loc[old.index<=old_end],recent]).sort_index()
        assert not frame.index.duplicated().any()
        pd.testing.assert_frame_equal(frame.loc[old.index[old.index<=old_end]],old.loc[old.index<=old_end],check_dtype=False,check_exact=True)
        frame.attrs['symbol']=symbol;frames[symbol]=frame
        source_refs.append(reference)
        unit_audits.append(dict(symbol=symbol,bridge_date=str(bridge.date()),adjusted_price_scale=scale,
            volume_divisor=100.,amount_divisor=1000.,new_sessions=len(recent),old_rows_unchanged=True,
            old_bridge_volume=float(old.loc[bridge,'volume']),new_bridge_volume=float(new.loc[bridge,'volume']),
            old_bridge_amount=float(old.loc[bridge,'amount']),new_bridge_amount=float(new.loc[bridge,'amount'])))
    print('Extended source rows prepared; recomputing frozen component states',flush=True)
    mix=registration['input_snapshot']['family_mix_config']
    cache=core.build_component_signal_cache(manifest=SimpleNamespace(family_mix_config=mix),data_dict=frames)
    states={};score=pd.DataFrame(0.,index=calendar,columns=symbols)
    state_checks={}
    for component in mix['components']:
        cid=component['component_id']
        frame=pd.DataFrame({s:engine.holding_state(cache[cid][s]).reindex(calendar).ffill().fillna(0.) for s in symbols},index=calendar)
        old=original['component_states'][cid]
        differences=int((frame.loc[old.index,old.columns].to_numpy()!=old.to_numpy()).sum())
        state_checks[cid]=dict(historical_different_cells=differences,
            new_hash=engine.frame_hash(frame),old_hash=engine.frame_hash(old))
        assert differences==0, f'Historical component state changed: {cid}, {differences} cells'
        states[cid]=frame;score+=frame*float(component['weight'])
    pd.testing.assert_frame_equal(score.loc[original['calendar']],original['base_score'])
    def panel(column,ffill=False):
        result=pd.DataFrame({s:frames[s][column].reindex(calendar) for s in symbols},index=calendar)
        return result.ffill() if ffill else result
    opening,closing,adjusted,factors=panel('raw_open'),panel('raw_close'),panel('adj_close'),panel('adj_factor',True)
    price_rows=[]
    for symbol in symbols:
        frame=frames[symbol].loc[frames[symbol].index.intersection(calendar)]
        price_rows.append(pd.DataFrame(dict(trade_date=frame.index,ts_code=symbol,
            open=frame.raw_open.to_numpy(),close=frame.raw_close.to_numpy(),adj_close=frame.adj_close.to_numpy())))
    price_panel=pd.concat(price_rows,ignore_index=True)
    fingerprint=dict(symbols=symbols,calendar_hash=engine.stable_hash([d.date().isoformat() for d in calendar]),
        price_panel_hash=engine.frame_hash(price_panel,['trade_date','ts_code','open','close','adj_close']),
        family_mix_hash=engine.stable_hash(mix),base_score_hash=engine.frame_hash(score),
        component_state_hashes={k:engine.frame_hash(v) for k,v in states.items()})
    inputs=dict(symbols=symbols,data_dict=frames,calendar=calendar,open_prices=opening,close_prices=closing,
        adjusted_close=adjusted,adj_factors=factors,log_returns=np.log(adjusted/adjusted.shift(1)),
        price_panel=price_panel,base_score=score,component_states=states,industries=original['industries'],
        input_fingerprint=fingerprint)
    pd.to_pickle(inputs,root/'inputs.pkl')
    report=dict(status='prepared_not_admitted',old_input_ref=audit['input_ref'],new_input_ref=file_ref(root/'inputs.pkl'),
        runtime_ref=admission['runtime_ref'],source_refs=source_refs,state_checks=state_checks,unit_audits=unit_audits,
        original_calendar_preserved=True,old_source_rows_preserved=True,
        old_end=str(old_end.date()),new_end=str(calendar[-1].date()),sessions=len(calendar),
        candidate_returns_computed=0,market_data_calls=0,seconds=time.perf_counter()-started,
        code_refs=[file_ref(__file__),file_ref(engine.__file__),file_ref(core.__file__)],
        source_boundary='Historical input rows retained; later raw/adjusted rows from already admitted source snapshots, with declared original-provider volume/amount units and a known-date adjusted-price bridge. First-vintage remains unqualified.',
        endpoint_boundary='Original historical formation grids stay frozen. New recent windows require legal continuing formation dates plus fixed original calibration thresholds; appending observations may not silently redefine old budgets.')
    (root/'extension.json').write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k in ['status','old_end','new_end','sessions','candidate_returns_computed','seconds']},indent=2))


if __name__=='__main__':
    main()
