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


def prepare(request):
    config=request['config']; workspace=request['workspace']
    snapshot=Snapshot(Path(workspace)/config['snapshot_root'])
    require(snapshot.identity==config['snapshot_identity'],'execution snapshot changed')
    targets,receipts=load_prefixes(config,workspace)
    raw=snapshot.table('base_quotes'); codes=config.get('execution_codes',sorted(raw.ts_code.unique()))
    require(set(targets.columns)<=set(codes),'actual daily target has no audited execution carrier')
    start,end=map(pd.Timestamp,[request['window']['start'],request['window']['end']])
    rows=read_json(verify_ref(config['calendar_ref'],workspace))['rows']
    calendar=pd.DatetimeIndex(sorted({pd.Timestamp(r['cal_date']) for r in rows if r['is_open'] and start<=pd.Timestamp(r['cal_date'])<=end}))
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
