"""Form independently funded dynamic ETF grids from a frozen round specification.

A seat function receives price, open, close, amount, eligibility and keyword
arguments control, prior and the frozen strategy parameters. Its input ends at
the actual close. An omitted target date means keep the existing shares.
"""
from hashlib import sha256
from importlib import import_module
from math import isfinite, lcm
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from quant_research_signals.dynamic_etf import passive_weights


def registered_signals(spec):
    functions = {}
    for role, declaration in spec['signals'].items():
        module, name = declaration['function'].rsplit('.', 1)
        if not module.startswith('quant_research_signals.'):
            raise ValueError('seat function outside signal library')
        source = import_module(module)
        if sha256(Path(source.__file__).read_bytes()).hexdigest() != declaration['source_sha256']:
            raise ValueError(f'frozen signal source differs for {role}')
        fn = getattr(source, name)
        if fn.__module__ != module or fn.__qualname__ != name:
            raise ValueError(f'signal declaration differs for {role}')
        functions[role] = fn
    return functions


def representative_days(cohorts, count=50):
    """Stratify over the nine funded calendars before seeing targets or returns."""
    if not 40 <= count <= 60:
        raise ValueError('representative sample must contain 40 to 60 dates')
    quota, extra = divmod(count, len(cohorts))
    samples = {}
    used = set()
    for index, (name, dates) in enumerate(sorted(cohorts.items())):
        candidates = dates.difference(used).sort_values()
        n = quota + (index < extra)
        if len(candidates) < n:
            raise ValueError(f'insufficient distinct formation dates for {name}')
        selection = candidates[np.linspace(0, len(candidates)-1, n, dtype=int)]
        samples[name] = set(selection)
        used.update(selection)
    return samples


def sample_calendar(spec, calendar):
    cohorts = {name: calendar[(calendar >= start) & (calendar <= end)]
               for name,(start,end) in spec['periods'].items()}
    steps = [rule['step'] for rule in spec['signals'].values()]
    if any(type(step) is not int or step < 1 for step in steps):
        raise ValueError('invalid formation cadence')
    # Prefer dates shared by all cadences. Short or mixed-cadence cohorts can
    # sample from the union of actual formation days instead.
    count = spec.get('prefix_samples',50)
    joint_step = lcm(*steps)
    candidates = {name: dates[:-1:joint_step] for name,dates in cohorts.items()}
    try:
        return representative_days(candidates,count)
    except ValueError:
        candidates = {name: dates[:-1][np.logical_or.reduce(
            [np.arange(len(dates)-1)%step==0 for step in steps])] for name,dates in cohorts.items()}
        return representative_days(candidates,count)


def market_input(panels, rules):
    if any(rule.get('market_factor') == 'anonymous_equal_weight' for rule in rules):
        from quant_research_signals.dynamic_etf_secular import anonymous_market
        return anonymous_market(panels['price'], panels['eligible'])
    return None


def _formation(frames, i, rule, select, prior, control, *, truncated=False, factor=None):
    mask = frames['eligible'].iloc[i]
    if mask.dtype != bool or mask.hasnans:
        raise ValueError('incomplete formation eligibility')
    keep = mask | mask.index.isin(prior)
    lookback = rule['lookback']
    if i < lookback or lookback < 1:
        raise ValueError('missing frozen formation warmup')
    # The prefix check uses dated labels and a physically truncated trailing window.
    def window(panel):
        if truncated:
            return panel.loc[:mask.name].tail(lookback+1).loc[:, keep]
        return panel.iloc[i-lookback:i+1].iloc[:, keep.to_numpy()]
    extra = {}
    if rule.get('market_factor'):
        # Independently rebuild the sampled prefix from all symbols, before cropping columns.
        if truncated or factor is None:
            trailing = {k: frames[k].iloc[i-lookback:i+1] for k in ('price','eligible')}
            tail = market_input(trailing, [rule])
        else:
            tail = factor.iloc[i-lookback:i+1]
        extra['market_factor'] = tail.iloc[-lookback:]
    chosen = frozenset(select(price=window(frames['price']),opens=window(frames['open']),
                              closes=window(frames['close']),amount=window(frames['amount']),
                              eligible=mask[keep],prior=prior,control=control,**extra,**rule.get('parameters', {})))
    if not chosen <= set(mask.index[keep]):
        raise ValueError('signal selected a symbol outside its historical scope')
    return chosen


def form_round(spec, panels, functions, timings=None):
    calendar = panels['price'].index
    symbols = panels['price'].columns
    if (not calendar.is_unique or not calendar.is_monotonic_increasing or not symbols.is_unique
            or any(not frame.index.equals(calendar) or not frame.columns.equals(symbols) for frame in panels.values())):
        raise ValueError('unaligned dynamic market panels')
    ids = spec['candidate_ids']
    controls = spec['direct_controls']
    if len(ids) < 5 or set(ids) != set(functions) or len(set(ids + controls)) != 2*len(ids):
        raise ValueError('round requires distinct candidates and matched controls')
    cohorts = {name: calendar[(calendar >= start) & (calendar <= end)]
               for name, (start, end) in spec['periods'].items()}
    if len(cohorts) != 9 or any(len(dates) < 2 for dates in cohorts.values()):
        raise ValueError('incomplete nine-cohort calendar')
    sample = sample_calendar(spec, calendar)
    # Avoid combining time translation and anonymization into a single oracle.
    names = {code:f'blind_{i}' for i,code in enumerate(reversed(symbols))}
    blind = {k:v.iloc[:,::-1].rename(columns=names) for k,v in panels.items()}
    offset = pd.Timedelta(days=863)
    shifted = {k:v.set_axis(calendar+offset) for k,v in panels.items()}
    factor, blind_factor, shifted_factor = (market_input(world, spec["signals"].values())
                                           for world in (panels, blind, shifted))
    output = {}
    elapsed = dict(normal=0., u6=0., u7=0., sampled_prefix=0., passive=0.)
    for cohort, sessions in cohorts.items():
        targets = {}
        positions = calendar.get_indexer(sessions[:-1])
        for role, control in zip(ids, controls, strict=True):
            rule = spec['signals'][role]
            step = rule['step']
            if type(step) is not int or step < 1:
                raise ValueError('invalid formation cadence')
            # Only compare prefixes on a date when this rule actually forms.
            eligible_positions = positions[::step]
            probes = {calendar.get_loc(day) for day in sample[cohort]}
            for name, direct in ((role, False), (control, True)):
                grid = {}
                prior = frozenset()
                for i in eligible_positions:
                    start = perf_counter()
                    chosen = _formation(panels, i, rule, functions[role], prior, direct, factor=factor)
                    blind_start = perf_counter()
                    anonymous = _formation(blind, i, rule, functions[role],
                                           frozenset(names[s] for s in prior), direct, factor=blind_factor)
                    shift_start = perf_counter()
                    translated = _formation(shifted, i, rule, functions[role], prior, direct, factor=shifted_factor)
                    end = perf_counter()
                    elapsed['normal'] += blind_start - start
                    elapsed['u6'] += shift_start - blind_start
                    elapsed['u7'] += end - shift_start
                    if anonymous != {names[s] for s in chosen} or translated != chosen:
                        raise ValueError(f'blind formation differs for {cohort}/{name}/{calendar[i]}')
                    if i in probes and _formation(panels,i,rule,functions[role],prior,direct,truncated=True) != chosen:
                        raise ValueError(f'prefix formation differs for {cohort}/{name}/{calendar[i]}')
                    if i in probes:
                        elapsed['sampled_prefix'] += perf_counter() - end
                    if not rule.get('changes_only', False) or chosen != prior:
                        grid[calendar[i].date().isoformat()] = dict.fromkeys(sorted(chosen), 1/len(chosen)) if chosen else {}
                    prior = chosen
                targets[name] = grid
        start = perf_counter()
        for base in spec['passives']:
            top = {'Passive-Top20-Liq':20, 'Passive-Full-Equal':None}[base]
            for step in spec['grids']:
                targets[f'{base}-{step}'] = {
                    calendar[i].date().isoformat():passive_weights(panels['liquidity'].iloc[i], top=top)
                    for i in positions[::step]}
        output[cohort] = targets
        elapsed['passive'] += perf_counter() - start
    if timings is not None:
        timings.update(elapsed)
    return output, {k:sorted(d.date().isoformat() for d in v) for k,v in sample.items()}


def supplemental_purposes(calendar_cagr, flags):
    """Choose service reruns from the ordinary continuous account before viewing their results."""
    c3 = flags['C3']
    margin, se = c3['unrounded_return_margin'], c3['bootstrap_se']
    if not all(isfinite(x) for x in (calendar_cagr, margin, se)) or se < 0:
        raise ValueError('missing or invalid main-account diagnostic')
    if calendar_cagr <= .10 and margin <= se:
        return ()
    purposes = ['parameter_neighborhood', 'event_exclusion']
    share = flags['C2']['top_asset_share']
    if share is not None and share > .50:
        purposes.append('single_asset_exclusion')
    return tuple(purposes)


def account_results(receipt):
    """Read original verified account rows, retaining the calendar and net cash attribution."""
    from quant_research.continuity.account_summary import trend_pnl
    from quant_research.core.evaluation import metrics
    from quant_research.core.lookahead_diagnostics import c2_concentration, c9_cashflow_conservation
    results = {}
    for account in receipt['accounts']:
        refs = {row['name']:row for row in account['tables']}
        def table(name):
            ref = refs[name+'.parquet']
            path = Path(ref['path'])
            if path.stat().st_size != ref['bytes'] or sha256(path.read_bytes()).hexdigest() != ref['sha256']:
                raise ValueError('verified account table changed')
            return pd.read_parquet(path)
        equity = table('daily_equity')
        daily = pd.Series(equity.daily_return.to_numpy(),index=pd.DatetimeIndex(equity.trade_date))
        ledger = table('daily_account')
        dates = pd.DatetimeIndex(ledger.trade_date)
        nav = ledger.reported_nav
        if not dates.equals(daily.index) or not dates.is_unique or not dates.is_monotonic_increasing or nav.iloc[0]!=100000:
            raise ValueError('account calendar or funding differs')
        np.testing.assert_allclose(nav/np.r_[100000.,nav.iloc[:-1]]-1,daily,atol=1e-12,rtol=0)
        years = (dates[-1]-dates[0]).days/365.25
        summary = dict(metrics(daily),calendar_cagr=float((nav.iloc[-1]/100000.)**(1/years)-1),
                       total_return=float(nav.iloc[-1]/100000.-1),exposure=float((ledger.market_value/nav).mean()),
                       last_nav=float(nav.iloc[-1]),fees=float(ledger.cost.sum()))
        if account['scenario']=='normal':
            fills, actions = table('fills'), table('corporate_actions')
            pnl = trend_pnl(dict(daily_account=ledger,fills=fills,positions=table('positions'),
                                 corporate_actions=actions,execution_contract=table('execution_contract')))
            asset = pnl.sum().to_dict()
            yearly = pnl.sum(axis=1).groupby(dates.year).sum().to_dict()
            book = ledger.set_index('trade_date')
            ex = actions[actions.kind.eq('dividend_ex')].groupby('trade_date').receivable_delta.sum()
            wealth = pd.DataFrame(dict(prior_wealth=book.reported_nav.shift().fillna(100000.),
                ending_wealth=book.reported_nav,price_pnl=book.market_value.diff().fillna(book.market_value)-book.signed_fill_notional,
                etf_distribution=ex.reindex(book.index,fill_value=0),fees=book.cost))
            summary.update(asset_pnl=asset,year_pnl=yearly,C2=c2_concentration(asset,yearly),
                           C9=c9_cashflow_conservation(wealth),fills=int(fills.fill_quantity.ne(0).sum()),
                           slippage=float(fills.slippage_cost.sum()))
        results[account['role'],account['scenario']] = (summary,daily)
    return results


def funded_pipeline(labels, prepare, submit, verify):
    """Form the next frozen study while one admitted job runs. A single owner submits in order."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=1) as reader:
        pending = None
        for label in labels:
            formed = prepare(label)
            if pending is not None:
                yield prior, pending.result()
            submitted = submit(label, formed)
            prior = label
            pending = reader.submit(verify, label, submitted)
        if pending is not None:
            yield prior, pending.result()
