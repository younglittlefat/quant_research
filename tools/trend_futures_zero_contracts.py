"""Auditable zero-contract equivalence for the original futures sizing rule.

This proves a narrow case using an actual audited ETF parent account. It is not
a funded futures engine; a single nonzero request makes the proof fail.
"""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require


def zero_contract_evidence(weights, account, mapping, *, delay):
    require(delay in [1, 2], 'unknown derivative execution delay')
    dates = pd.DatetimeIndex(pd.to_datetime(account.trade_date))
    require(dates.is_unique and dates.is_monotonic_increasing, 'parent account calendar invalid')
    require(weights.index.is_unique and weights.columns.is_unique and
        np.isfinite(weights.to_numpy()).all(), 'derivative target identity invalid')
    require(np.isfinite(account.reported_nav).all() and account.reported_nav.gt(0).all(), 'parent NAV invalid')
    require(not mapping.duplicated(['execution_date', 'root_code']).any(), 'futures mapping identity duplicated')
    desired = weights.reindex(dates, fill_value=0.).shift(delay, fill_value=0.)
    prices = mapping.pivot(index='execution_date', columns='root_code', values='current_close').reindex(index=dates, columns=weights.columns)
    units = mapping.pivot(index='execution_date', columns='root_code', values='proposed_multiplier').reindex(index=dates, columns=weights.columns)
    contracts = mapping.pivot(index='execution_date', columns='root_code', values='current_contract').reindex(index=dates, columns=weights.columns)
    active = desired.ne(0.)
    available = np.isfinite(prices) & prices.gt(0) & np.isfinite(units) & units.gt(0) & contracts.notna()
    fractional = desired.abs().mul(account.reported_nav.to_numpy(), axis=0) / (prices * units)
    quantities = np.floor(fractional).mul(np.sign(desired)).where(active, 0.)
    rows = []
    for number, date in enumerate(dates):
        for root in desired.columns[active.loc[date]]:
            valid = bool(available.loc[date, root])
            rows.append(dict(trade_date=date, formation_date=dates[number - delay], root_code=root,
                target_weight=float(desired.loc[date, root]), parent_nav_cny=float(account.reported_nav.iloc[number]),
                mapping_ts_code=contracts.loc[date, root], price=prices.loc[date, root], multiplier=units.loc[date, root],
                source_usable=valid, fractional_contracts=float(fractional.loc[date, root]) if valid else None,
                requested_contracts=int(quantities.loc[date, root]) if valid else None,
                reason='below_one_contract' if valid and quantities.loc[date, root] == 0 else 'nonzero_contract_requires_funded_execution' if valid else 'missing_contract_price_or_unit'))
    evidence = pd.DataFrame(rows, columns=['trade_date', 'formation_date', 'root_code', 'target_weight', 'parent_nav_cny',
        'mapping_ts_code', 'price', 'multiplier', 'source_usable', 'fractional_contracts', 'requested_contracts', 'reason'])
    missing = int((active & ~available).to_numpy().sum())
    nonzero = int((active & available & quantities.ne(0)).to_numpy().sum())
    proved = missing == 0 and nonzero == 0
    return evidence, dict(status='zero_contract_equivalence_proved' if proved else 'zero_contract_equivalence_not_proved',
        sessions=len(dates), roots=len(weights.columns), active_cells=len(rows), missing_active_cells=missing,
        nonzero_requested_cells=nonzero,
        maximum_fractional_contract=float(fractional.where(active & available).max().max()) if bool((active & available).to_numpy().any()) else None,
        proof='Both books start with no derivative position. At each close, zero prior derivative holdings imply zero derivative PnL; actual ETF parent NAV is therefore the sizing NAV. Every usable original integer sizing request is zero, so derivative fees, holdings and margin remain zero. Induction establishes equality for this exact account, targets, quote mapping and delay only.' if proved else None,
        boundary='Parent account and exact ETF target/execution identity must be independently audited and source-qualified in a registered trial. Missing active quotes are not zero orders. No inference to another capital, cohort, source or nonzero derivative path.')
