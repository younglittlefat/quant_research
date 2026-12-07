"""Re-read historical service books and reproduce the TS88-09 engineering audit."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.markets.trend_opening_policy import opening_policy
from quant_research_signal_runtime import trend_spiral as runtime_api, trend_growth_sources, trend_mature_sources
from quant_research_signals.trend_industrial_risk_allocation import trend_commodity_jump_cash_industrial_95
from ops.backtest_service.form_trend_orders import run_live, standard_orders
from ts88_09_debiased_rules import ROLES, form

REPO = Path(__file__).resolve().parents[2]
SERVICE = Path(os.environ['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering'
RELEASE = Path((SERVICE / 'active-release-four-lane.txt').read_text().strip())
ARCHIVE = Path(json.loads((RELEASE / 'installation.json').read_bytes())['archive_root']).parents[2]
RESEARCH = ARCHIVE / 'quant_research/research'
OUTPUT = ARCHIVE / 'quant_research/tests/trend-ts88-09-debiased-20261207'
R88 = RESEARCH / 'research-af3f761c0f4346edb98aad5b39f22a04/round88'
COHORTS = ['continuous', *(f'cash_start_{y}' for y in range(2020, 2027))]


def read(path):
    return json.loads(path.read_bytes())


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def client(*args):
    result = subprocess.run(['powershell', '-NoProfile', '-File', str(REPO/'ops/backtest_service/client.ps1'),
                             *map(str, args)], capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.decode('utf-8', errors='replace')[-3500:])
    return json.loads(result.stdout)


def round_folder(round_number):
    folder, = RESEARCH.glob(f'research-*/round{round_number}')
    attempt = folder/'active-attempt.json'
    if attempt.exists() and 'corrected_attempt' in read(attempt):
        return folder.parent/Path(read(attempt)['corrected_attempt']).name
    return folder


def historical(round_number, cohort):
    folder = round_folder(round_number)
    if round_number == 88:
        repaired, = (folder/'service-repair').glob('*/service-transport.json')
        transport = read(repaired)
        runs = read(folder/f"service-runs-{sha256(repaired.read_bytes()).hexdigest()}.json")
    else:
        runs = read(folder/'service-runs.json')
        transport = read(folder/'service-transport-v1.json')
    ref = transport['plan_refs'][cohort]
    raw = Path(ref['path']).read_bytes()
    assert sha256(raw).hexdigest() == ref['sha256']
    plan = json.loads(raw)
    out = OUTPUT/f'verified/R{round_number}-{cohort}.json'
    if not out.exists():
        if round_number < 86:
            from ops.backtest_service.legacy_service import historical_read
            from ops.backtest_service.verify import verified_result
            from quant_research_backtest_service.daily import client_token_path
            release = Path(ref['path']).parents[1]
            settings = read(release/'installation.json')
            args = argparse.Namespace(run_id=runs[cohort], trial_id=plan['trial_id'],
                                      definition_sha256=plan['definition_sha256'], tables=True)
            response = historical_read(release, 'result', args.run_id, token_file=client_token_path(settings))
            put(out, verified_result(release,response,args,live_settings=settings))
        else:
            put(out, client('verify', runs[cohort], plan['trial_id'], plan['definition_sha256'], '--tables'))
    receipt = read(out)
    assert (receipt['run_id'],receipt['trial_id']) == (runs[cohort],plan['trial_id'])
    return receipt


def verify_history():
    failures = {}
    for n, cohort in [(88,c) for c in COHORTS] + [(i,'continuous') for i in range(87,62,-1)]:
        try:
            receipt = historical(n,cohort)
            print(n, cohort, receipt['verified_accounts'], flush=True)
        except Exception as exc:
            failures[f'{n}/{cohort}'] = str(exc)
            print(n, cohort, str(exc)[-900:], flush=True)
    if failures:
        raise RuntimeError(failures)


def frozen_market():
    store = CentralStore(archive_root=ARCHIVE)
    def resolve(ref):
        return store.resolve_many([ref['sha256']], expected_sizes={ref['sha256']:ref['bytes']})[ref['sha256']]
    source = read(R88/'order-formation/formation-source.json')
    runtime = read(resolve(source['runtime_ref']))
    definition = read(resolve(source['strategy_ref']))
    quotes = pd.read_parquet(resolve(runtime['sources']['quotes']))
    quotes['trade_date'] = pd.to_datetime(quotes.trade_date)
    events = read(resolve(runtime['sources']['events']))
    quotes, events, _ = runtime_api._eight_source(runtime, quotes, events, resolve)
    quotes, events, _, nav = trend_growth_sources.load_market(runtime, definition, quotes, events, resolve)
    quotes, events = trend_mature_sources.load_market(runtime, definition, quotes, events, resolve)
    sessions = pd.DatetimeIndex(runtime['dates'])
    view = trend_growth_sources.formation_values(quotes, nav, sessions,
        pd.DatetimeIndex(sorted(quotes.trade_date.unique())), symbols=definition['symbols'])
    return {k:view[k] for k in ('prices','amount','observed','sessions','decision_dates')} | {
        'industry_groups':definition['industry_groups']}, quotes, events


def table(receipt, role, name, scenario='normal'):
    account, = [a for a in receipt['accounts'] if a['role']==role and a['scenario']==scenario]
    ref, = [t for t in account['tables'] if t['name']==name+'.parquet']
    return pd.read_parquet(ref['path'])


def target(receipt, role):
    return table(receipt, role, role+'-targets').set_index('index').rename_axis(None)


def orders_for(path, digest, decision, sessions, delay):
    trace = {}
    run_live(RELEASE/'qr-backtest.exe', path, digest, decision, trace)
    return standard_orders(trace, sessions, delay)


def run_spec(cohort, group, rows):
    directory = OUTPUT/group/cohort
    spec_path = directory/'spec.json'
    spec = dict(task_id='engineering-ts88-debiased-20261207', lane='trend_following',
                trial_id='ts88-debiased-'+group+'-'+cohort, accounts=rows)
    if spec_path.exists() and read(spec_path) != spec:
        raise ValueError(f'Frozen orders differ at {spec_path}')
    put(spec_path, spec)
    if not (directory/'prepared.json').exists():
        put(directory/'prepared.json', client('prepare-orders', '--spec', spec_path))
    prepared = read(directory/'prepared.json')
    trial, definition = (prepared[k] for k in ('trial_id','definition_sha256'))
    if not (directory/'submitted.json').exists():
        put(directory/'submitted.json', client('submit','--trial-id',trial,'--definition-sha256',definition,
                                               '--idempotency-key','ts88-debiased-'+definition))
    run = read(directory/'submitted.json')['run_id']
    while True:
        status = client('status',run)
        if status['state'] == 'succeeded':
            break
        if status['state'] in ('failed','cancelled'):
            raise RuntimeError(status)
        time.sleep(4)
    put(directory/'verified.json', client('verify', run, trial, definition, '--tables'))
    print(cohort, group, run, read(directory/'verified.json')['artifact'], flush=True)


def leave_one_targets(receipt, dates, child, parent):
    a, b = target(receipt, child), target(receipt, parent)
    for i, day in enumerate(dates):
        if a.loc[day].equals(b.loc[day]):
            continue
        weights = a.copy()
        end = dates[i+1] if i+1 < len(dates) else None
        mask = (weights.index >= day)
        if end is not None:
            mask &= weights.index < end
        weights.loc[mask] = b.loc[mask]
        yield day.strftime('%Y%m%d'), weights


def run_ablation(group):
    full_view, quotes, events = frozen_market()
    for cohort in COHORTS if group=='ladder' else ['continuous']:
        if (OUTPUT/group/cohort/'verified.json').exists():
            continue
        receipt = historical(88,cohort)
        original = target(receipt, 'candidate_09')
        sessions = original.index
        dates = sessions[:-1:20]
        view = dict(full_view, sessions=sessions, decision_dates=dates)
        account = runtime_api.TrendRoundAccount(quotes,events,sessions,original.columns,{},opening_policy=opening_policy)
        reproduced = trend_commodity_jump_cash_industrial_95(view).targets['candidate']
        pd.testing.assert_frame_equal(reproduced, original,check_names=False,check_freq=False)
        folder, = (R88/'order-formation'/cohort).glob('form-*/formed')
        originals = [a for a in read(folder/'spec.json')['accounts'] if a['role']=='candidate_09']
        if group == 'ladder':
            variants = [(role, form(view,role)) for role in ROLES]
        elif group == 'jitter':
            variants = list(jitter_targets(view,receipt))
        else:
            child, parent = (('r87_commodity_jump_cash','held_hedge_deep_loss') if group in ('jump','jumptrim')
                             else ('candidate_09','r87_commodity_jump_cash'))
            variants = list(leave_one_targets(receipt,dates,child,parent))
            if group=='jumptrim':
                for _, weights in variants:
                    weights.loc[:, ['159980.SZ','159981.SZ']] *= .95
        rows = []
        for old in originals:
            scenario = old['scenario']
            if group!='ladder' and scenario!='normal':
                continue
            path, digest = folder/old['input_file'], old['input_sha256']
            assert sha256(path.read_bytes()).hexdigest() == digest
            days = sessions.strftime('%Y-%m-%d').tolist()
            delay = 2 if scenario=='delay' else 1
            actual = orders_for(path,digest,account._decision(original),days,delay)
            if actual != old['orders']:
                raise ValueError(f'R88 order reproduction failed at {cohort}/{scenario}')
            for role, weights in variants:
                orders = orders_for(path,digest,account._decision(weights),days,delay)
                rows.append(dict(role=role,cohort=cohort,scenario=scenario,input_file=str(path),
                                 input_sha256=digest,orders=orders))
                if group=='ladder' and scenario=='normal':
                    output = OUTPUT/group/cohort
                    output.mkdir(exist_ok=True,parents=True)
                    weights.to_parquet(output/(role+'.parquet'))
        run_spec(cohort,group,rows)


def jitter_targets(view, receipt):
    parent = target(receipt,'held_hedge_deep_loss')
    dates = view['decision_dates']
    codes = ['159980.SZ','159981.SZ']
    for name, lookback, threshold, scale in [
            ('reference',126,1.,.95),('lookback101',101,1.,.95),('lookback151',151,1.,.95),
            ('threshold90',126,.9,.95),('threshold110',126,1.1,.95),
            ('reserve4pct',126,1.,.96),('reserve6pct',126,1.,.94)]:
        rows = parent.loc[dates].copy()
        for day in dates:
            for symbol in codes:
                path = view['prices'].loc[:day,symbol].tail(lookback+21)
                if len(path)==lookback+21 and path.notna().all():
                    x = path.to_numpy()
                    steps = np.log(x[1:]/x[:-1])
                    if x[-1]>x[-21] and steps[-20:].max()>threshold*max(0.,steps[:-20].max()):
                        rows.at[day,symbol] *= .5
                rows.at[day,symbol] *= scale
        weights = rows.reindex(parent.index).ffill()
        if name=='reference':
            pd.testing.assert_frame_equal(weights,target(receipt,'candidate_09'))
        else:
            yield name,weights


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',nargs='?',default='verify',choices=['verify','ladder','jumptrim','jump','trim','jitter'])
    action = parser.parse_args().stage
    if action=='verify':
        verify_history()
    else:
        run_ablation(action)
