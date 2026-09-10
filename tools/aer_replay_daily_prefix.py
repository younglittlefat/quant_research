"""Peripheral replay of the unchanged production decision function, offline.

Use the legacy interpreter and checkout. Only fetch boundaries are replaced;
there is no scheduler, signal publication, DB connection or provider request.
Every date is independently recomputed with a physical input prefix. Current
data vintages remain retrospective evidence, never historical live provenance.
"""
import argparse
from contextlib import nullcontext
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sys
import time


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--capture', required=True)
    p.add_argument('--dates', required=True)
    p.add_argument('--environment', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--max-seconds', type=float, required=True)
    a = p.parse_args()
    started = time.perf_counter()
    capture, out = Path(a.capture), Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    for entry in read(capture/'dependencies.json'):
        path = Path.cwd()/entry['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256'], 'deployment code changed: '+entry['file']
    for name, expected in read(a.environment)['packages'].items():
        assert version(name) == expected, 'deployment dependency version changed: '+name
    sys.path.insert(0, str(Path.cwd()))
    import pandas as pd
    from scripts.research.adaptive_etf_rotation.smoke import adaptive_etf_rotation_multi_window_backtest as market
    from scripts.research.adaptive_etf_rotation.attribution import adaptive_etf_rotation_macro_liquidity_gate_audit as macro
    from scripts.research.adaptive_etf_rotation.attribution import adaptive_etf_rotation_single_external_signal_audit as external
    from web_api.services import research_top1_signal_adaptive_etf as live
    # Prohibit accidental networking as well as replacing the expected boundary.
    import socket
    def denied(*args, **kwargs):
        raise RuntimeError('network is forbidden in frozen daily replay')
    socket.socket.connect = denied
    socket.create_connection = denied
    market.connect_mysql = lambda: nullcontext(None)
    frames = {(r['name'], r['code']): pd.read_parquet(capture/r['file']) for r in read(capture/'read_calls.json')}
    cutoff = None
    calls = []
    def prefix(name, code=None):
        frame = frames[(name, code)]
        assert 'trade_date' in frame, 'cannot prove input prefix: '+name
        result = frame.loc[pd.to_datetime(frame.trade_date).le(cutoff)].copy(deep=True)
        result.attrs = dict(frame.attrs)
        calls.append({'name':name, 'code':code, 'rows':len(result),
                      'max_date':str(pd.to_datetime(result.trade_date).max().date())})
        return result
    market.fetch_daily = lambda connection, code, data_type: prefix('fetch_daily', code)
    for module, names in [(macro, ['fetch_shibor','fetch_hsgt','fetch_yield_curve']), (external,['fetch_lpr'])]:
        for name in names:
            setattr(module, name, lambda *args, _name=name, **kwargs: prefix(_name))
    dates = read(a.dates)['dates']
    successes, failures = 0, []
    with (out/'decisions.jsonl').open('x', encoding='utf-8') as stream:
        for date in dates:
            if time.perf_counter()-started > a.max_seconds:
                failures.append({'date':date,'error':'registered compute boundary reached','remaining_dates':len(dates)-successes-len(failures)})
                break
            cutoff, calls = pd.Timestamp(date), []
            tick = time.perf_counter()
            try:
                decision = live._compute_adaptive_etf_true_top1_decision(date, params={})
                assert len(calls) == 25
                assert all(pd.Timestamp(r['max_date']) <= cutoff for r in calls)
                row = {'as_of_date':date, 'decision':decision, 'seconds':time.perf_counter()-tick,
                       'input_max_dates':calls, 'evidence_class':'current_rule_current_vintage_daily_prefix'}
                successes += 1
            except Exception as exc:
                row = {'as_of_date':date,'error':type(exc).__name__+': '+str(exc),'seconds':time.perf_counter()-tick}
                failures.append(row)
            stream.write(json.dumps(row,ensure_ascii=False,default=str)+'\n'); stream.flush()
            if successes % 50 == 0 or failures:
                print(json.dumps({'completed':successes,'failed':len(failures),'last_date':date,'seconds':time.perf_counter()-started}),flush=True)
            if len(failures) >= 3:
                break
    receipt = {'seconds':time.perf_counter()-started,'data_calls':0,'requested_dates':len(dates),
               'completed_dates':successes,'failures':failures,'network_allowed':False,
               'source_class':'current frozen vendor revisions; historical first vintages not certified',
               'production_changed':False}
    (out/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(receipt,ensure_ascii=False),flush=True)


if __name__ == '__main__':
    main()
