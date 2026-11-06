"""Case-specific original and src calls, shared by validation and paired timing.

FIRE can use the frozen source-only intermediate for diagnosis or the original
checkpoint prefix with its separately frozen raw-input contract.
"""
from pathlib import Path
import ast
import sys
from types import SimpleNamespace

import pandas as pd

from quant_research.adapters.storage import file_hash
from quant_research.continuity.execution import provider_call, provider_dependencies
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import adapter
from quant_research_signals import aer, equity, fire, preparation, sector, trend, holdouts
from quant_research_signals.model import SignalSpec

ROOT = Path(__file__).resolve().parents[2]
LIMITS = {
    'fsta': ('Original FSTA source, historical exposure and adjusted-price continuous-unit limitations remain.',),
    'trend': ('Original retained-vintage and exposed historical-window restrictions remain.',),
    'fire': ('Current-vintage historical statements; same-day fiscal tie reproduction is frozen, not first-publication PIT.',),
    'emn': ('Retained historical financial vintages and exposed 2024-2026 cohort; no first-publication proof.',),
    'aer': ('Historically exposed cohort; original retained-vintage and qualification restrictions remain.',),
}


def fire_raw_preparation(contract, raw):
    """Original source checkpoint through the last statement before any write."""
    from quant_research_signals.model import require
    source = raw['source']
    for name, ref in contract['inputs'].items():
        source_ref = (raw['snapshots']['fire']['entries']['market.json'] if name == 'fire_market'
                      else raw['snapshots']['stocks']['entries'][name])
        require(source_ref['sha256'] == ref['sha256'],
                'FIRE original/new snapshot input differs: '+name)
    for name in ('lanes/adapters.py', 'adapters/market_inputs.py', 'core/experiment.py',
                 'core/admission.py', 'markets/book.py', 'lanes/capital.py'):
        require(file_hash(ROOT/'src/quant_research'/name) == source[name]['sha256'], 'original shared source differs: '+name)
    old_storage = ast.parse(Path(source['adapters/storage.py']['path']).read_bytes())
    new_storage = ast.parse((ROOT/'src/quant_research/adapters/storage.py').read_bytes())
    for name in ('Snapshot', 'file_hash', 'timing_context', 'ResearchTiming'):
        old_node = next(n for n in old_storage.body if getattr(n, 'name', None) == name)
        new_node = next(n for n in new_storage.body if getattr(n, 'name', None) == name)
        require(ast.dump(old_node, include_attributes=False) == ast.dump(new_node, include_attributes=False),
                'original storage component differs: '+name)
    snapshot_root = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
    import json
    for name in ('stocks', 'fire'):
        manifest = json.loads((snapshot_root/name/'manifest.json').read_bytes())
        require(canonical_hash(manifest) == raw['snapshots'][name]['identity'] == contract['snapshot_identities'][name],
                'original raw snapshot identity differs: '+name)
    checkpoint = ROOT/'tools/research/research-1794955741af479ebd122f6c96d10f39/source_checkpoint_v2.py'
    prior = ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
    require(file_hash(checkpoint) == raw['checkpoint']['sha256'], 'original checkpoint source differs')
    require(file_hash(prior) == raw['prior55']['sha256'], 'original prior source differs')
    aliases = {'quant_research.lanes.stocks': source['lanes/stocks.py'],
               'quant_research.lanes.fire_reference': source['lanes/fire_reference.py'],
               'quant_research.lanes.fire_complements': source['lanes/fire_complements.py']}
    provider = {'entrypoint': raw['checkpoint'], 'dependencies': [*aliases.values(), raw['checkpoint']],
                'dependency_modules': aliases, 'dependency_mode': 'frozen'}
    tree = ast.parse(Path(raw['checkpoint']['path']).read_bytes())
    stops = [i for i, node in enumerate(tree.body) if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
             and isinstance(node.value.func, ast.Attribute) and isinstance(node.value.func.value, ast.Name)
             and node.value.func.value.id == 'OUT' and node.value.func.attr == 'mkdir']
    require(len(stops) == 1, 'original checkpoint write boundary differs')
    prefix = ast.fix_missing_locations(ast.Module(body=tree.body[:stops[0]], type_ignores=[]))
    with provider_dependencies(provider, ROOT, strict=True) as sources:
        namespace = {'__file__': str(checkpoint), '__name__': '_signal_adoption_original_fire_source_checkpoint'}
        exec(compile(prefix, str(checkpoint), 'exec'), namespace)
        frame = namespace['g']
    return frame, sources, namespace['a'].market.actions


def original(case, contract, view, *, fire_raw=None):
    """Only this isolated A side may execute SHA-pinned historical sources."""
    values = view.values if view is not None else {}
    if case == 'trend':
        request = values['request']
        providers = {'candidate': request['trial']['candidate'],
                     **{'control:'+name: p for name, p in request['trial']['controls'].items()}}
        outputs, sources = {}, {}
        for role, provider in providers.items():
            result = provider_call(provider, {**request, 'workspace': str(ROOT)}, ROOT)
            outputs[role] = result['targets'], result['details']
            sources[role] = result['_dependency_receipt']
        return outputs, sources, {}
    if case == 'fsta':
        aliases = {name: contract['original_computation_dependencies'][path] for name, path in [
            ('quant_research.markets.weight_integrity', 'markets/weight_integrity.py'),
            ('quant_research.markets.weight_account', 'markets/weight_account.py'),
            ('quant_research.lanes.fsta_definitions', 'lanes/fsta_definitions.py'),
            ('quant_research.lanes.fsta', 'lanes/fsta.py')]}
        name = '_signal_adoption_fsta05_original'
        aliases[name] = contract['frozen_original_refs']['driver']
    elif case == 'fire':
        refs = contract['original_refs']
        driver = ROOT/'tools/research/research-1794955741af479ebd122f6c96d10f39/study_v3.py'
        prior55 = ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
        prior56 = ROOT/'tools/research/research-c3171e3edafa4ca8afc1e0bb8ebac48b/study.py'
        for path, key in ((driver, 'study'), (prior55, 'prior55'), (prior56, 'prior56')):
            if file_hash(path) != refs[key]['sha256']:
                raise ValueError('original dynamically loaded source differs: '+key)
        name = '_signal_adoption_fire57_original'
        aliases = {'quant_research.lanes.stocks': contract['shared_original_refs']['lanes/stocks.py'],
                   name: {'path': str(driver), 'sha256': refs['study']['sha256']}}
        raw_frame, raw_sources, raw_actions = fire_raw_preparation(contract, fire_raw) if fire_raw is not None else (None, None, None)
    elif case == 'emn':
        refs = contract['original_refs']
        name = '_signal_adoption_emn54_original'
        aliases = {'quant_research.lanes.stocks': refs['stocks'], 'provider': refs['provider'], name: refs['campaign']}
    elif case == 'aer':
        name = '_signal_adoption_a197_original'
        aliases = {name: contract['original_refs']['code']}
    else:
        raise ValueError('unknown original case')
    provider = {'entrypoint': aliases[name], 'dependencies': list(aliases.values()),
                'dependency_modules': aliases, 'dependency_mode': 'frozen'}
    extra = {}
    with provider_dependencies(provider, ROOT, strict=True) as sources:
        old = sys.modules[name]
        if case == 'fsta':
            old_fsta = sys.modules['quant_research.lanes.fsta']
            snapshot = SimpleNamespace(table=lambda key: values[key].copy(), identity=contract['source_identity'])
            research = old_fsta.FSTAResearch.__new__(old_fsta.FSTAResearch)
            research.base = values['base_targets'][['formation_date', 'ts_code', 'subindustry', 'target_weight']].copy()
            research.base.formation_date = pd.to_datetime(research.base.formation_date)
            research.calendar = pd.DatetimeIndex(sorted(pd.to_datetime(values['prices'].trade_date).unique()))
            research.base = research.base[research.base.formation_date < research.calendar[-2]].reset_index(drop=True)
            research.snapshot, research.frames = snapshot, {}
            research.features = old_fsta.build_features(snapshot, research.base)
            old.add_features(research)
            outputs = {role: research.targets(contract.get('strategy_key', 'turnover_stability'), direction)
                       for role, direction in contract['original_roles'].items()}
        elif case == 'fire':
            old.FRAME = Path(refs['source_frame']['path'])
            if raw_frame is not None:
                class CheckpointPandas:
                    def __getattr__(self, name):
                        return getattr(pd, name)
                    def read_parquet(self, path, *args, **kwargs):
                        if Path(path) != old.FRAME:
                            raise ValueError('original read left frozen checkpoint')
                        return raw_frame.copy()
                old.pd = CheckpointPandas()
            if contract.get('strategy_key') == 'margin_retention' and raw_actions is None:
                raise ValueError('retention original requires real raw actions')
            seed = SimpleNamespace(lane='bank_fire_cashflow', end='2025-12-31',
                market=SimpleNamespace(actions=raw_actions if raw_actions is not None else
                                       pd.DataFrame(columns=['event_id', 'pay_date'])))
            old.prior.Context = lambda *a, **k: None
            old.prior.FIRERound6 = lambda *a, **k: seed
            old.reference = lambda path: {'path': str(path), 'sha256': refs['study']['sha256']}
            research = old.adapter()
            outputs = {role: research.targets(contract.get('strategy_key', 'incremental_gross'), direction)
                       for role, direction in contract['original_roles'].items()}
            extra = {'original_preparation': ('original raw checkpoint prefix' if raw_frame is not None else
                                             'frozen intermediate; full original input preparation not yet timed'),
                     'raw_source_dependencies': raw_sources,
                     'dynamic_sources': {key: refs[key] for key in ('prior55', 'prior56')}}
            if raw_frame is not None:
                extra['raw_intermediate'] = raw_frame
            if contract.get('strategy_key') == 'margin_retention':
                extra['formation_state'] = {role: research.state_receipts['margin_retention:'+role]
                                            for role in ('candidate', 'control', 'reverse')}
        elif case == 'emn':
            snapshot = SimpleNamespace(table=lambda key: values[key].copy())
            quotes = pd.concat([values['quotes'], values['quote_supplement']], ignore_index=True)
            calendar = pd.DatetimeIndex(sorted(pd.to_datetime(quotes.trade_date).unique()))
            seed = SimpleNamespace(snapshot=snapshot, market=SimpleNamespace(calendar=calendar))
            decisions = pd.DatetimeIndex(contract['accounts']['candidate']['identity']['decision_dates'])
            old.add_features(seed, decisions)
            outputs = {role: old.candidate_targets(seed, contract.get('strategy_key', 'working_capital_release'), direction)
                       for role, direction in contract['original_roles'].items()}
        else:
            base = values['base'].copy()
            base.formation_date = pd.to_datetime(base.formation_date)
            base = base.set_index('formation_date').reindex(columns=contract['execution_codes'], fill_value=0.)
            window = contract['cohort']
            base = base.loc[window['start']:window['end']]
            base.index.name = None
            returns = values['returns'].copy()
            returns.trade_date = pd.to_datetime(returns.trade_date)
            returns = returns.set_index('trade_date')
            if 'generator_inputs' in contract:
                arguments = {'base': base, 'returns': returns}
                for key in contract['generator_inputs']:
                    if key in arguments:
                        continue
                    value = values[key].copy()
                    if isinstance(value, pd.DataFrame):
                        for col in ('trade_date', 'available_at', 'formation_date'):
                            if col in value:
                                value[col] = pd.to_datetime(value[col])
                        if 'trade_date' in value:
                            value = value.set_index('trade_date')
                    elif key == 'schedules':
                        rows = value['schedules']
                        value = {row['schedule_id']: row for row in rows}
                        if len(value) != len(rows):
                            raise ValueError('duplicate original schedules')
                    elif key == 'calendar':
                        value = pd.DatetimeIndex(sorted({pd.Timestamp(row['cal_date']) for row in value if row['is_open']}))
                    arguments[key] = value
                generated, receipt = old.generate(*(arguments[key] for key in contract['generator_inputs']))
            else:
                generated, receipt = old.generate(base, returns, capital=window['initial_cash'])
            outputs = {}
            for role, targets in generated.items():
                role_receipt = receipt.copy()
                metadata = (contract['aer_preparation']['receipt_columns'][role] if 'aer_preparation' in contract else
                    {'role': role, 'information_clock': 'prior/current close inputs, decision23:59 Asia/Shanghai, next-session execution',
                     'source_qualified': 1})
                for key, value in metadata.items():
                    role_receipt[key] = value
                details = {'decisions': base.index, 'receipt': role_receipt}
                if 'aer_preparation' in contract:
                    details['implementation'] = contract['aer_preparation']['implementation']
                elif role == 'information':
                    details['implementation'] = contract['accounts']['candidate']['identity']['implementation_check']['declaration']
                outputs[role] = targets.reindex(columns=contract['output_columns'], fill_value=0.).rename_axis('formation_date'), details
            extra = {'generated': generated}
    return outputs, sources, extra


def specifications(case, contract, view):
    """Only necessary recipe choices; shared validation stays in one harness."""
    shared = case in ('fsta', 'fire', 'emn')
    limits = LIMITS[case]
    bound = adapter.specification_identity(view, shared_preparation=shared)
    clock = {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1 09:30'}
    def make(mechanism, params, roles, prep, prep_params=None):
        return SignalSpec(contract['original_definition'], mechanism, params, clock=clock, roles=tuple(roles),
                          limitations=limits, **bound, preparation=prep, preparation_parameters=prep_params or {})
    if case == 'fsta':
        key = contract.get('strategy_key', 'turnover_stability')
        recipes = {'turnover_stability': (sector.turnover_stability, {'basic_fields': ('turnover',)}),
                   'close_location_demand': (sector.close_location_demand, {'price_fields': ('close', 'high', 'low')}),
                   'market_cap_resilience': (sector.market_cap_resilience, {'basic_fields': ('total_mv',)}),
                   'downside_sector_beta': (holdouts.downside_sector_beta, {}),
                   'asset_growth': (holdouts.asset_growth, {'sources': ('balance_sheet',)})}
        mechanism, params = recipes[key]
        return [('all', make(mechanism, {}, contract['original_roles'], adapter.prepare_sector_market, params))]
    if case == 'fire':
        window = contract['cohort']
        key = contract.get('strategy_key', 'incremental_gross')
        if key == 'incremental_gross':
            return [('all', make(fire.incremental_gross, {}, contract['original_roles'], adapter.prepare_fire_incremental,
                                 {'start': window['start'], 'end': window['end']}))]
        mechanism = {'earning_book': fire.earning_book, 'margin_retention': fire.margin_retention,
                     'customer_obligation': holdouts.customer_obligation, 'sales_after_capex': holdouts.sales_after_capex}[key]
        return [('all', make(mechanism, {}, contract['original_roles'], adapter.prepare_fire_financials,
                             {'start': window['start'], 'end': window['end'], 'paid': key in ('earning_book', 'margin_retention')}))]
    if case == 'emn':
        key = contract.get('strategy_key', 'working_capital_release')
        mechanism, params = ((equity.working_capital_release, {}) if key == 'working_capital_release' else
                             (holdouts.annual_productivity, {'key': key}))
        if key in ('shareholder_capture_change', 'lagged_research_payoff'):
            mechanism = holdouts.annual_shareholder_policy
        return [('all', make(mechanism, params, contract['original_roles'], adapter.prepare_stock_inputs,
                             {'mode': 'working_capital', 'decisions': contract['accounts']['candidate']['identity']['decision_dates']}))]
    if case == 'aer':
        window = contract['cohort']
        if 'generator_inputs' in contract:
            mechanisms = {('base', 'returns', 'day_returns', 'night_returns'): aer.day_night_concordance,
                          ('base', 'returns', 'observed'): aer.return_sign_continuity,
                          ('base', 'returns', 'observed', 'credit'): holdouts.loan_composition,
                          ('base', 'returns', 'observed', 'active', 'schedules', 'calendar'): holdouts.retained_announced_cash}
            return [('all', make(mechanisms[tuple(contract['generator_inputs'])], {}, contract['signal_roles'],
                                 preparation.aer_panels, contract['aer_preparation']))]
        columns = {role: {'role': role, 'information_clock':
            'prior/current close inputs, decision23:59 Asia/Shanghai, next-session execution', 'source_qualified': 1}
            for role in ('information', 'no_correlation')}
        prep = {'execution_codes': contract['execution_codes'], 'window': {'start': window['start'], 'end': window['end']},
                'output_columns': contract['output_columns'], 'receipt_columns': columns}
        return [('all', make(aer.tracking_cost, {'capital': window['initial_cash']},
                             ('information', 'no_correlation'), preparation.aer_panels, prep))]
    if case != 'trend':
        raise ValueError('unknown signal case')
    request = view.values['request']
    providers = {'candidate': request['trial']['candidate'],
                 **{'control:'+name: p for name, p in request['trial']['controls'].items()}}
    specs = []
    for role, provider in providers.items():
        cfg = provider['config']
        params = {'arm': cfg['arm'], 'policy_config_sha256': canonical_hash(cfg),
                  'source_gate_sha256': cfg['admission_ref']['sha256']}
        model = cfg.get('model')
        if model == 'session_absorption':
            mechanism = trend.session_absorption
        elif model in ('breadth_gate', 'low_correlation'):
            mechanism = holdouts.cross_asset_gate
            params['model'] = model
        elif model in ('path_efficiency', 'relief_downside', 'relief_direction'):
            mechanism = holdouts.relative_path
            params['model'] = model
        elif model == 'correlation_budget':
            mechanism = trend.allocation
            params.update(model=model, trace=False, daily_parent=cfg.get('daily_parent', False))
        elif model is None:
            mechanism = trend.absolute_momentum
        else:
            raise ValueError('unsupported frozen comparison mechanism: '+str(model))
        specs.append((role, make(mechanism, params, (cfg['arm'],), adapter.prepare_trend_session, {'symbols': cfg['symbols']})))
    return specs


def run_side(case, contract, side, *, require_full_path=False, fire_raw=None):
    """Read the frozen input and return actual output, without gold comparison.

    Call once per isolated timing process. The caller owns measurement and
    output persistence. FIRE full-path A requires its raw checkpoint contract.
    """
    if side not in ('A', 'B'):
        raise ValueError('side must be A or B')
    if case == 'fire' and side == 'A' and require_full_path and fire_raw is None:
        raise ValueError('FIRE original raw-input preparation is not yet recovered')
    if side == 'A':
        if case == 'fire':
            view = None
        elif case == 'trend':
            # The old providers load their own admitted quote/event sources.
            # Read only the request here so they do not load the full input twice.
            view = adapter.read_inputs({'request': contract['inputs']['request']},
                                       {'request': contract['formats']['request']}, LIMITS[case])
        else:
            view = adapter.read_inputs(contract['inputs'], contract['formats'], LIMITS[case])
        outputs, sources, extra = original(case, contract, view, fire_raw=fire_raw)
        return {'outputs': outputs, 'old_sources': sources, 'extra': extra}
    view = adapter.read_inputs(contract['inputs'], contract['formats'], LIMITS[case])
    specs = specifications(case, contract, view)
    bundles = adapter.build_signals([spec for _, spec in specs], view)
    if case == 'trend':
        outputs = {role: adapter.legacy_output(bundle, spec.roles[0])
                   for (role, spec), bundle in zip(specs, bundles)}
    else:
        outputs = {role: adapter.legacy_output(bundles[0], role) for role in specs[0][1].roles}
    return {'outputs': outputs, 'specs': specs, 'shared_preparation': case in ('fsta', 'fire', 'emn'),
            'explanation': bundles[0].explanation}
