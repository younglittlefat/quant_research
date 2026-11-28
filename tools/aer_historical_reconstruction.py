"""Rebuild two AER formations from admitted historical inputs without running accounts."""

import argparse
from functools import lru_cache
from pathlib import Path
from time import perf_counter, process_time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import environment_identity, require, verify_ref
from quant_research.core.nas_paths import resolved_nas_unc
from quant_research_signal_runtime.aer_provider import reference
from quant_research_signals import aer_historical as signals


_ANNUAL = 'bdc51dc6476fe1367500235f9524bb06bc27d456e676f18e6ddd828329246ac2'
_BOND_FINITE = '5bf916a92c558e93695816841cc177027af698b01e6fc22e7abf5b525e1b1fab'
_STYLE_FINITE = 'f3efc02d9d613a08a00c48822ff2c03e6366900767c99ff8f987d94a6ec1e227'
_SNAPSHOT = '6d33b2e158e621aacccd23665f2fb57344dbffdc9e8ca821dd8f9dcc597aa9e1'
_RISK_SOURCES = {
    'returns': 'd3f5d75c2eaa770290e8d6ff362045fe74015eb3bb74da347d43334ab06f648a',
    'observed': 'c66dac1fddf3b6c8802ea8b9ba0958b0ff4d9b346e14bc7832bee798a98a38b2',
}
_HISTORICAL_RISK_SOURCES = {
    'returns': 'cb019d30cf9a8582987b08d3a7ee0308627c4af072757441b9a8cd492b91bfac',
    'observed': '1ada2502dd0071ae730f3b787c806c43369646c3720de207fd7dc16e583edb9b',
}
_COHORTS = (*[f'cash_start_{year}' for year in range(2020, 2027)], 'continuous')
_RULES = {
    'AER235-02-R2': {
        'original_item': 'AER235-02', 'candidate_id': '98e5b919c797af05afbabc5d0000ea218d528cd7c83509c342d0357667c5686d',
        'finite_catalog': _BOND_FINITE, 'mechanism': signals.duration_cost_hurdle,
        'kind': 'duration_cost_hurdle',
        'participation': {
            'candidate': {signals.FIVE_YEAR: 'new_trade', signals.TEN_YEAR: 'holding'},
            'matched': {signals.FIVE_YEAR: 'new_trade', signals.TEN_YEAR: 'new_trade'},
            'fixed_five_year': {signals.FIVE_YEAR: 'holding'},
            'fixed_ten_year': {signals.TEN_YEAR: 'holding'},
        },
    },
    'AER232-04': {
        'original_item': 'AER232-04', 'candidate_id': '4b2490adc34aaa92df79ad068b2fbbd1e18a2470e334734bd0511f3e88352340',
        'finite_catalog': _STYLE_FINITE, 'mechanism': signals.style_volatility_regime,
        'kind': 'style_volatility_regime',
        'participation': {
            'candidate': {signals.GROWTH: 'new_trade', signals.DIVIDEND: 'new_trade'},
            'matched': {signals.GROWTH: 'holding', signals.DIVIDEND: 'holding'},
            'fixed_dividend': {signals.DIVIDEND: 'holding'},
        },
    },
}


def object_ref(objects, digest):
    path = objects / digest[:2] / digest[2:4] / digest
    return {'path': str(path), 'sha256': digest, 'bytes': path.stat().st_size}


@lru_cache(maxsize=96)
def _path(path, digest, bytes_expected):
    chosen = verify_ref({'path': path, 'sha256': digest}, Path.cwd())
    require(bytes_expected in (None, chosen.stat().st_size), 'historical source byte count changed', path=path)
    return chosen


def _verified(ref):
    return _path(ref['path'], ref['sha256'], ref.get('bytes'))


def _read(ref):
    return read_json(_verified(ref))


def _panel(ref, date):
    frame = pd.read_parquet(_verified(ref)).set_index(date)
    require(frame.index.is_unique and frame.index.is_monotonic_increasing and frame.columns.is_unique,
            'historical panel axes changed', date=date)
    return frame


def _write_role(destination, targets, receipt, details):
    destination.mkdir()
    targets = targets.rename_axis('formation_date').reset_index()
    paths = {key: destination / f'{key}.parquet' for key in ('targets', 'receipt')}
    for name, frame in (('targets', targets), ('receipt', receipt)):
        frame.to_parquet(paths[name], index=False)
        pd.testing.assert_frame_equal(pd.read_parquet(paths[name]), frame, check_exact=True)
    paths['details'] = destination / 'details.json'
    write_json(paths['details'], details)
    require(read_json(paths['details']) == details, 'formation decisions or implementation changed on readback')
    return {key + '_ref': reference(path) for key, path in paths.items()}


def _original_role(catalog, period, strategy, target, receipt, details, role, codes):
    provider = catalog['items'][strategy]['providers'][role]
    oracle = period['providers'][provider]
    require(oracle['status'] == 'prepared', 'historical target evidence was blocked', strategy=strategy, role=role)
    saved = _panel(oracle['target_ref'], 'formation_date')
    require(set(saved.columns) == set(target.columns), 'original target carrier universe changed')
    pd.testing.assert_frame_equal(target.loc[:, saved.columns], saved, check_exact=True)
    old_receipt = pd.read_parquet(_verified(oracle['receipt_ref']))
    pd.testing.assert_frame_equal(receipt, old_receipt, check_exact=True)
    archived = _read(oracle['details_ref'])
    require(pd.DatetimeIndex(details['decisions']).equals(pd.DatetimeIndex(archived['decisions']))
            and details['implementation'] == archived['implementation'],
            'formation dates or original participation changed', strategy=strategy, role=role)
    return {'status': 'exact', 'rows': len(saved), 'math_carriers': len(saved.columns),
            'execution_carriers': len(codes),
            'oracle_refs': {key: oracle[key] for key in ('target_ref', 'receipt_ref', 'details_ref')}}


def _load_base(catalog, full_base, full_base_receipt, period, returns):
    window = period['window']
    index = returns.loc[window['start']:window['end']].index.rename('formation_date')
    saved = _panel(catalog['base_targets_ref'], 'formation_date').loc[window['start']:window['end']]
    require(saved.index.equals(index), 'daily deployed Base differs from the original cohort calendar')
    extras = saved.columns.difference(returns.columns)
    require(saved[extras].eq(0).all().all(), 'raw deployed Base has nonzero carriers outside 44-asset math')
    base = saved.reindex(columns=returns.columns, fill_value=0.)
    pd.testing.assert_frame_equal(base, full_base.loc[index], check_exact=True)
    receipt = pd.read_parquet(_verified(catalog['base_receipt_ref']))
    receipt = receipt[receipt.formation_date.isin(index)].reset_index(drop=True)
    require(pd.DatetimeIndex(receipt.formation_date).equals(index), 'deployed Base receipt dates changed')
    comparable = full_base_receipt.loc[index, receipt.columns.drop('formation_date')].reset_index()
    pd.testing.assert_frame_equal(receipt, comparable, check_exact=True)
    return base, receipt


def compute_cell(item, cohort, objects, shared):
    """Return source-verified formation and role frames for a single independent cohort."""
    returns, observed, full_base, full_base_receipt = shared['panels']
    rule = _RULES[item]
    original = rule['original_item']
    digest = rule['finite_catalog'] if cohort in ('cash_start_2020', 'continuous') else _ANNUAL
    new_historical_cell = item == 'AER232-04' and cohort == 'cash_start_2020'
    catalog_ref = object_ref(objects, digest)
    catalog = _read(catalog_ref)
    period = catalog['cohorts'][cohort]
    require(catalog['snapshot_identity'] == _SNAPSHOT, 'freezing a different ETF market snapshot')
    if not new_historical_cell:
        require(catalog['items'][original]['candidate_id'] == rule['candidate_id'],
                'historical item name resolves to a different definition', item=item)
    base, base_receipt = _load_base(catalog, full_base, full_base_receipt, period, returns)
    codes = catalog['codes']
    require(set(base.columns) <= set(codes), 'execution universe omits an original math carrier')
    start_wall, start_cpu = perf_counter(), process_time()
    outputs, receipts = rule['mechanism'](base, returns, observed)
    formation_timing = {'wall_seconds': perf_counter() - start_wall, 'cpu_seconds': process_time() - start_cpu}
    decisions = base.index.strftime('%Y-%m-%d').tolist()
    roles, output = {}, {}
    base_receipt['source_qualified'] = 1
    output['deployed'] = base.reindex(columns=codes, fill_value=0.), base_receipt, {'decisions': decisions}
    roles['deployed'] = {'verification': {'status': 'exact_routed_base_and_shared_full_base',
                         'base_targets_ref': catalog['base_targets_ref'], 'base_receipt_ref': catalog['base_receipt_ref']}}
    candidate = receipts['information']
    ready = candidate['risk_ready']
    first_ready = candidate.loc[ready, 'formation_date'].dt.strftime('%Y-%m-%d')
    if new_historical_cell:
        require(not ready.any(), 'new 2020 cell has an unexpected source-ready decision')
    for role, participation in rule['participation'].items():
        key = 'information' if role == 'candidate' else role
        target, receipt = outputs[key], receipts[key].copy()
        receipt['role'] = key
        receipt['kind'] = rule['kind']
        receipt['information_clock'] = 'T close observed prefix; first vintage and opening depth uncertified'
        details = {'decisions': decisions, 'implementation': {
            'version': 2, 'signal_start': None if first_ready.empty else first_ready.iloc[0],
            'required_instruments': list(participation), 'participation': participation}}
        pd.testing.assert_frame_equal(target.loc[~ready.to_numpy()], base.loc[~ready.to_numpy()], check_exact=True)
        verification = {'status': 'added_static_control'}
        if role in ('candidate', 'matched'):
            verification = {'status': 'no_original_account'} if new_historical_cell else _original_role(
                catalog, period, original, target, receipt, details, role, codes)
        else:
            ignored = target.columns.difference(participation)
            require(target.loc[ready.to_numpy(), ignored].eq(0).all().all(),
                    'static control has a second carrier on a risk-ready day', role=role)
        receipt['source_qualified'] = 1
        output[role] = target.reindex(columns=codes, fill_value=0.), receipt, details
        roles[role] = {'verification': verification, 'positive_signal_target_days': {
            code: int(target.loc[ready.to_numpy(), code].gt(0).sum()) for code in participation}}
    selected = candidate.loc[ready, 'selected'] if ready.any() else pd.Series(dtype='object')
    manifest = {'schema': 'aer_historical_reconstruction_formation_v1', 'item': item,
                'original_item': original, 'candidate_id': rule['candidate_id'], 'cohort': cohort,
                'window': period['window'], 'market_catalog_ref': catalog_ref, 'snapshot_identity': _SNAPSHOT,
                'math_codes': list(base.columns), 'execution_codes': codes, 'sessions': len(decisions),
                'risk_ready_sessions': int(ready.sum()), 'base_fallback_sessions': int((~ready).sum()),
                'first_risk_ready_session': None if first_ready.empty else first_ready.iloc[0],
                'candidate_selected_sessions': selected.value_counts().to_dict(),
                'candidate_selection_changes': int(selected.ne(selected.shift()).iloc[1:].sum()),
                'timing_formation': formation_timing, 'roles': roles, 'source_evidence': shared['provenance'],
                'signal_code_ref': reference(signals.__file__),
                'historical_raw_base_recomputed': False,
                'limitations': ['retained_etf_source_vintage_not_first_publication',
                                'opening_depth_uncertified', 'exposed_historical_sample']}
    return manifest, output


def form(item, cohort, objects, output, shared):
    manifest, roles = compute_cell(item, cohort, objects, shared)
    destination = output / item / cohort
    destination.mkdir(parents=True, exist_ok=False)
    for role, data in roles.items():
        manifest['roles'][role].update(_write_role(destination / role, *data))
    write_json(destination / 'manifest.json', manifest)
    return manifest


def load_inputs(objects):
    """Load and verify the shared frozen Base and risk panels once for the run."""
    risk_refs = {name: object_ref(objects, digest) for name, digest in _RISK_SOURCES.items()}
    prior_refs = {name: object_ref(objects, digest) for name, digest in _HISTORICAL_RISK_SOURCES.items()}
    risk = {name: _panel(ref, 'trade_date') for name, ref in risk_refs.items()}
    for name, ref in prior_refs.items():
        prior = _panel(ref, 'trade_date')
        pd.testing.assert_frame_equal(prior, risk[name].loc[prior.index, prior.columns], check_exact=True)
    returns, observed = risk['returns'], risk['observed']
    require(returns.shape[1] == 44 and returns.index.equals(observed.index) and returns.columns.equals(observed.columns),
            'historical risk and observed panels have different axes')
    common = _read(object_ref(objects, _BOND_FINITE))
    base = _panel(common['base_targets_ref'], 'formation_date')
    base_receipt = _panel(common['base_receipt_ref'], 'formation_date')
    require(set(base.columns) == set(returns.columns) and base.index.equals(returns.index),
            'full daily deployed Base and risk panel have different axes')
    return {'panels': (returns, observed, base.loc[:, returns.columns], base_receipt),
            'provenance': {'risk_sources': risk_refs, 'historical_risk_sources': prior_refs,
                'historical_risk_overlap_exact': True, 'binding_code_ref': reference(__file__),
                'base_source_refs': {key: common[key] for key in ('base_targets_ref', 'base_receipt_ref', 'c889_policy_ref')}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('objects', type=Path, help='NAS archive objects/sha256 root')
    parser.add_argument('output', type=Path, help='Isolated NAS engineering directory')
    parser.add_argument('--item', action='append', choices=list(_RULES))
    parser.add_argument('--cohort', action='append', choices=_COHORTS)
    args = parser.parse_args()
    objects, output = args.objects.resolve(), args.output.resolve()
    require(resolved_nas_unc(output) is not None and 'tests' in (part.casefold() for part in output.parts),
            'historical formation evidence requires a NAS tests path')
    require(resolved_nas_unc(objects) is not None and objects.name == 'sha256', 'NAS archive root required')
    output.mkdir(parents=True, exist_ok=True)
    require(not (output / 'formation-run.json').exists(), 'historical formation output is already sealed')
    start_wall, start_cpu = perf_counter(), process_time()
    shared = load_inputs(objects)
    refs = []
    for item in args.item or _RULES:
        for cohort in args.cohort or _COHORTS:
            row = form(item, cohort, objects, output, shared)
            refs.append(reference(output / item / cohort / 'manifest.json'))
            print(item, cohort, row['risk_ready_sessions'], row['candidate_selected_sessions'], flush=True)
    write_json(output / 'formation-run.json', {'schema': 'aer_historical_reconstruction_run_v1', 'cells': refs,
        **shared['provenance'],
        'code': [reference(__file__), reference(signals.__file__)], 'environment': environment_identity(),
        'wall_seconds': perf_counter() - start_wall, 'cpu_seconds': process_time() - start_cpu})


if __name__ == '__main__':
    main()
