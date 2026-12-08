"""Form independently funded dynamic ETF grids from a frozen round specification.

A seat function receives price, open, close, amount, eligibility and keyword
arguments control, prior and the frozen strategy parameters. Its input ends at
the actual close. An omitted target date means keep the existing shares.
"""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache
from inspect import Parameter, signature
from hashlib import sha256
from importlib import import_module
from importlib.util import find_spec, module_from_spec
from math import isfinite, lcm
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from quant_research_signals.dynamic_etf import passive_weights


def registered_signals(spec, *, load_verified_bytes=False):
    functions = {}
    verified = {}
    for role, declaration in spec['signals'].items():
        module, name = declaration['function'].rsplit('.', 1)
        if not module.startswith('quant_research_signals.'):
            raise ValueError('seat function outside signal library')
        if load_verified_bytes:
            module_spec = find_spec(module)
            if module_spec is None or not module_spec.origin:
                raise ValueError(f'missing signal module for {role}')
            path = Path(module_spec.origin)
        else:
            source = import_module(module)
            path = Path(source.__file__)
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != declaration['source_sha256']:
            raise ValueError(f'frozen signal source differs for {role}')
        if load_verified_bytes:
            # A persistent formation process can still have the previous round's module in sys.modules.
            if module not in verified:
                fresh = module_from_spec(module_spec)
                exec(compile(raw, str(path), 'exec', dont_inherit=True), fresh.__dict__)
                verified[module] = fresh
            source = verified[module]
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


_PANEL_ARGS = {'price':'price', 'opens':'open', 'closes':'close', 'amount':'amount'}


@lru_cache(maxsize=256)
def _declared_panels(select):
    params = signature(select).parameters
    if any(p.kind == Parameter.VAR_KEYWORD for p in params.values()):
        return tuple(_PANEL_ARGS.values())
    return tuple(key for arg,key in _PANEL_ARGS.items() if arg in params)


def signal_panels(rule, select):
    # R93 predates explicit declarations. These five source-pinned functions
    # take **kwargs for compatibility and consume price plus the eligibility row.
    if rule.get('source_sha256') == 'a8dc1ee37427d79175647fa27fe3dda501954e173ca288feeb0aa298719626a7':
        return ('price',)
    if 'input_panels' not in rule:
        return _declared_panels(select)
    keys = tuple(rule['input_panels'])
    if not set(keys) <= set(_PANEL_ARGS.values()):
        raise ValueError('unknown signal input panel')
    return keys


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
    keys = signal_panels(rule, select)
    inputs = {arg: window(frames[key]) for arg, key in _PANEL_ARGS.items() if key in keys}
    chosen = frozenset(select(**inputs, eligible=mask[keep], prior=prior, control=control,
                              **extra, **rule.get('parameters', {})))
    if not chosen <= set(mask.index[keep]):
        raise ValueError('signal selected a symbol outside its historical scope')
    return chosen


def _form_world(mode, frames, functions, spec, cohorts, sample):
    calendar = frames['price'].index
    names = {code:f'blind_{i}' for i,code in enumerate(reversed(frames['price'].columns))}
    if mode == 'u6':
        frames = {k:v.iloc[:,::-1].rename(columns=names) for k,v in frames.items()}
    if mode == 'u7':
        frames = {k:v.set_axis(calendar + pd.Timedelta(days=863)) for k,v in frames.items()}
    factor = market_input(frames, spec['signals'].values())
    output = {}
    started = perf_counter()
    probe_seconds = 0.
    restore = {v:k for k,v in names.items()}
    for cohort, dates in cohorts.items():
        positions = calendar.get_indexer(dates[:-1])
        targets = {}
        for role, peer in zip(spec['candidate_ids'], spec['direct_controls'], strict=True):
            rule = spec['signals'][role]
            for arm, control in ((role, False), (peer, True)):
                prior, grid = frozenset(), {}
                for i in positions[::rule['step']]:
                    chosen = _formation(frames, i, rule, functions[role], prior, control, factor=factor)
                    day = calendar[i]
                    if mode == 'normal' and day in sample[cohort]:
                        start = perf_counter()
                        if _formation(frames, i, rule, functions[role], prior, control, truncated=True) != chosen:
                            raise ValueError(f'prefix formation differs for {cohort}/{arm}/{day}')
                        probe_seconds += perf_counter() - start
                    if not rule.get('changes_only', False) or chosen != prior:
                        original = (restore[s] for s in chosen) if mode == 'u6' else chosen
                        grid[day.date().isoformat()] = dict.fromkeys(sorted(original), 1/len(chosen)) if chosen else {}
                    prior = chosen
                targets[arm] = grid
        output[cohort] = targets
    return output, perf_counter() - started - probe_seconds, probe_seconds


def form_round(spec, panels, functions, timings=None, *, workers=3):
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
    keys = {'price', 'eligible'}.union(*(signal_panels(rule, functions[r]) for r,rule in spec['signals'].items()))
    frames = {key:panels[key] for key in keys}
    modes = ('normal', 'u6', 'u7')
    args = (frames, functions, spec, cohorts, sample)
    # Locally supplied callables can be unpicklable, including CLI fixtures.
    executor = ProcessPoolExecutor if all(f.__module__.startswith('quant_research_signals.')
                                          for f in functions.values()) else ThreadPoolExecutor
    with executor(max_workers=workers) as pool:
        futures = {mode:pool.submit(_form_world, mode, *args) for mode in modes} if workers > 1 else {}
        start = perf_counter()
        passive = {}
        for cohort, dates in cohorts.items():
            positions = calendar.get_indexer(dates[:-1])
            passive[cohort] = {}
            for base in spec['passives']:
                top = {'Passive-Top20-Liq':20, 'Passive-Full-Equal':None}[base]
                for step in spec['grids']:
                    passive[cohort][f'{base}-{step}'] = {
                        calendar[i].date().isoformat():passive_weights(panels['liquidity'].iloc[i], top=top)
                        for i in positions[::step]}
        elapsed = dict(passive=perf_counter()-start)
        output = None
        for mode in modes:
            targets, elapsed[mode], probes = futures[mode].result() if futures else _form_world(mode, *args)
            if mode == 'normal':
                output = targets
                elapsed['sampled_prefix'] = probes
            elif targets != output:
                raise ValueError(f'blind formation differs for {mode}')
    for cohort in output:
        output[cohort].update(passive[cohort])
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


def account_results(receipt, *, table_reader=None):
    """Read original verified account rows, retaining the calendar and net cash attribution."""
    from quant_research.continuity.account_summary import trend_pnl
    from quant_research.core.evaluation import metrics
    from quant_research.core.lookahead_diagnostics import c2_concentration, c9_cashflow_conservation
    results = {}
    for account in receipt['accounts']:
        refs = {row['name']:row for row in account['tables']}
        def table(name):
            if table_reader is not None:
                return table_reader(account, name)
            ref = refs[name+'.parquet']
            path = Path(ref['path'])
            if path.stat().st_size != ref['bytes'] or sha256(path.read_bytes()).hexdigest() != ref['sha256']:
                raise ValueError('verified account table changed')
            return pd.read_parquet(path)
        equity = table('daily_equity')
        daily = pd.Series(equity.daily_return.to_numpy(),index=pd.DatetimeIndex(equity.trade_date))
        stock='accounting.parquet' in refs
        ledger = table('accounting' if stock else 'daily_account')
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
            actions=table('corporate_actions')
            if stock:
                fills=table('orders')
                position=table('positions')
                pnl=position.pivot_table(index='trade_date',columns='ts_code',values='pnl_contribution_cny',
                                         aggfunc='sum').reindex(dates,fill_value=0).fillna(0)
                np.testing.assert_allclose(pnl.sum(axis=1),nav.diff().fillna(nav.iloc[0]-100000.),atol=1e-6,rtol=0)
            else:
                fills=table('fills')
                pnl = trend_pnl(dict(daily_account=ledger,fills=fills,positions=table('positions'),
                                     corporate_actions=actions,execution_contract=table('execution_contract')))
            asset = pnl.sum().to_dict()
            yearly = pnl.sum(axis=1).groupby(dates.year).sum().to_dict()
            book = ledger.set_index('trade_date')
            ex = (book.receivables.diff().fillna(book.receivables)+book.settlement_cashflow if stock else
                  actions[actions.kind.eq('dividend_ex')].groupby('trade_date').receivable_delta.sum())
            wealth = pd.DataFrame(dict(prior_wealth=book.reported_nav.shift().fillna(100000.),
                ending_wealth=book.reported_nav,price_pnl=book.market_value.diff().fillna(book.market_value)-book.signed_fill_notional,
                fees=book.cost))
            wealth["direct_stock_dividend" if stock else "etf_distribution"]=ex.reindex(book.index,fill_value=0)
            if stock:
                assessed = fills.groupby("trade_date").dividend_tax_cny.sum().reindex(book.index,fill_value=0)
                wealth["taxes"] = assessed
                wealth["fees"] = book.cost - assessed
            summary.update(asset_pnl=asset,year_pnl=yearly,C2=c2_concentration(asset,yearly),
                           C9=c9_cashflow_conservation(wealth),fills=int(fills.fill_quantity.ne(0).sum()),
                           slippage=float((fills.slippage_cny if stock else fills.slippage_cost).sum()))
        results[account['role'],account['scenario']] = (summary,daily)
    return results


def funded_pipeline(labels, prepare, submit, verify, *, session_counts=None, prepare_workers=1):
    """Prepare disjoint studies concurrently. Only the calling owner submits and verifies."""
    from contextvars import copy_context
    labels = list(labels)
    if session_counts is not None:
        labels.sort(key=session_counts.__getitem__, reverse=True)
    with ThreadPoolExecutor(max_workers=prepare_workers) as pool:
        work = iter(labels)
        futures = {}
        def enqueue():
            label = next(work, None)
            if label is not None:
                futures[label] = pool.submit(copy_context().run, prepare, label)
        for _ in range(prepare_workers):
            enqueue()
        for label in labels:
            formed = futures.pop(label).result()
            submitted = submit(label, formed)
            enqueue()
            yield label, verify(label, submitted)
