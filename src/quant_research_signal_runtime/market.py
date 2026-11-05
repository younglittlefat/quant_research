"""Admitted FSTA execution and valuation inputs, independent of legacy scripts.

This module changes neither the account engine nor source permission. The
original source admission functions still verify units, witnesses and scope.
"""
from pathlib import Path

import pandas as pd

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes.fsta import FSTAResearch


def board_execution_marks(prices, events, history, *, end):
    """Preserve the original causal board marks; every such quote is nontrading.

    Before release use the known old raw anchor. After release an observed open
    and close may differ; a missing observation carries the prior known close.
    That carry is a descriptive mark, never evidence of a halt or liquidity.
    """
    out = prices.copy(deep=True)
    out.trade_date = pd.to_datetime(out.trade_date)
    dates = pd.DatetimeIndex(sorted(out.trade_date.unique()))
    adds, notes = [], []
    require(not out.duplicated(['trade_date', 'ts_code']).any(), 'duplicate execution quote')
    for event in events:
        if event['kind'] != 'board':
            continue
        bars = history.loc[history.successor_code.eq(event['new_symbol'])].copy()
        bars.trade_date = pd.to_datetime(bars.trade_date)
        bars = bars.loc[bars.trade_date.le(end)].sort_values('trade_date')
        require(len(bars) > 0 and not bars.trade_date.duplicated().any(), 'missing or duplicate board history')
        require(bars.trade_date.iloc[0] == pd.Timestamp(event['release_date']), 'board release witness differs')
        bars = bars.set_index('trade_date')
        last = float(event['last_known_old_raw_close'])
        source = pd.Timestamp(event['last_known_old_raw_date'])
        ratio = float(event['old_factor'])*float(event['ratio'])/float(event['new_factor'])
        for day in dates[dates >= pd.Timestamp(event['effective_date'])]:
            old = out.trade_date.eq(day) & out.ts_code.eq(event['old_symbol'])
            require(old.sum() == 1, 'old board quote must be unique', symbol=event['old_symbol'], day=str(day))
            exists = (out.trade_date.eq(day) & out.ts_code.eq(event['new_symbol'])).any()
            require(not exists, 'incumbent successor requires separate exact identity')
            if day < pd.Timestamp(event['release_date']):
                op = cl = last
                grade = 'explicit_old_locked_anchor'
            else:
                if day in bars.index:
                    row = bars.loc[day]
                    op, cl = float(row.open_cny_raw_share), float(row.close_cny_raw_share)
                    require(op > 0 and cl > 0 and pd.notna(op) and pd.notna(cl), 'invalid board print')
                    last, source, grade = cl, day, 'same_day_actual_vendor_print'
                else:
                    op = cl = last
                    grade = 'causal_last_known_print_not_halt_evidence'
                adds.append({'trade_date': day, 'ts_code': event['new_symbol'], 'open': op, 'close': cl,
                    'is_suspended': True, 'is_delisted': False, 'up_limit': float('inf'),
                    'down_limit': -float('inf'), 'adv20': float('nan')})
            out.loc[old, ['open', 'close']] = [op*ratio, cl*ratio]
            out.loc[old, 'is_suspended'] = True
            out.loc[old, 'is_delisted'] = False
            notes.append({'trade_date': day, 'old_symbol': event['old_symbol'], 'new_symbol': event['new_symbol'],
                'source_date': source, 'grade': grade, 'execution_allowed': False,
                'amount_capacity_confirmation_tax_cash': 'unknown'})
    if adds:
        out = pd.concat([out, pd.DataFrame(adds)], ignore_index=True)
    return out, pd.DataFrame(notes)


def install_market(account, reference, *, definition_id, cohort, approved_policy_ref=None):
    """Install one frozen market view and execute the original source checks.

    Full market preparation precedes cohort slicing, exactly as in the admitted
    annual path. Account holdings/cash never enter this input operation.
    """
    workspace = Path.cwd()
    body = read_json(verify_ref(reference, workspace))
    require(body.get('schema') == 'signal_fsta_market_v1', 'unknown FSTA market view')
    selected = body['cohorts'].get(cohort)
    require(selected is not None and selected['window'] == account.account_window,
            'market view leaves frozen cohort')
    locked_source = (selected['locked_source_refs'].get(definition_id)
                     if 'locked_source_refs' in selected else selected['locked_source_ref'])
    require(locked_source is not None, 'definition absent from frozen market source')
    verify_ref(locked_source, workspace)
    preparation = body['preparation_window']
    require(preparation['start'] <= selected['window']['start'] <= selected['window']['end'] <= preparation['end'],
            'cohort leaves market preparation window')
    # The original continuous input window also fixes row identity. Prepare
    # that complete panel first, then slice annual inputs without rebasing it.
    dates = pd.to_datetime(account.prices.trade_date)
    account.prices = account.prices.loc[dates.between(preparation['start'], preparation['end'])].copy()
    original = read_json(verify_ref(body['board_source_ref'], workspace))
    for event in original['events']:
        for ref in event.get('official_and_vendor_refs', []):
            verify_ref(ref, workspace)
    for ref in original['evidence_refs']:
        verify_ref(ref, workspace)
    history = pd.read_parquet(verify_ref(body['board_history_ref'], workspace))
    account.prices, _ = board_execution_marks(account.prices, original['events'], history,
                                              end=account.prices.trade_date.max())
    FSTAResearch.admit_share_exchange_source(account, body['share_exchange_source_ref'])
    dates = pd.to_datetime(account.prices.trade_date)
    account.prices = account.prices.loc[dates.between(
        account.account_window['start'], account.account_window['end'])].copy()
    # Passing a new definition to a legacy finite source must continue to fail.
    FSTAResearch.admit_locked_valuation_source(account, locked_source,
        definition_id=definition_id, cohort=cohort, approved_policy_ref=approved_policy_ref)
    require(not {event.old_symbol for event in account.share_exchanges} &
            {event.old_symbol for event in account.valuation_rights}, 'overlapping exchange and locked rights')
    account.sources['signal_market_view'] = reference['sha256']
