"""Re-form a real retrospective passive grid in the Rust service with synthetic cash accounts."""
import argparse
import ctypes
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

import pandas as pd

from quant_research.adapters.central import CentralStore, artifact_file_identity
from quant_research_signal_runtime.dynamic_etf_market import passive_market, project_execution
from quant_research_signal_runtime.observation import ProcessMemory
from quant_research_signal_runtime.trend_spiral import TrendRoundAccount
from quant_research_signals.dynamic_etf import passive_decisions
from quant_research_backtest_service.daily import daily_release
from quant_research_backtest_service.protocol import ServiceError

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from ops.backtest_service.form_trend_orders import run_live, standard_orders
from ops.backtest_service.service_client import ServiceClient

HIDDEN = getattr(subprocess,'CREATE_NO_WINDOW',0)
SOURCE = dict(sha256='987da1b89c5035e95672e6fc120ba20dd46689c4a915435939d4212268a81bad',bytes=58609768)


def write(path, value):
    raw=json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    path.write_bytes(raw)
    return sha256(raw).hexdigest()


def setup(binary):
    old=daily_release()
    settings=json.loads((old/'installation.json').read_bytes())
    archive=Path(settings['archive_root']).parents[2]/'quant_research/tests/dynamic-etf-vintage-20261208'
    (archive/'runs').mkdir(parents=True,exist_ok=True)
    st=archive.stat()
    build=artifact_file_identity(binary)['sha256']
    release=old.parent/('rust-etf-vintage-'+build[:12])
    if not release.exists():
        release.mkdir()
        (release/'plans').mkdir()
        shutil.copyfile(binary,release/'qr-backtest.exe')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=sock.getsockname()[1]
        settings.update(build_sha256=build,archive_root=str(archive),work_root=str(archive/'runs'),
                        store_prefix='qr_bt_eng_rust_etf_vintage_',port=port,
                        rust_engineering_root_identity=dict(volume_serial=st.st_dev,file_index=st.st_ino))
        settings.pop('parent_commit',None)
        write(release/'installation.json',settings)
        config=json.loads((old/'config.json').read_bytes())
        config.update(plans=[],plan_dir=str(release/'plans'),store_prefix=settings['store_prefix'])
        write(release/'config.json',config)
    settings=json.loads((release/'installation.json').read_bytes())
    if artifact_file_identity(release/'qr-backtest.exe')['sha256']!=build or Path(settings['archive_root'])!=archive:
        raise ValueError('engineering installation differs')
    exe=release/'qr-backtest.exe'
    config=release/'config.json'
    subprocess.run([exe,'initialize',config],check=True,creationflags=HIDDEN)
    return release,exe,config,settings


def specifications(exe, packet, directory, timing):
    liquidity=passive_market(packet,SOURCE)
    sessions=liquidity.loc['2026'].index if timing else liquidity.loc['2015-01-05':'2015-01-09'].index
    dates=sessions.strftime('%Y-%m-%d').tolist()
    program=artifact_file_identity(REPO/'rust/backtest-service/src/dynamic_etf_formation.rs')['sha256']
    quote=dict(open=10,close=10,observed_open=10,pre_close=10,high=10,low=10,volume=100000,
               up_limit=11,down_limit=9,opening_halt=False,full_session_halt=False,valuation_only=False)
    all_market=dict(schema='qr-trend-v2-close-targets-v1',opening_policy='trend_observed_open_v1',
                    sessions=dates,quotes=dict.fromkeys(dates,dict.fromkeys(liquidity.columns,quote)),
                    initial_cash=100000,delay=1,slippage_bps=25,corporate_actions=[],targets={})
    accounts=[]
    profiles=([('daily','Passive-Top20-Liq',False,1),('weekly','Passive-Top20-Liq',False,5)] if timing else
              [('top20-full','Passive-Top20-Liq',True,3),('top20-subset','Passive-Top20-Liq',False,3),
               ('full-equal','Passive-Full-Equal',False,3)])
    for role,policy,use_full,step in profiles:
        grid=passive_decisions(liquidity,sessions,step,top=20 if policy=='Passive-Top20-Liq' else None)
        involved=set().union(*grid.values())
        market=all_market.copy() if use_full else project_execution(all_market,involved)
        market['engineering_vintage']=dict(schema='engineering_etf_provider_vintage_v1',source_ref=SOURCE,
            program_sha256=program,formation_step=step,passive=policy,
            targets={str(day.date()):weights for day,weights in grid.items()})
        path=directory/(role+'.json')
        digest=write(path,dict(schema='qr-trend-orders-v1',account=market))
        symbols=sorted(involved)
        targets=pd.DataFrame(grid).T.reindex(columns=symbols).fillna(0.).reindex(sessions).ffill()
        quotes=pd.DataFrame([(d,c,10.) for d in sessions for c in symbols],columns=['trade_date','ts_code','close'])
        account=TrendRoundAccount(quotes,[],sessions,symbols,{},opening_policy=lambda *_:None,formation_step=step,
                                  pre_open_buy_ceilings=dict.fromkeys(dates,dict.fromkeys(symbols,11.)))
        trace={}
        run_live(exe,path,digest,account._decision(targets),trace)
        accounts.append(dict(role=role,cohort='cash_start_2026' if timing else 'early_2015_slice',
                             scenario='normal',input_file=str(path),
                             orders=standard_orders(trace,dates,1)))
    return dict(lane='trend_following',task_id='engineering-etf-vintage',
                trial_id='engineering-etf-vintage-timing' if timing else 'engineering-etf-vintage-passives',
                accounts=accounts)


def run(binary, directory, timing):
    directory.mkdir(exist_ok=True,parents=True)
    release,exe,config,settings=setup(binary)
    archive=Path(settings['archive_root'])
    root=archive.parents[2]
    source=CentralStore(archive_root=root).resolve(SOURCE['sha256'])
    store=CentralStore(prefix=settings['store_prefix'],archive_root=archive)
    store.register_objects([store.stage_object(source,SOURCE['sha256'])])
    spec=specifications(exe,source,directory,timing)
    write(directory/'spec.json',spec)
    server=subprocess.Popen([exe,'serve',config,str(settings['port'])],creationflags=HIDDEN)
    try:
        with ServiceClient(release) as client:
            deadline=time.monotonic()+20
            while True:
                try:
                    with socket.create_connection(('127.0.0.1',settings['port']),timeout=1):
                        break
                except OSError:
                    if server.poll() is not None or time.monotonic()>=deadline:
                        raise
                    time.sleep(.1)
            faults=[] if timing else [('weight','engineering_etf_vintage_formation_differs'),('order','trend_formation_orders_differ')]
            for fault,code in faults:
                bad=deepcopy(spec)
                bad['trial_id'] += '-'+fault
                bad['accounts']=bad['accounts'][:1]
                row=bad['accounts'][0]
                if fault=='weight':
                    value=json.loads(Path(row['input_file']).read_bytes())
                    weights=next(iter(value['account']['engineering_vintage']['targets'].values()))
                    weights[next(iter(weights))]=0.
                    path=directory/'wrong-weight.json'
                    write(path,value)
                    row['input_file']=str(path)
                else:
                    row['orders'][0]['quantity']+=100
                try:
                    client.prepare_orders(bad)
                except ServiceError as error:
                    if error.code!=code:
                        raise
                else:
                    raise AssertionError(f'{fault} was accepted')
            t=time.perf_counter()
            plan=client.prepare_orders(directory/'spec.json')
            job=client.submit(plan)
            run_id=job['run_id']
            print('run',run_id,flush=True)
            peak=0
            if job['state']!='succeeded':
                monitor=ProcessMemory()
                proc=subprocess.Popen([exe,'worker-once',config,release],creationflags=HIDDEN)
                while proc.poll() is None:
                    counter=monitor.Counters()
                    counter.cb=ctypes.sizeof(counter)
                    if monitor.psapi.GetProcessMemoryInfo(int(proc._handle),ctypes.byref(counter),counter.cb):
                        peak=max(peak,counter.peak_ws)
                    time.sleep(.02)
                if proc.returncode:
                    raise RuntimeError(client.status(run_id))
            receipt=client.verify(run_id,plan['trial_id'],plan['definition_sha256'],tables=True)
            elapsed=time.perf_counter()-t
            write(directory/'verified.json',receipt)
            if receipt['formation_authenticated'] is not False:
                raise ValueError('engineering retrospective contract escaped research isolation')
            tables={a['role']:{e['name']:e['path'] for e in a['tables']} for a in receipt['accounts']}
            if not timing:
                assert tables['top20-full'].keys()==tables['top20-subset'].keys()
                for name in tables['top20-full']:
                    a,b=(pd.read_parquet(tables[r][name]) for r in ('top20-full','top20-subset'))
                    pd.testing.assert_frame_equal(a,b,check_exact=True)
            for role,files in tables.items():
                decisions=pd.read_parquet(files['decisions.parquet'])
                parsed=[json.loads(v) for v in decisions.result_json]
                assert len(parsed)==(223 if timing else 4) and all(v['source_sha256']==SOURCE['sha256'] and
                        v['decision_model']=='engineering_etf_provider_vintage_v1' and
                        v['historical_pit_qualified'] is False for v in parsed)
                assert not pd.read_parquet(files['fills.parquet']).empty
            print(json.dumps(dict(scope=receipt['scope'],build=receipt['build_sha256'],run=run_id,
                                  definition=plan['definition_sha256'],artifact=receipt['artifact'],worker_peak_ws=peak,
                                  client_wall=elapsed,release=str(release)),indent=2),flush=True)
    finally:
        server.terminate()
        server.wait()


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('binary',type=Path)
    cli.add_argument('directory',type=Path)
    cli.add_argument('--timing',action='store_true')
    args=cli.parse_args()
    run(args.binary.resolve(),args.directory.resolve(),args.timing)

