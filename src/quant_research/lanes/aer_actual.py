"""Actual daily-signal targets executed by the native, audited ETF account.

The archived prefix bridge is peripheral. This module imports no legacy code,
database, scheduler or provider. Source identity and promotion eligibility stay
separate: reproducible current-vintage history is not a first-vintage record.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, read_json, file_hash
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.aer_deployed import ArchivedDeployedETF
from quant_research.lanes.etf import actions


def load_prefixes(config, workspace):
    if 'finite_c889_representation' in config:
        return _load_c889_prefixes(config, workspace)
    path = verify_ref(config['decisions_ref'],workspace)
    result = read_json(verify_ref(config['batch_result_ref'],workspace))
    require(result['complete'] is True,'daily-prefix batch is incomplete')
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    require(len(rows)==result['worker']['completed_dates'],'prefix count differs from batch receipt')
    dates, targets, receipts = [], [], []
    for row in rows:
        require('error' not in row,'failed prefix cannot supply a Base target')
        day = pd.Timestamp(row['as_of_date'])
        decision = row['decision']; meta = decision['metadata']
        require(meta['contract_id']=='score_gt_neg0p0025_cap25' and
                meta['source_model']=='wf_external_plus_endogenous_excess20_cap25',
                'actual daily strategy identity differs')
        require(pd.Timestamp(meta['model_score_date'])<=day and pd.Timestamp(meta['latest_decision_basis_date'])<=day,
                'decision observes a future basis or score')
        calls = row['input_max_dates']
        require(len(calls)==25 and all(pd.Timestamp(c['max_date'])<=day for c in calls),
                'physical-prefix evidence missing or future-dated')
        weights = decision['target_weights']
        require(weights and all(np.isfinite(v) and v>=0 for v in weights.values()) and sum(weights.values())<=1+1e-9,
                'invalid actual daily target')
        dates.append(day); targets.append(weights)
        receipts.append({'formation_date':day,'basis_date':pd.Timestamp(meta['latest_decision_basis_date']),
            'model_score':meta['model_score'],'synthetic_decision_date':meta['decision_trade_date'],
            'original_decision_sha256':canonical_hash(decision),'input_rows':sum(c['rows'] for c in calls),
            'evidence_class':row['evidence_class'],'gross':sum(weights.values())})
    index = pd.DatetimeIndex(dates)
    require(index.is_unique and index.is_monotonic_increasing,'duplicate or unsorted daily prefixes')
    return pd.DataFrame(targets,index=index).fillna(0.),pd.DataFrame(receipts)


def capacity_amounts(snapshot):
    """Use observed fund_daily amount (thousand CNY), never same-day volume.

    Extra Base-only carriers have separately archived raw fund_daily receipts.
    Missing pre-window history stays missing; it is not zero capacity or a pass.
    """
    q = snapshot.table('etf_quotes')
    amounts = q.pivot(index='trade_date',columns='ts_code',values='raw_amount')*1000
    covered = set(amounts.columns)
    for entry in snapshot.manifest['entries'].values():
        path = snapshot.root/entry['file']
        if path.suffix!='.json' or path.parent.name!='proofs': continue
        # Only the eight single-code Base quote evidence objects are relevant.
        if path.name.split('_',1)[-1] not in {c+'.json' for c in ['510180.SH','510900.SH','512010.SH','512100.SH','512690.SH','513100.SH','515000.SH','588000.SH']}:
            continue
        require(file_hash(path)==entry['sha256'],'raw capacity evidence changed')
        raw = read_json(path)
        if raw.get('endpoint')!='fund_daily' or not raw.get('rows'): continue
        frame = pd.DataFrame(raw['rows'])
        for code, group in frame.groupby('ts_code'):
            if code in covered: continue
            series = pd.Series(pd.to_numeric(group.amount).to_numpy(),index=pd.to_datetime(group.trade_date)).sort_index()*1000
            require(series.index.is_unique,'duplicate raw capacity dates')
            amounts[code]=series.reindex(amounts.index)
            covered.add(code)
    amounts.index=pd.to_datetime(amounts.index)
    return amounts.sort_index().rolling(20,min_periods=20).mean()


class ActualDailyETF(ArchivedDeployedETF):
    computation_dependencies = ArchivedDeployedETF.computation_dependencies+('lanes/aer_actual.py',
        'lanes/aer_source_preflight.py')

    def __init__(self,snapshot,targets,initial_cash,source_refs):
        self.snapshot=snapshot; self.initial_cash=float(initial_cash)
        base=snapshot.table('base_quotes').copy()
        base.trade_date=pd.to_datetime(base.trade_date)
        base_codes=set(base.ts_code)
        other=snapshot.table('etf_quotes').copy()
        other=other[~other.ts_code.isin(base_codes)]
        extra=other[['trade_date','ts_code','raw_open','raw_close','raw_pre_close','raw_volume']].rename(
            columns={'raw_open':'open','raw_close':'close','raw_pre_close':'pre_close','raw_volume':'volume'})
        raw=pd.concat([base,extra],ignore_index=True)
        require(set(targets.columns)<=set(raw.ts_code),'execution carrier lacks a frozen source')
        self.quotes={field:raw.pivot(index='trade_date',columns='ts_code',values=field)
            .reindex(index=targets.index,columns=targets.columns) for field in ['open','close','pre_close','volume']}
        base_div,base_split,self.basis=actions(snapshot,list(set(targets.columns)&base_codes),base=True)
        extra_div,extra_split,_=actions(snapshot,list(set(targets.columns)-base_codes),base=False)
        self.dividends=pd.concat([base_div,extra_div],ignore_index=True)
        self.dividends=self.dividends[pd.to_datetime(self.dividends.record_date,format='mixed').isin(targets.index)].copy()
        self.splits=[e for e in base_split+extra_split if pd.Timestamp(e['record_date']) in targets.index and pd.Timestamp(e['effective_date']) in targets.index]
        self.sources = {'etf':snapshot.identity,'daily_signal_inputs':canonical_hash(source_refs)}
        self.adv = capacity_amounts(snapshot)

    def audit(self,result,targets,cost=1.):
        audit = super().audit(result,targets,cost)
        checks=[]
        for row in result['order_ledger'].itertuples():
            if not row.filled_shares: continue
            adv = self.adv.at[pd.Timestamp(row.signal_date),row.ts_code] if row.ts_code in self.adv and pd.Timestamp(row.signal_date) in self.adv.index else np.nan
            participation=abs(row.filled_shares*row.execution_price)/adv if np.isfinite(adv) and adv>0 else None
            checks.append({'trade_date':str(pd.Timestamp(row.trade_date).date()),'signal_date':str(pd.Timestamp(row.signal_date).date()),
                'code':row.ts_code,'notional_cny':abs(row.filled_shares*row.execution_price),
                'prior_adv20_cny':float(adv) if np.isfinite(adv) else None,'participation':participation,
                'passed':participation is not None and participation<=.01})
        audit['capacity']={'checks':checks,'daily_adv_passed':bool(checks) and all(r['passed'] for r in checks),
            'opening_tradability_certified':False,
            'scope':'prior signal-day observed 20-session amount; opening auction depth remains unobserved'}
        return audit


def prepare(request, *, prefix_loader=None, calendar_loader=None):
    config=request['config']; workspace=request['workspace']
    snapshot=Snapshot(Path(workspace)/config['snapshot_root'])
    require(snapshot.identity==config['snapshot_identity'],'execution snapshot changed')
    # The public native Base supplies its verified stream reader. Execution,
    # calendars and source checks remain identical to the archived path.
    targets,receipts=(prefix_loader or load_prefixes)(config,workspace)
    raw=snapshot.table('base_quotes'); codes=config.get('execution_codes',sorted(raw.ts_code.unique()))
    require(set(targets.columns)<=set(codes),'actual daily target has no audited execution carrier')
    start,end=map(pd.Timestamp,[request['window']['start'],request['window']['end']])
    if calendar_loader is None:
        rows=read_json(verify_ref(config['calendar_ref'],workspace))['rows']
        calendar=pd.DatetimeIndex(sorted({pd.Timestamp(r['cal_date']) for r in rows if r['is_open'] and start<=pd.Timestamp(r['cal_date'])<=end}))
    else:
        calendar=pd.DatetimeIndex(calendar_loader(config,workspace,start,end))
    targets=targets.loc[targets.index.to_series().between(start,end)].reindex(columns=codes,fill_value=0.)
    require(targets.index.equals(calendar),'actual target stream differs from official cohort sessions')
    available=pd.DatetimeIndex(pd.to_datetime(raw.trade_date.unique()))
    require(calendar.isin(available).all(),'audited execution quotes do not cover requested cohort')
    require(set(codes)<=set(request['constraints']['assets']),'execution carriers leave mandate')
    receipts=receipts[receipts.formation_date.isin(calendar)].reset_index(drop=True)
    refs={k:config[k] for k in ['decisions_ref','batch_result_ref','calendar_ref']}
    adapter=ActualDailyETF(snapshot,targets,request['execution']['initial_cash'],refs)
    from quant_research.lanes.aer_source_preflight import load_session, quote_preflight
    if config.get('execution_access_ref'):
        adapter.session = load_session(adapter.quotes, config['execution_access_ref'], workspace)
        require(adapter.session['clock'] == request['execution'].get('clock'), 'provider and mandate execution clocks differ')
        adapter.sources['execution_access'] = config['execution_access_ref']['sha256']
    permission_receipts = config.get('permission_receipts', [])
    for permission in permission_receipts: verify_ref(permission['evidence_ref'], workspace)
    report = quote_preflight(adapter.quotes, sources=adapter.sources,
        clock=request['execution'].get('clock', 'first_tradable_print'), permissions=permission_receipts,
        session=getattr(adapter, 'session', None))
    return {'adapter':adapter,'targets':targets,'details':{'decisions':calendar,'receipt':receipts},
            'sessions':calendar, 'source_preflight':report}


def qualify(request):
    # Evidence-derived checks for plumbing; no assumed historical-vintage or
    # opening-depth certificate. Candidate-specific gates must also be proven.
    audits=request.get('audits',{})
    checks={'point_in_time':False,
            'execution':bool(audits) and all(a.get('status')=='passed' for a in audits.values()),
            'capacity':bool(audits) and all(a.get('capacity',{}).get('daily_adv_passed') and
                a.get('capacity',{}).get('opening_tradability_certified') for a in audits.values()),
            'risk_exposure':False,'negative_controls':False,'switching':False}
    return {'checks':checks,'limitations':['Exact current-rule physical-prefix replay uses current vendor vintages; original historical publications are not certified.',
        'Native source-price/fees/positions are audited; daily ADV is distinct from executable opening capacity.',
        'No candidate risk-matched controls, shadow transition or rollback evidence is implied by Base reconstruction.']}


def _c889_input_calls(calls, day):
    """Only the frozen prelisting empty fund_daily has an absent maximum."""
    require(len(calls) == 25, 'C889 requires all 25 original input calls')
    require(len({(c['name'], c['code']) for c in calls}) == 25, 'duplicate C889 input call')
    for call in calls:
        maximum = call['max_date'] if 'max_date' in call else call['max']
        empty = (call['name'] == 'fetch_daily' and call['code'] == '588000.SH' and
                 call['rows'] == 0 and maximum is None and day < pd.Timestamp('2020-11-16'))
        require(empty or (call['rows'] > 0 and maximum is not None and
                         pd.notna(pd.Timestamp(maximum)) and pd.Timestamp(maximum) <= day),
                'missing or future C889 input maximum')


def _load_c889_prefixes(config, workspace):
    """Verify saved real assembly; never turn a failed prediction into a signal."""
    finite = config['finite_c889_representation']
    allowed = {'cash_start_2020': '34dbe2482ce588c41983b1659eb8eee688322e8fdecc6b2bf49f9fe247cc6e13',
               'continuous': 'f27a82bd463c37c46ac18d3fdd5a40a95029e40bc171d94545d777377ec11756',
               'cash_start_2021': 'c7bd9ad93a7fbe25d140f3b512f4e219c2a86cd268d569cd7b26fa48ca2c50c3',
               'cash_start_2022': '8921f020ac56a6021b8249be80b96a2409997b225841d768bf9f7cc21718f36f',
               'cash_start_2023': '485fd89658df0d2295d80a77bf176e91d671bdff5ab55607771eeccea9730492',
               'cash_start_2024': 'fe247b3c9d891ab83372c7b92fa5afd7e4a738eba63b0ab9089b1fb9d7d2c54e',
               'cash_start_2025': '654bf50e8a5e92111da080b1cda7fe7e1f92229cb5b483388bbb91d6189400e5',
               'cash_start_2026': '6a1248818ad64e239973c772877f01b3d439e763eeafda2e1fe0819339bc7b64'}
    cohort = finite['cohort']
    require(cohort in allowed and finite['base_preparation_ref']['sha256'] == allowed[cohort],
            'C889 Base assembly is outside exact admitted scopes')
    proof = read_json(verify_ref(finite['base_preparation_ref'], workspace))
    policy = read_json(verify_ref(proof['policy_ref'], workspace))
    require(proof['policy_ref']['sha256'] == '7bf4b1d65c7c821ae7d558d9981ab18902954ce0e98a81e0b78e9a6102d078bc'
            and proof['cohort'] == cohort and proof['initial_cash'] == 50000 and
            proof['initial_positions'] == {}, 'C889 policy or empty original capital differs')
    parts = proof['source_parts']
    require(finite['original_prefix_config_ref']['sha256'] ==
            'a3ce293fce627cf665ff625b7eee5a4800555231f7a585fb5b21aee73fc0cb3a',
            'original suffix prefix config differs')
    original_config = read_json(verify_ref(finite['original_prefix_config_ref'], workspace))
    require(original_config['decisions_ref']['sha256'] == parts['suffix_ref']['sha256'] and
            verify_ref(original_config['decisions_ref'], workspace).resolve() ==
            verify_ref(parts['suffix_ref'], workspace).resolve(), 'original suffix source differs')
    batch = read_json(verify_ref(original_config['batch_result_ref'], workspace))
    require(batch['complete'] is True and batch['worker']['completed_dates'] == 1427,
            'original suffix batch receipt is incomplete')
    early = [json.loads(s) for s in verify_ref(parts['early_ref'], workspace).read_text(encoding='utf-8').splitlines()]
    suffix = [json.loads(s) for s in verify_ref(parts['suffix_ref'], workspace).read_text(encoding='utf-8').splitlines()]
    obs = read_json(verify_ref(proof['no_new_instruction_observations_ref'], workspace))
    require(len(early) == 200 and len(suffix) == 1427 and len(obs['rows']) == 9,
            'C889 200/1427/9 representation differs')
    old = [json.loads(s) for s in verify_ref(obs['rows'][0]['original_observation_ref'], workspace)
           .read_text(encoding='utf-8').splitlines()]
    dates, weights, receipts = [], [], []
    for row in obs['rows']:
        day = pd.Timestamp(row['date'])
        original = [r for r in old if r['date'] == row['date']]
        require(len(original) == 1, 'C889 failed observation is not uniquely preserved')
        original = original[0]
        train = next(t for t in original['training'] if t['year'] == 2020)
        require(original['status'] == 'failed' and original['error'] == row['original_error'] and
                original['input_calls'] == row['original_input_calls'] and
                train == row['original_training_record'] and train['required_rows'] == 504 and
                train['complete_rows'] < 504 and train['minimum_gate_passed'] is False and
                row['actual_target_event'] is False and row['new_prediction_or_target'] is None,
                'C889 no-new-instruction loses original failed training evidence')
        _c889_input_calls(original['input_calls'], day)
        dates.append(day); weights.append({})
        receipts.append({'formation_date': day, 'basis_date': pd.NaT, 'model_score': np.nan,
            'synthetic_decision_date': None, 'original_decision_sha256': None,
            'input_rows': sum(c['rows'] for c in original['input_calls']),
            'evidence_class': 'original_failed_no_prediction_policy_empty_initial_execution_placeholder',
            'gross': 0., 'instruction_status': 'NO_NEW_INSTRUCTION', 'actual_target_event': False})
    require([str(d.date()) for d in dates] == policy['no_new_instruction_dates'],
            'C889 failed dates differ from frozen policy')
    for row in early + suffix:
        require('error' not in row, 'failed row cannot supply an actual target')
        day = pd.Timestamp(row['as_of_date']); decision = row['decision']; meta = decision['metadata']
        require(meta['contract_id'] == 'score_gt_neg0p0025_cap25' and
                meta['source_model'] == 'wf_external_plus_endogenous_excess20_cap25', 'original model differs')
        require(pd.Timestamp(meta['model_score_date']) <= day and
                pd.Timestamp(meta['latest_decision_basis_date']) <= day, 'future model score or basis')
        _c889_input_calls(row['input_max_dates'], day)
        if 'training_audit' in row:
            train = next(t for t in row['training_audit'] if t['year'] == day.year)
            require(train['required_rows'] == 504 and train['complete_rows'] >= 504 and
                    train['minimum_gate_passed'] is True, 'original successful training gate differs')
        value = decision['target_weights']
        require(value and all(np.isfinite(v) and v >= 0 for v in value.values()) and
                sum(value.values()) <= 1+1e-9, 'invalid original target')
        dates.append(day); weights.append(value)
        receipts.append({'formation_date': day, 'basis_date': pd.Timestamp(meta['latest_decision_basis_date']),
            'model_score': meta['model_score'], 'synthetic_decision_date': meta['decision_trade_date'],
            'original_decision_sha256': canonical_hash(decision),
            'input_rows': sum(c['rows'] for c in row['input_max_dates']), 'evidence_class': row['evidence_class'],
            'gross': sum(value.values()), 'instruction_status': 'RETURNED_ORIGINAL_TARGET', 'actual_target_event': True})
    index = pd.DatetimeIndex(dates)
    require(index.is_unique and index.is_monotonic_increasing, 'C889 full prefix order differs')
    calendar_rows = read_json(verify_ref(proof['official_calendar_ref'], workspace))['rows']
    calendar = pd.DatetimeIndex(sorted({pd.Timestamp(r['cal_date']) for r in calendar_rows if r['is_open'] and
        pd.Timestamp(proof['window']['start']) <= pd.Timestamp(r['cal_date']) <= pd.Timestamp(proof['window']['end'])}))
    whole = pd.DataFrame(weights, index=index).fillna(0.).reindex(columns=proof['original_math_execution_codes'], fill_value=0.)
    whole_receipt = pd.DataFrame(receipts)
    target = pd.read_parquet(verify_ref(proof['base_targets_ref'], workspace)).set_index('formation_date')
    receipt = pd.read_parquet(verify_ref(proof['base_receipt_ref'], workspace))
    pd.testing.assert_frame_equal(target, whole.loc[calendar].rename_axis('formation_date'), check_exact=True)
    selected = whole_receipt[whole_receipt.formation_date.isin(calendar)].reset_index(drop=True)
    pd.testing.assert_frame_equal(receipt, selected, check_exact=True)
    # The original suffix retains its own original narrower column schema.
    old_target = pd.read_parquet(verify_ref(parts['suffix_target_ref'], workspace)).set_index('formation_date')
    old_receipt = pd.read_parquet(verify_ref(parts['suffix_receipt_ref'], workspace))
    pd.testing.assert_frame_equal(whole.loc[old_target.index, old_target.columns].rename_axis('formation_date'),
                                  old_target, check_exact=True)
    pd.testing.assert_frame_equal(whole_receipt.iloc[209:][list(old_receipt)].reset_index(drop=True),
                                  old_receipt, check_exact=True)
    require(target.index.equals(calendar), 'C889 cohort is not complete official calendar')
    return target, receipt
