"""FIRE67 pre-return policy draft; historical descriptive comparisons only."""
from __future__ import annotations

from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd

from quant_research.lanes import stocks

ROOT = Path(__file__).resolve().parents[3]
PRIOR = ROOT / 'tools/research/research-c3e3d6140d88438691572b9ac79dea23/policy.py'
spec = importlib.util.spec_from_file_location('fire66_source_for_fire67', PRIOR)
f66 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f66)
f64 = f66.f64
BONDS = ('511010.SH', '511260.SH')
KEYS = ('gap_repair', 'inventory_receipts', 'peer_coloss', 'stress_sell_gate', 'loss_run')


def actions(market):
    return f66.actions(market)


def source_frame(adapter, events):
    frame = f66.source_frame(adapter, events)
    previous = f64.f55._previous(adapter.context.snapshot('stocks'), 'balance_detail',
                                 ['total_assets', 'accounts_receiv', 'inventories',
                                  'acct_payable', 'accounts_pay'], 'prior67_wc')
    frame = frame.merge(previous, on=['ts_code', 'end_date'], how='left', validate='many_to_one')
    return frame


def _base_pool(frame, day, events):
    return f66._base_pool(frame, day, events, lot_cap=43000.)


def _exclusions(events):
    return {(pd.Timestamp(e.ex_date), e.ts_code) for e in events.itertuples()
            if pd.notna(e.ex_date) and (e.cash_per_share > 0 or e.share_ratio != 0)}


def _history(market, p, day, span, exclusions):
    end = market.day_index[day]
    idx = np.arange(end - span + 1, end + 1)
    assert len(idx) == span and idx[0] >= 1 and idx[-1] < len(market.calendar), (day, span, idx[0])
    js = np.asarray([market.code_index[c] for c in p.ts_code], dtype=int)
    open_ = market.arrays['open'][idx[:, None], js[None, :]]
    close = market.arrays['close'][idx[:, None], js[None, :]]
    prev_close = market.arrays['close'][(idx - 1)[:, None], js[None, :]]
    volume = market.arrays['volume'][idx[:, None], js[None, :]]
    prev_volume = market.arrays['volume'][(idx - 1)[:, None], js[None, :]]
    valid = (np.isfinite(open_) & np.isfinite(close) & np.isfinite(prev_close) &
             np.isfinite(volume) & np.isfinite(prev_volume) & (open_ > 0) &
             (close > 0) & (prev_close > 0) & (volume > 0) & (prev_volume > 0))
    for col, code in enumerate(p.ts_code):
        for row, i in enumerate(idx):
            date = market.calendar[i]
            if ((date, code) in market.suspensions or
                    (market.calendar[i - 1], code) in market.suspensions or
                    (date, code) in exclusions):
                valid[row, col] = False
    gap = np.where(valid, np.log(open_ / prev_close), np.nan)
    intra = np.where(valid, np.log(close / open_), np.nan)
    daily = np.where(valid, np.log(close / prev_close), np.nan)
    return idx, js, valid, gap, intra, daily


def _gap_pool(frame, day, market, events):
    p = _base_pool(frame, day, events)
    _, _, valid, gap, intra, daily = _history(market, p, day, 60, _exclusions(events))
    count = valid.sum(axis=0)
    negative = np.isfinite(gap) & (gap < 0)
    count_neg = negative.sum(axis=0)
    candidate = np.divide(np.nansum(np.where(negative, intra, 0.), axis=0), count_neg,
                          out=np.full(len(p), np.nan), where=count_neg > 0)
    p['candidate_raw'] = candidate
    p['control_raw'] = np.nanmean(intra, axis=0)
    p['parent_raw'] = -np.sqrt(np.nanmean(np.minimum(gap, 0.) ** 2, axis=0))
    p['extra_raw'] = p.paid_yield_1y
    p['valid_pairs'] = count
    p['negative_gaps'] = count_neg
    p = p[(p.valid_pairs >= 45) & (p.negative_gaps >= 8)].replace([np.inf, -np.inf], np.nan)
    p = p[p[['candidate_raw', 'control_raw', 'parent_raw', 'extra_raw']].notna().all(axis=1)].copy()
    assert p.groupby('industry').size().clip(upper=2).sum() >= 10, (day, 'gap capacity')
    return p


def _inventory_pool(frame, day, events):
    p = _base_pool(frame, day, events)
    payable = p.acct_payable.combine_first(p.accounts_pay)
    prior_payable = p.prior67_wc_acct_payable.combine_first(p.prior67_wc_accounts_pay)
    valid = (p.f57_source_nonfinancial &
             ~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融') &
             p.prior67_wc_visible.le(day) & p.balance_detail_visible.le(day) &
             p.p_cash_visible.le(day) & p.prior_p_cash_visible.le(day) &
             p.prior67_wc_accounts_receiv.notna() & p.accounts_receiv.notna() &
             p.prior67_wc_inventories.notna() & p.inventories.notna() &
             payable.notna() & prior_payable.notna() &
             p.p_cash_c_fr_sale_sg.notna() & p.prior_p_cash_c_fr_sale_sg.gt(0) &
             p.prior67_wc_total_assets.gt(0) & p.total_assets.gt(0) &
             p.n_cashflow_act.notna() & p.payable_margin.notna() &
             p.cashflow_visible.le(day) & p.available_at.le(day) &
             (day-p.end_date).dt.days.between(0,550) &
             p.prior_p_cash_available.lt(day) & p.p_cash_available.le(day))
    p = p[valid].copy()
    payable = payable.loc[p.index]
    prior_payable = prior_payable.loc[p.index]
    p['inventory_decline'] = ((p.prior67_wc_inventories - p.inventories) /
                              p.prior67_wc_total_assets)
    p['customer_receipts_growth'] = ((p.p_cash_c_fr_sale_sg - p.prior_p_cash_c_fr_sale_sg) /
                                      p.prior_p_cash_c_fr_sale_sg)
    p['control_raw'] = p.inventory_decline
    p['parent_raw'] = p.customer_receipts_growth
    p['candidate_raw'] = np.minimum(p.inventory_decline.rank(pct=True, method='average'),
                                    p.customer_receipts_growth.rank(pct=True, method='average'))
    old_wc = p.prior67_wc_accounts_receiv + p.prior67_wc_inventories - prior_payable
    new_wc = p.accounts_receiv + p.inventories - payable
    p['f56_wc_release'] = (old_wc - new_wc) / p.prior67_wc_total_assets
    p['extra_raw'] = stocks.residual_score(p, p.f56_wc_release)
    p = p.replace([np.inf, -np.inf], np.nan)
    p = p[p[['candidate_raw', 'control_raw', 'parent_raw', 'extra_raw']].notna().all(axis=1)].copy()
    assert p.groupby('industry').size().clip(upper=2).sum() >= 10, (day, 'inventory capacity')
    return p


def _leave_one_out_median(loss):
    """Median peer loss per day, exactly excluding each evaluated stock."""
    out = np.full_like(loss, np.nan, dtype=float)
    for t in range(loss.shape[0]):
        values = loss[t]
        ok = np.flatnonzero(np.isfinite(values))
        n = len(ok)
        if n < 21:
            continue
        order = ok[np.argsort(values[ok], kind='mergesort')]
        sorted_values = values[order]
        rank = np.arange(n)
        if n % 2:
            k = n // 2
            peer = np.where(rank < k,
                            (sorted_values[k] + sorted_values[k + 1]) / 2.,
                            np.where(rank == k,
                                     (sorted_values[k - 1] + sorted_values[k + 1]) / 2.,
                                     (sorted_values[k - 1] + sorted_values[k]) / 2.))
        else:
            k = n // 2
            peer = np.where(rank < k, sorted_values[k], sorted_values[k - 1])
        out[t, order] = peer
    return out


def _peer_pool(frame, day, market, events):
    p = _base_pool(frame, day, events)
    _, _, valid, _, _, daily = _history(market, p, day, 240, _exclusions(events))
    own_loss = np.maximum(-daily, 0.)
    peer_loss = _leave_one_out_median(own_loss)
    shared_daily = np.where(np.isfinite(peer_loss), daily, np.nan)
    shared_loss = np.maximum(-shared_daily, 0.)
    joint = shared_loss * peer_loss
    count = (np.isfinite(joint) & valid).sum(axis=0)
    p['candidate_raw'] = -np.nanmean(joint, axis=0)
    p['control_raw'] = -np.sqrt(np.nanmean(shared_loss ** 2, axis=0))
    p['parent_raw'] = -np.nanstd(shared_daily, axis=0, ddof=1)
    p['extra_raw'] = p.paid_yield_1y
    p['valid_days'] = count
    p = p[p.valid_days >= 180].replace([np.inf, -np.inf], np.nan)
    p = p[p[['candidate_raw', 'control_raw', 'parent_raw', 'extra_raw']].notna().all(axis=1)].copy()
    assert p.groupby('industry').size().clip(upper=2).sum() >= 10, (day, 'peer capacity')
    return p


def _stress_pool(frame, day, market, events):
    p = _base_pool(frame, day, events)
    idx, js, valid, _, _, daily = _history(market, p, day, 240, _exclusions(events))
    assert np.isfinite(daily).sum(axis=1).min() >= 20, (day, 'market median source')
    median = np.nanmedian(daily, axis=1)
    assert np.isfinite(median).all() and len(median) == 240
    # Exact 60 sessions; chronological date resolves equal cross-sectional medians.
    order = np.lexsort((idx, median))
    stress = np.zeros(240, dtype=bool)
    stress[order[:60]] = True
    assert stress.sum() == 60, (day, 'stress sessions', stress.sum())
    op = market.arrays['open'][idx[:, None], js[None, :]]
    volume = market.arrays['volume'][idx[:, None], js[None, :]]
    adv20 = market.arrays['adv20'][idx[:, None], js[None, :]]
    up = market.arrays['up_limit'][idx[:, None], js[None, :]]
    down = market.arrays['down_limit'][idx[:, None], js[None, :]]
    lots = np.floor(adv20 * .01 / op / 100.) * 100.
    bad_open = ~np.isfinite(op) | (op <= 0)
    bad_volume = ~np.isfinite(volume) | (volume <= 0)
    bad_adv = ~np.isfinite(adv20) | (adv20 <= 0)
    bad_limit = ~np.isfinite(up) | ~np.isfinite(down) | (op >= up - 1e-6) | (op <= down + 1e-6)
    bad_lot = ~np.isfinite(lots) | (lots < 100)
    suspended = np.zeros_like(bad_open, dtype=bool)
    # Fixed 60/240 denominators are execution sessions. Price-return invalidity
    # and a cash ex-date do not automatically make a mature 100-share lot unsellable.
    executable = (np.isfinite(op) & (op > 0) & np.isfinite(volume) & (volume > 0) &
                  np.isfinite(adv20) & (adv20 > 0) & np.isfinite(up) & np.isfinite(down) &
                  (lots >= 100) &
                  (op < up - 1e-6) & (op > down + 1e-6))
    for col, code in enumerate(p.ts_code):
        for row, i in enumerate(idx):
            if (market.calendar[i], code) in market.suspensions:
                executable[row, col] = False
                suspended[row, col] = True
    stress_rate = executable[stress].mean(axis=0)
    full_rate = executable.mean(axis=0)
    p['stress_rate'] = stress_rate
    p['general_rate'] = full_rate
    for label, blocked in [('open', bad_open), ('volume', bad_volume), ('adv', bad_adv),
                           ('limit', bad_limit), ('lot', bad_lot), ('suspended', suspended)]:
        p['stress_failed_' + label] = blocked[stress].sum(axis=0)
    p['stress_denominator'] = int(stress.sum())
    p['general_denominator'] = len(idx)
    p['stress_median_valid_members_min'] = int(np.isfinite(daily).sum(axis=1)[stress].min())
    p['candidate_raw'] = p.paid_yield_1y
    p['control_raw'] = p.paid_yield_1y
    p['parent_raw'] = p.general_rate
    p['extra_raw'] = -p.stress_rate
    p['valid_days'] = valid.sum(axis=0)
    p = p[p.valid_days >= 180].replace([np.inf, -np.inf], np.nan)
    p = p[p[['candidate_raw', 'control_raw', 'parent_raw', 'extra_raw']].notna().all(axis=1)].copy()
    assert p[p.stress_rate.eq(1)].groupby('industry').size().clip(upper=2).sum() >= 10
    return p


def _longest_run(values):
    best = now = 0
    for x in values:
        now = now + 1 if np.isfinite(x) and x < 0 else 0
        best = max(best, now)
    return best


def _loss_pool(frame, day, market, events):
    p = _base_pool(frame, day, events)
    _, _, valid, _, _, daily = _history(market, p, day, 240, _exclusions(events))
    neg = np.isfinite(daily) & (daily < 0)
    loss = np.maximum(-daily, 0.)
    p['candidate_raw'] = -np.asarray([_longest_run(daily[:, j]) for j in range(len(p))])
    p['control_raw'] = -neg.sum(axis=0) / valid.sum(axis=0)
    p['parent_raw'] = -np.sqrt(np.nanmean(loss ** 2, axis=0))
    p['extra_raw'] = p.paid_yield_1y
    p['valid_days'] = valid.sum(axis=0)
    p = p[p.valid_days >= 180].replace([np.inf, -np.inf], np.nan)
    p = p[p[['candidate_raw', 'control_raw', 'parent_raw', 'extra_raw']].notna().all(axis=1)].copy()
    assert p.groupby('industry').size().clip(upper=2).sum() >= 10, (day, 'loss capacity')
    return p


def pool(key, frame, day, market, events):
    if key == 'gap_repair':
        return _gap_pool(frame, day, market, events)
    if key == 'inventory_receipts':
        return _inventory_pool(frame, day, events)
    if key == 'peer_coloss':
        return _peer_pool(frame, day, market, events)
    if key == 'stress_sell_gate':
        return _stress_pool(frame, day, market, events)
    if key == 'loss_run':
        return _loss_pool(frame, day, market, events)
    raise KeyError(key)


def choose(p, key, role):
    if key == 'stress_sell_gate':
        if role == 'candidate':
            p = p[p.stress_rate.eq(1)]
        elif role == 'reverse':
            p = p[p.stress_rate.eq(1)]
    field = {'candidate': 'candidate_raw', 'control': 'control_raw',
             'parent': 'parent_raw', 'extra': 'extra_raw',
             'reverse': 'candidate_raw'}[role]
    tie = 'paid_yield_1y' if ((key == 'loss_run') or
                             (key == 'stress_sell_gate' and role in ('parent', 'extra'))) else None
    return f64._choose(p, field, reverse=(role == 'reverse'), tie_score=tie)


def targets(adapter, key, direction, frame, events, cache):
    role = {1: 'candidate', 0: 'control', 2: 'parent', 3: 'extra', -1: 'reverse'}[direction]
    base, receipt = stocks.targets(frame, adapter.lane, 'paid_price_common', direction=1,
                                   end=adapter.end)
    pieces = []
    states = []
    for day, template in base.groupby('formation_date', sort=True):
        day = pd.Timestamp(day)
        if (key, day) not in cache:
            cache[key, day] = pool(key, frame, day, adapter.market, events)
        p = cache[key, day]
        names = choose(p, key, role)
        field = {'candidate': 'candidate_raw', 'control': 'control_raw',
                 'parent': 'parent_raw', 'extra': 'extra_raw',
                 'reverse': 'candidate_raw'}[role]
        rows = f64._stock_rows(p, day, names, template, field)
        pieces.append(rows)
        state = {'formation': str(day.date()), 'role': role, 'source_pool': len(p),
                 'selected': names}
        if key == 'stress_sell_gate':
            selected = p.set_index('ts_code').loc[names]
            state.update({'stress_gate_pass_pool': int(p.stress_rate.eq(1).sum()),
                          'general_gate_pass_pool': int(p.general_rate.eq(1).sum()),
                          'selected_stress_rates': selected.stress_rate.tolist(),
                          'selected_general_rates': selected.general_rate.tolist()})
        if key == 'gap_repair':
            state['negative_gap_min_selected'] = int(p.set_index('ts_code').loc[names].negative_gaps.min())
        if key == 'inventory_receipts':
            selected = p.set_index('ts_code').loc[names]
            state.update({'selected_inventory_decline_positive': int(selected.inventory_decline.gt(0).sum()),
                          'selected_customer_receipts_growth_positive':
                              int(selected.customer_receipts_growth.gt(0).sum())})
        states.append(state)
    table = pd.concat(pieces, ignore_index=True).sort_values(
        ['formation_date', 'ts_code']).reset_index(drop=True)
    details = {'receipt': receipt, 'decisions': pd.DatetimeIndex(receipt.formation_date),
               'mode': 'formation60',
               'implementation': {'version': 2, 'signal_start': states[0]['formation'],
                                  'required_instruments': list(BONDS),
                                  'participation': {c: 'holding' for c in BONDS}}}
    return table, details, states
