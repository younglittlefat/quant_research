"""Replay a constant-price synthetic cohort via the default engineering client."""
import argparse
import json
from pathlib import Path
import subprocess
import time

import pandas as pd

from quant_research.adapters.etf_source_capture import read_pages
from quant_research_signal_runtime.dynamic_etf_market import pending_disposition_quote, project_execution
from quant_research_signals.dynamic_etf import cohort_sessions

REPO = Path(__file__).resolve().parents[2]


def client(*args):
    call = subprocess.run(['powershell', '-NoProfile', '-File', str(REPO/'ops/backtest_service/client.ps1'),
                           *map(str, args)], capture_output=True)
    if call.returncode:
        raise RuntimeError(call.stderr.decode(errors='replace')[-2400:])
    return json.loads(call.stdout)


def matrix_inputs(directory, calendar, quote):
    days = pd.DatetimeIndex(sorted(pd.Timestamp(r['cal_date']) for p,rows in read_pages(calendar)
                                   if p['api']=='trade_cal' and p['params']['exchange']=='SSE' for r in rows))
    rows = []
    for cohort, window in cohort_sessions(days).items():
        sessions=window.strftime('%Y-%m-%d').tolist()
        for scenario,lag,bps in [('normal',1,25),('cost',1,50),('delay',2,25)]:
            name=cohort+'-'+scenario
            account=dict(schema='qr-trend-v2-close-targets-v1', opening_policy='trend_observed_open_v1',
                         initial_cash=100000, sessions=sessions, quotes=dict.fromkeys(sessions,{'ETF':quote}),
                         delay=lag, slippage_bps=bps, corporate_actions=[], targets={})
            orders=[dict(ts_code='ETF',trade_date=sessions[i],side=side,quantity=1000,price=dict(rule='market_open'))
                    for i,side in [(lag,'buy'),(-1,'sell')]]
            path=directory/(name+'.json')
            path.write_text(json.dumps({'schema':'qr-trend-orders-v1','account':account}),encoding='utf-8')
            rows.append(dict(role='constant',cohort=cohort,scenario=scenario,input_file=str(path),orders=orders))
    return rows


def main(directory, calendar, wide, matrix):
    directory.mkdir(exist_ok=True, parents=True)
    dates = sorted(pd.Timestamp(r['cal_date']).date().isoformat() for page, rows in read_pages(calendar)
                   if page['api'] == 'trade_cal' and page['params']['exchange'] == 'SSE'
                   for r in rows if r['cal_date'].startswith('2026'))
    quote = dict(open=10, close=10, high=10, low=10, observed_open=10, pre_close=10, volume=100000,
                 up_limit=11, down_limit=9, opening_halt=False, full_session_halt=False, valuation_only=False)
    if wide:
        dates = dates[:5]
    codes = [f'ETF{i:04}' for i in range(1878 if wide else 32)]
    orders = [dict(ts_code=c, trade_date=dates[i], side=s, quantity=500, price=dict(rule='market_open'))
              for i,s in [(1,'buy'),(len(dates)-1,'sell')] for c in codes[:2]]
    market = dict(schema='qr-trend-v2-close-targets-v1', opening_policy='trend_observed_open_v1',
                  initial_cash=100000, sessions=dates, quotes={d:dict.fromkeys(codes,quote) for d in dates},
                  delay=1, slippage_bps=25, corporate_actions=[], targets={})
    if wide:
        # Listed during purchase; after a documented termination retain rights and reject the sale.
        for day in dates[2:]:
            market['quotes'][day][codes[0]] = pending_disposition_quote(10)
    accounts = []
    for role, view in [('full', market), ('subset', project_execution(market,{o['ts_code'] for o in orders}))]:
        path = directory/(role+'.json')
        path.write_bytes(json.dumps(dict(schema='qr-trend-orders-v1', account=view),separators=(',',':')).encode())
        accounts.append(dict(role=role, cohort='cash_start_2026', scenario='normal', input_file=str(path),
                             orders=orders))
    trial_name = 'engineering-etf-wide-delisting' if wide else 'engineering-etf-constant-v1'
    if matrix:
        accounts=matrix_inputs(directory,calendar,quote)
        trial_name='engineering-etf-nine-cohort'
    spec = dict(lane='trend_following', task_id='engineering-dynamic-etf', trial_id=trial_name,
                accounts=accounts)
    spec_path = directory/'spec.json'
    spec_path.write_text(json.dumps(spec), encoding='utf-8')
    start = time.perf_counter()
    prep = client('prepare-orders', '--spec', spec_path)
    registered = time.perf_counter()
    trial, digest = prep['trial_id'], prep['definition_sha256']
    run = client('submit', '--trial-id', trial, '--definition-sha256', digest,
                 '--idempotency-key', 'synthetic-etf-'+digest)['run_id']
    print(run, flush=True)
    peaks = {}
    while True:
        sample = subprocess.check_output(['powershell', '-NoProfile', '-Command',
            """Get-CimInstance Win32_Process -Filter "Name='qr-backtest.exe'" |
            Where-Object CommandLine -match 'worker' | ForEach-Object { "$($_.ProcessId) $($_.WorkingSetSize)" }"""])
        for line in sample.splitlines():
            pid, size = line.decode().split()
            peaks[pid] = max(peaks.get(pid, 0), int(size))
        status = client('status', run)
        if status['state']=='succeeded':
            break
        if status['state'] in ('failed','cancelled'):
            raise RuntimeError(status)
        time.sleep(1)
    ready = time.perf_counter()
    receipt = client('verify', run, trial, digest, '--tables')
    end = time.perf_counter()
    (directory/'verified.json').write_text(json.dumps(receipt), encoding='utf-8')
    if matrix:
        if len(receipt['accounts'])!=len(accounts):
            raise ValueError('incomplete nine-cohort matrix')
        sessions=0
        for cell in receipt['accounts']:
            row,=[r for r in accounts if (r['cohort'],r['scenario'])==(cell['cohort'],cell['scenario'])]
            data=json.loads(Path(row['input_file']).read_bytes())['account']
            names={t['name']:t['path'] for t in cell['tables']}
            daily=pd.read_parquet(names['daily_account.parquet'])
            fills=pd.read_parquet(names['fills.parquet'])
            assert daily.trade_date.astype(str).tolist()==data['sessions']
            assert daily.iloc[0].cash_before==100000 and daily.iloc[0].position_count==0
            assert fills.trade_date.astype(str).tolist()==[o['trade_date'] for o in row['orders']]
            assert fills.fill_quantity.tolist()==[1000,-1000]
            sessions+=len(daily)
        print(json.dumps(dict(run_id=run, trial=trial, definition=digest, artifact=receipt['artifact'],
              cells=len(accounts), role_sessions=sessions, prepare_seconds=registered-start,
              submit_to_ready_seconds=ready-registered,verify_seconds=end-ready,sampled_worker_rss=peaks)))
        return
    tables = [{t['name']: t for t in a['tables']} for a in receipt['accounts']]
    checked = []
    if len(tables)!=2 or tables[0].keys()!=tables[1].keys() or not {
            'fills.parquet','daily_account.parquet','positions.parquet','daily_equity.parquet'} <= tables[0].keys():
        raise ValueError('incomplete comparison tables')
    for name in sorted(tables[0]):
        first, second = (pd.read_parquet(t[name]['path']) for t in tables)
        pd.testing.assert_frame_equal(first, second, check_exact=True)
        if wide and name=='positions.parquet':
            last = first[first.trade_date.astype(str).eq(dates[-1]) & first.ts_code.eq(codes[0])]
            assert last.position_after.tolist()==[500]
        if wide and name=='fills.parquet':
            last = first[first.trade_date.astype(str).eq(dates[-1]) & first.ts_code.eq(codes[0])]
            assert last.fill_quantity.tolist()==[0] and last.reason.tolist()==['known_opening_halt']
        checked.append(name)
    if not checked:
        raise ValueError('no comparable account tables')
    print(json.dumps(dict(run=run, trial=trial, definition=digest, artifact=receipt['artifact'],
        scope=receipt['scope'], sessions=len(dates), tables=checked, sampled_worker_rss=peaks,
        prepare_seconds=registered-start, submit_to_ready_seconds=ready-registered,
        verify_seconds=end-ready), indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('calendar', type=Path)
    parser.add_argument('--wide', action='store_true', help='full 1,878-code delisting fixture')
    parser.add_argument('--matrix', action='store_true', help='nine funded cohorts and three scenarios')
    args=parser.parse_args()
    main(args.directory.resolve(), args.calendar, args.wide, args.matrix)

