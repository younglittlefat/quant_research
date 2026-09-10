"""Observe training-label endpoints inside the unchanged offline daily call."""
import json
from pathlib import Path
import sys


def main():
    sys.path.insert(0,str(Path.cwd()))
    import pandas as pd
    from scripts.research.adaptive_etf_rotation.attribution import adaptive_etf_rotation_state_model_walk_forward_audit as wf
    from web_api.services import research_top1_signal_adaptive_etf as live
    from aer_replay_daily_prefix import main as replay
    args=sys.argv[1:]
    out=Path(args[args.index('--out')+1])
    dates=json.loads(Path(args[args.index('--dates')+1]).read_text(encoding='utf-8'))['dates']
    original_build,original_fit=wf.build_trade_feature_frame,wf.fit_ridge_predict
    original_append=live._append_synthetic_price_dates
    state={}; observations=[]; overrides=[]; calls=0
    def append(frame,**kwargs):
        result=original_append(frame,**kwargs)
        cutoff=pd.Timestamp(dates[calls])
        overlaps=frame[frame.trade_date.isin(kwargs['synthetic_dates']) & frame.trade_date.le(cutoff)]
        for row in overlaps.itertuples():
            after=result[result.trade_date.eq(row.trade_date)].iloc[-1]
            if row.exec_open!=after.exec_open or row.signal_close!=after.signal_close:
                overrides.append({'as_of_date':str(cutoff.date()),'overwritten_date':str(row.trade_date.date()),
                    'basis_date':str(pd.Timestamp(kwargs['basis_date']).date()),'observed_open':row.exec_open,
                    'observed_close':row.signal_close,'synthetic_open':after.exec_open,'synthetic_close':after.signal_close,
                    'interpretation':'Unchanged live routine replaced an already available real bar with a stale synthetic carry bar. Identity is preserved, data quality is not assumed.'})
        return result
    def build(**kwargs):
        nonlocal calls
        frame=original_build(**kwargs)
        cutoff=pd.Timestamp(dates[calls]); calls+=1
        next_dates={pd.Timestamp(r['trade_date']):pd.Timestamp(r['next_date']) for r in kwargs['reference_result']['trace_rows']}
        end=frame.trade_date.map(next_dates).fillna(frame.trade_date).shift(-20)
        state.update(cutoff=cutoff,endpoints=pd.Series(end.to_numpy(),index=frame.trade_date))
        return frame
    def fit(**kwargs):
        train,test=kwargs['train'],kwargs['test']
        cutoff=state['cutoff']
        if int(test.trade_date.iloc[0].year)==cutoff.year:
            endpoint=train.trade_date.map(state['endpoints'])
            future=endpoint.gt(cutoff)
            observations.append({'as_of_date':str(cutoff.date()),'train_rows':len(train),
                'synthetic_future_endpoint_labels':int(future.sum()),
                'affected':[{'train_date':str(day.date()),'label_endpoint':str(end.date())} for day,end in zip(train.loc[future,'trade_date'],endpoint[future])],
                'interpretation':'Endpoints beyond as-of arise from the live function synthetic carry-forward bars. They are not observed matured outcomes; physical inputs still contain no real future market quote.'})
        return original_fit(**kwargs)
    wf.build_trade_feature_frame, wf.fit_ridge_predict=build,fit
    live._append_synthetic_price_dates=append
    replay()
    assert calls==len(dates),'label audit did not observe every requested prefix'
    (out/'label-endpoints.json').write_text(json.dumps(observations,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'synthetic-overrides.json').write_text(json.dumps(overrides,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
