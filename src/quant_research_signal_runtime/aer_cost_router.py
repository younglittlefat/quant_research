"""Retained sources and completed Base-shadow inputs for the AER cost router.

The caller injects SQL reads and generates Base accounts through the existing
public account entry. This module reads completed accounts and freezes inputs.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, file_hash, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import aer_deployed, aer_provider
from quant_research_signals import aer_cost_router as signal


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _code_reference(root):
    path = root / 'preparation-source.py'
    path.write_bytes(Path(__file__).read_bytes())
    return reference(path)


def retain_sources(query, destination, *, base_source_ref, end, workspace=None):
    """Reuse native Base price bytes and retain only the missing direct inputs."""
    root = Path(destination)
    require(not root.exists(), 'cost-router source destination already exists')
    daily, _, base_manifest = aer_deployed.load_sources(base_source_ref, workspace=workspace)
    end_date = pd.Timestamp(end).strftime('%Y%m%d')
    require(pd.Timestamp(end) <= pd.Timestamp(base_manifest['source_end']),
            'cost-router cutoff exceeds the native Base source')
    root.mkdir(parents=True)
    manifest = {'schema': 'aer_cost_router_sources_v1', 'base_source_ref': base_source_ref,
                'history_start': signal.HISTORY_START, 'end': str(pd.Timestamp(end).date()),
                'limitations': ['Retained database versions, original first-publication and revision PIT unproven.',
                                'Macro observations retain the original trading-grid reindex then forward-fill rule.'],
                'tables': {}, 'preparation_code_ref': _code_reference(root)}
    prices = []
    for code in ('510300.SH', '511260.SH'):
        frame = daily[code][['trade_date', 'close_price']].copy()
        frame['ts_code'] = code
        prices.append(frame)
    definitions = {
        'additional_prices': ("SELECT trade_date,ts_code,AVG(close_price) AS close_price FROM instrument_daily WHERE data_type='etf' AND ts_code IN ('511010.SH','511880.SH') AND trade_date BETWEEN %s AND %s GROUP BY trade_date,ts_code ORDER BY trade_date,ts_code", ('20170824', end_date)),
        'shibor': ('SELECT trade_date,AVG(rate_on) AS rate_on,AVG(rate_1m) AS rate_1m,AVG(rate_3m) AS rate_3m FROM market_shibor WHERE trade_date BETWEEN %s AND %s GROUP BY trade_date ORDER BY trade_date', ('20170824', end_date)),
        'margin': ('SELECT trade_date,AVG(rzye) AS rzye,AVG(rqye) AS rqye FROM market_margin WHERE trade_date BETWEEN %s AND %s GROUP BY trade_date ORDER BY trade_date', ('20170824', end_date)),
        'hsgt': ('SELECT trade_date,AVG(north_money) AS north_money FROM market_moneyflow_hsgt WHERE trade_date BETWEEN %s AND %s GROUP BY trade_date ORDER BY trade_date', ('20170824', end_date)),
        'yields': ('SELECT trade_date,AVG(yield_rate) AS yield_1y FROM market_yield_curve_cb WHERE curve_term=1 AND trade_date BETWEEN %s AND %s GROUP BY trade_date ORDER BY trade_date', ('20170824', end_date)),
    }
    for key, (sql, parameters) in definitions.items():
        frame = query(sql, parameters)
        require(isinstance(frame, pd.DataFrame) and not frame.empty,
                'cost-router source missing', table=key)
        frame = frame.copy()
        frame['trade_date'] = pd.to_datetime(frame.trade_date.astype(str))
        for field in set(frame.columns) - {'trade_date', 'ts_code'}:
            frame[field] = pd.to_numeric(frame[field], errors='coerce')
        path = root / (key + '.parquet')
        frame.to_parquet(path, index=False)
        manifest['tables'][key] = {'ref': reference(path), 'rows': len(frame), 'sql': sql,
                                   'parameters': list(parameters),
                                   'last_observation': str(frame.trade_date.max().date())}
        write_json(root / 'manifest.partial.json', manifest)
        if key == 'additional_prices':
            prices.append(frame)
    raw = pd.concat(prices, ignore_index=True)
    raw.trade_date = pd.to_datetime(raw.trade_date)
    raw = raw.loc[raw.trade_date.between(pd.Timestamp(signal.HISTORY_START), pd.Timestamp(end))]
    require(not raw.duplicated(['trade_date', 'ts_code']).any(), 'duplicate cost-router price keys')
    close = raw.pivot(index='trade_date', columns='ts_code', values='close_price').sort_index()
    close = close.reindex(columns=signal.ROUTING_CODES).astype(float)
    require(close.notna().any().all(), 'cost-router required price carrier missing')
    path = root / 'router_close.parquet'
    close.rename_axis('trade_date').reset_index().to_parquet(path, index=False)
    manifest['tables']['router_close'] = {'ref': reference(path), 'rows': len(close),
                                          'last_observation': str(close.index.max().date())}
    write_json(root / 'manifest.json', manifest)
    return reference(root / 'manifest.json')


def freeze_shadow(account_root, account_id, *, identity, cohort, window, base_config, prepared_base,
                  destination, workspace=None):
    """Verify a completed normal true-Base account and freeze its actual returns."""
    root = Path(destination)
    require(not root.exists(), 'cost-router shadow destination already exists')
    require(identity.get('cost') == 1 and identity.get('delay') == 1
            and not identity.get('withdrawal') and identity.get('initial_cash') == 50000.
            and identity.get('engine') == 'ActualDailyETF'
            and canonical_hash(identity) == account_id,
            'cost-router shadow needs an independent normal-cost true Base account')
    require('native_base_ref' in base_config, 'cost-router shadow requires the current native Base')
    tables, manifest = RunStore(account_root).load_account(account_id, identity, required=True)
    require(manifest.get('audit', {}).get('status') == 'passed', 'cost-router shadow account audit must pass')
    require(identity.get('account_window') == window
            and getattr(prepared_base['adapter'], 'account_window', None) == window,
            'cost-router shadow account window differs')
    from quant_research.runner import account_identity, frame_identity
    expected_identity = account_identity(
        prepared_base['adapter'], prepared_base['targets'], prepared_base['details'],
        cost=1, delay=1, withdrawal=False, computation_files=identity['computation_files'])
    require(expected_identity == identity, 'cost-router shadow differs from the public Base execution identity')
    native = aer_deployed.load_base(base_config['native_base_ref'], workspace=workspace)
    binding = {**base_config, **{key: native[key] for key in ('decisions_ref', 'batch_result_ref', 'calendar_ref')}}
    targets, _ = aer_provider._native_prefixes(binding, workspace)
    targets = targets.loc[window['start']:window['end']].reindex(columns=base_config['execution_codes'], fill_value=0.)
    saved = tables['frozen_targets'].set_index('formation_date')
    pd.testing.assert_frame_equal(saved.rename_axis(None), targets.rename_axis(None), check_exact=True)
    require(identity['targets'] == frame_identity(targets.rename_axis(None)),
            'cost-router shadow target identity differs')
    daily = tables['daily_equity'].copy()
    daily.trade_date = pd.to_datetime(daily.trade_date)
    require(pd.DatetimeIndex(daily.trade_date).equals(targets.index) and daily.cost_bps.eq(5.).all()
            and np.isfinite(daily[['daily_return', 'nav_cny']]).all().all(),
            'cost-router shadow return calendar or fee differs')
    require(not daily.empty and daily.trade_date.iloc[0] >= pd.Timestamp(window['start'])
            and daily.trade_date.iloc[-1] <= pd.Timestamp(window['end']),
            'cost-router shadow must cover the independent cohort from its first session')
    account_folder = Path(account_root) / 'accounts' / account_id
    root.mkdir(parents=True)
    shadow = daily[['trade_date', 'daily_return']].copy()
    shadow['available_at'] = shadow.trade_date.dt.tz_localize('Asia/Shanghai') + pd.Timedelta(hours=15)
    path = root / 'shadow.parquet'
    shadow.to_parquet(path, index=False)
    contract = {'schema': 'aer_cost_router_shadow_v1', 'cohort': cohort, 'window': window,
                'initial_cash': 50000., 'initial_positions': {}, 'cost_bps': 5., 'execution_lag': 1,
                'account_id': account_id, 'identity': identity,
                'account_manifest_ref': reference(account_folder / 'manifest.json'),
                'daily_equity_ref': reference(account_folder / manifest['tables']['daily_equity']['file']),
                'native_base_ref': base_config['native_base_ref'], 'shadow_ref': reference(path),
                'valuation_clock': 'daily closing valuation available at signal cutoff 23:59',
                'preparation_code_ref': _code_reference(root)}
    write_json(root / 'shadow.json', contract)
    return reference(root / 'shadow.json')


def extend_price_sources(source_ref, response_refs, *, calendar_ref, destination, workspace=None):
    """Fill only absent raw closes with observed official fund_daily replies."""
    workspace, root = Path(workspace or Path.cwd()), Path(destination)
    require(not root.exists(), 'cost-router price-extension destination already exists')
    parent = json.loads(verify_ref(source_ref, workspace).read_bytes())
    require(parent.get('schema') == 'aer_cost_router_sources_v1', 'cost-router source schema differs')
    close = pd.read_parquet(verify_ref(parent['tables']['router_close']['ref'], workspace)).set_index('trade_date')
    original = close.copy()
    calendar = json.loads(verify_ref(calendar_ref, workspace).read_bytes())
    verify_ref(calendar['source_ref'], workspace)
    sessions = pd.DatetimeIndex([pd.Timestamp(row['date']) for row in calendar['rows'] if row['is_open']])
    dates = close.index[close.index >= sessions.min()]
    require(dates.equals(sessions[sessions <= close.index.max()]),
            'cost-router price history differs from the official calendar')
    comparisons = []
    for ref in response_refs:
        raw = json.loads(verify_ref(ref, workspace).read_bytes())
        require(raw.get('code') == 0 and isinstance(raw.get('data'), dict), 'official price request failed')
        data = raw['data']
        frame = pd.DataFrame(data['items'], columns=data['fields'])
        require({'ts_code', 'trade_date', 'close'} <= set(frame) and len(frame) < 2000,
                'official fund_daily reply schema or page differs')
        frame.trade_date = pd.to_datetime(frame.trade_date, format='%Y%m%d')
        require(not frame.duplicated(['ts_code', 'trade_date']).any(), 'duplicate official fund price')
        for code, part in frame.groupby('ts_code'):
            require(code in signal.ROUTING_CODES and part.trade_date.isin(close.index).all(),
                    'official price response leaves the routing scope')
            observed = part.set_index('trade_date')['close'].astype(float)
            require(np.isfinite(observed).all() and observed.gt(0.).all(), 'invalid observed official close')
            before = close.loc[observed.index, code]
            missing = before.isna()
            overlap = before.loc[~missing] - observed.loc[~missing]
            close.loc[observed.index[missing], code] = observed.loc[missing]
            comparisons.append({'code': code, 'observed_rows': len(observed), 'filled_missing_cells': int(missing.sum()),
                                'overlap_rows': len(overlap), 'exact_overlap_rows': int(overlap.eq(0.).sum()),
                                'max_overlap_difference': float(overlap.abs().max()) if len(overlap) else None,
                                'historical_nonmissing_cells_replaced': 0})
    pd.testing.assert_frame_equal(close.where(original.notna()), original, check_exact=True)
    root.mkdir(parents=True)
    path = root / 'router_close.parquet'
    close.rename_axis('trade_date').reset_index().to_parquet(path, index=False)
    manifest = {**parent, 'parent_ref': source_ref, 'official_price_refs': response_refs,
                'calendar_ref': calendar_ref, 'price_extension': comparisons,
                'preparation_code_ref': _code_reference(root), 'tables': dict(parent['tables'])}
    manifest['tables']['router_close'] = {'ref': reference(path), 'rows': len(close),
                                          'last_observation': str(close.index.max().date())}
    write_json(root / 'manifest.json', manifest)
    return reference(root / 'manifest.json')


def input_references(source_ref, shadow_ref, *, workspace=None):
    """Explicit frozen view entries for the unchanged public AER declaration API."""
    workspace = Path(workspace or Path.cwd())
    source = json.loads(verify_ref(source_ref, workspace).read_bytes())
    shadow = json.loads(verify_ref(shadow_ref, workspace).read_bytes())
    require(source.get('schema') == 'aer_cost_router_sources_v1'
            and shadow.get('schema') == 'aer_cost_router_shadow_v1', 'cost-router input schema differs')
    references = {key: source['tables'][key]['ref']
                  for key in ('router_close', 'shibor', 'margin', 'hsgt', 'yields')}
    references.update(shadow=shadow['shadow_ref'], shadow_contract=shadow_ref, router_source=source_ref)
    for ref in [source_ref, shadow_ref, *references.values(), shadow['account_manifest_ref'],
                shadow['daily_equity_ref'], source['base_source_ref'], shadow['native_base_ref']]:
        verify_ref(ref, workspace)
    for ref in [*source.get('official_price_refs', []),
                *([source['parent_ref']] if source.get('parent_ref') else []),
                *([source['calendar_ref']] if source.get('calendar_ref') else [])]:
        verify_ref(ref, workspace)
    formats = {key: {'format': 'json' if key in ('shadow_contract', 'router_source') else 'parquet'}
               for key in references}
    return {'references': references, 'formats': formats, 'limitations': source['limitations']}


def materialize_shadows(declaration_ref, request_ref, destination, *, workspace=None):
    """Prepare independent normal Base shadows using the public account engine.

    This is input preparation, not a candidate campaign. Saved accounts are
    re-audited on resume; frozen shadow contracts and source bytes are verified.
    """
    from copy import deepcopy
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.execution import prepare
    from quant_research.runner import account_identity, execute_account
    workspace, root = Path(workspace or Path.cwd()), Path(destination)
    declaration = json.loads(verify_ref(declaration_ref, workspace).read_bytes())
    template = json.loads(verify_ref(request_ref, workspace).read_bytes())
    require(template['lane'] == aer_provider.LANE and template['execution']['initial_cash'] == 50000.
            and template['execution'].get('initial_positions', {}) == {}
            and template['mandate']['purpose'] == 'engineering_fixture',
            'shadow preparation needs an explicit independent Base input scope')
    root.mkdir(parents=True, exist_ok=True)
    binding = {'declaration_ref': declaration_ref, 'request_ref': request_ref}
    if (root/'binding.json').exists():
        require(json.loads((root/'binding.json').read_bytes()) == binding, 'shadow resume inputs changed')
        frozen = json.loads((root/'providers.json').read_bytes())
    else:
        frozen = aer_provider.freeze_declaration(declaration, workspace=workspace, destination=root/'provider')
        write_json(root/'providers.json', frozen)
        write_json(root/'binding.json', binding)
    store, completed = RunStore(root/'accounts'), {}
    for name, row in declaration['cohorts'].items():
        provider = frozen['providers'][name]['base']
        packet = json.loads(verify_ref(provider['config']['packet_ref'], workspace).read_bytes())
        config = packet['cohorts'][name]['base_config']
        request = {**deepcopy(template), 'window': row['window'], 'runtime': runtime_identity(),
                   'experiment': row['specifications']['candidate']['definition']}
        prepared = prepare(provider, request, workspace, role='base')
        identity = account_identity(prepared['adapter'], prepared['targets'], prepared['details'],
                                    cost=1., delay=1, withdrawal=False)
        account_id = canonical_hash(identity)
        _, account = execute_account(prepared['adapter'], store, store, account_id, identity,
                                     prepared['targets'], prepared['details'], cost=1., delay=1, withdrawal=False)
        target = root/name
        if (target/'shadow.json').exists():
            shadow = json.loads((target/'shadow.json').read_bytes())
            require(shadow['identity'] == identity and shadow['cohort'] == name
                    and shadow['window'] == row['window'], 'saved shadow identity changed')
            for key in ('shadow_ref', 'account_manifest_ref', 'daily_equity_ref', 'native_base_ref'):
                verify_ref(shadow[key], workspace)
            shadow_ref = reference(target/'shadow.json')
        else:
            shadow_ref = freeze_shadow(store.root, account_id, identity=identity, cohort=name,
                window=row['window'], base_config=config, prepared_base=prepared,
                destination=target, workspace=workspace)
        completed[name] = {'shadow_ref': shadow_ref, 'account': account}
        write_json(root/'result.json', {'status': 'complete' if len(completed) == len(declaration['cohorts'])
                   else 'running', 'cohorts': completed, 'binding': binding, 'source_ref': reference(__file__)})
    return reference(root/'result.json')
