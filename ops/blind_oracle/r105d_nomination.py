"""Freeze and form the two R105-D continuous ETF comparisons."""

import argparse
from datetime import datetime, timezone
import inspect
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from ops.backtest_service.admit_research_orders import archive_order_inputs, publish_spec, reference, store_for
from ops.backtest_service.formed_research_orders import check_etf_targets
from ops.blind_oracle.aer_orders import account_market, capacity
from ops.blind_oracle.etf_orders import EngineeringInputs, MARKET
from quant_research.adapters.central import installed_publications
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.adapters.aer_etf import AERETF
from quant_research_blind_oracle.adapters.market import verified
from quant_research_blind_oracle.adapters.trend_etf import ETF
from quant_research_blind_oracle.anonymizer import blind, real_scores
from quant_research_blind_oracle.ledger import Ledger, identity
from quant_research_blind_oracle.sandbox import run_signal
from quant_research_blind_oracle.schema import ConstructionMenu, VaultSpec


CAMPAIGN = 'r105d-aer17-regime-offense'
LANE = 'adaptive_etf_rotation'
TASK = 'engineering-r105d-nomination-20261211'
START, END = '2020-01-02', '2026-12-07'
SIGNAL_START = '2018-01-02'
V1_END = '2024-12-31'
CANDIDATES = {
    'c5e6d94d94ae46239e13917a4f92dada': ('9e96ecaf08f8609de4fc0b5bf25b2b4a5e8583cd51be17ec0f879a81c8e07a91',
                                         '12dc196e7ce4ad074669d11991548a17a1ee16d883221da27200be4619147e23', .40, 'offense'),
    '62b1fc04e0684ad5ae0657a2494c4205': ('2a0894783bfbc052db4ffed7a7b2de1d53faffb9ff320d1aacefcceb6aa4b425',
                                         '59c57252c3a498afa058ea87995d93f7aadff9456bb2b422257994ba6347e70c', .35, 'off'),
}
AUDIT = Path('reports/blind-oracle-r105-20261210') / CAMPAIGN / 'audit-export.json'
VAULT = VaultSpec('V1', 'contaminated_retest')
# The frozen expressions are columnwise and do not read the anonymous time coordinate.
SEED = b'R105-D continuous account verification'


class ContinuousAER(AERETF):
    """Reuse the close-time feature and risk construction from the original V1 origin."""

    def __init__(self, end, *, perturb_after=None):
        super().__init__()
        self.end = end
        self.perturb_after = perturb_after

    def window(self, vault):
        if vault != VAULT:
            raise ValueError('R105-D uses the original V1 signal origin')
        return SIGNAL_START, self.end

    def bars(self, entities, start, end):
        bars = super().bars(entities, start, end)
        if self.perturb_after is not None:
            after = bars['price'].index > self.perturb_after
            for field in ('price', 'close', 'open', 'high', 'low', 'pre_close', 'factor', 'amount'):
                bars[field].loc[after] *= np.linspace(1.1, 1.9, len(entities))
            for field in ('tradable', 'halted', 'up', 'down'):
                bars[field].loc[after] = ~bars[field].loc[after]
        return bars


def make_panel(adapter, seed=SEED):
    codes = adapter.universe(CAMPAIGN, VAULT)
    raw = adapter.features(CAMPAIGN, VAULT, codes, seed)
    tensor, order = blind(raw, codes, seed)
    return codes, tensor, order


def targets(adapter, panel, spec, *, code=None):
    codes, tensor, order = panel
    scores = real_scores(run_signal(code or spec['signal_code'], tensor, 105), order)
    return adapter.target_weights(CAMPAIGN, VAULT, codes, scores, spec['construction'], base_policy='broad_liquid_20')


def dense(grid, days, codes):
    index = pd.DatetimeIndex(list(grid), name='formation_date')
    frame = pd.DataFrame(list(grid.values()), index=index, columns=codes).fillna(0.)
    return frame.reindex(pd.DatetimeIndex(days, name='formation_date'), method='ffill').fillna(0.)


def original_target_check(store, candidate, old_target):
    _, revision, _, _ = CANDIDATES[candidate]
    # Find the registered immutable declaration by the exact V1 plan revision.
    registry = daily_release() / 'plans'
    for path in registry.glob('*.json'):
        plan = json.loads(path.read_bytes())
        if plan['plan_revision'] == revision:
            break
    else:
        raise ValueError('Original V1 plan unavailable')
    admission = json.loads(store.resolve(plan['execution']['admission_ref']['sha256']).read_bytes())
    proof = json.loads(store.resolve(admission['formation_ref']['sha256']).read_bytes())
    evidence = {}
    for role, grid in (('candidate', old_target.grid), ('base', old_target.base), ('neighbor', old_target.neighbor)):
        member = proof['roles'][role]['frozen_targets']['ref']
        source = pd.read_parquet(store.resolve(member['sha256'])).set_index('formation_date')
        actual = dense(grid, old_target.returns.index, old_target.returns.columns)
        pd.testing.assert_frame_equal(actual, source, check_exact=True, check_dtype=False, check_index_type=False)
        evidence[role] = member
    return dict(plan=plan['trial_id'], definition=plan['definition_sha256'], targets=evidence)


def prefix(grid, end):
    return {day: weights for day, weights in grid.items() if day < end}


def audit_probes(full, old, disturbed, renamed):
    if prefix(full.grid, V1_END) != old.grid or prefix(full.base, V1_END) != old.base:
        raise ValueError('U2: extending the panel altered prior targets')
    if prefix(full.grid, V1_END) != prefix(disturbed.grid, V1_END):
        raise ValueError('U1: perturbing the future altered prior targets')
    if prefix(full.grid, '2025-06-30') == prefix(disturbed.grid, '2025-06-30'):
        raise ValueError('U1: earlier perturbation did not alter the targets')
    if full.grid != renamed.grid or not full.scores.equals(renamed.scores):
        raise ValueError('U6/U7: anonymous asset permutation or time offset changed output')
    return dict(prefix_end=V1_END, prefix_score_rows=len(old.scores),
                full_score_rows=len(full.scores), prefix_equal=True, future_perturbation_equal=True,
                earlier_perturbation_sensitive=True, anonymous_coordinates_equal=True)


def form(inputs, account, binary, grids, strategy_ref, market_ref, full, trial):
    bindings, rows, roles, members = [], [], {}, {}
    days, codes = account['sessions'], account['codes']
    for role, grid in grids.items():
        frame = dense(grid, days, codes)
        receipt = pd.DataFrame({'risk_ready': frame.index.strftime('%Y-%m-%d').isin(grid)}, index=frame.index)
        roles[role] = {}
        for label, table in (('frozen_targets', frame), ('formation_receipt', receipt)):
            name = f'{role}-{label}.parquet'
            file = inputs.root / name
            table.reset_index().to_parquet(file, index=False)
            members[name] = inputs.pin(file)
            roles[role][label] = dict(file=name, ref=members[name])
        scenarios = ('normal', 'cost', 'delay') if role in ('candidate', 'base') else ('normal',)
        for scenario in scenarios:
            formed = dict(account, item_id=role, targets=frame.to_numpy().tolist(), target_event_dates=list(grid),
                          execution_lag=2 if scenario == 'delay' else 1, cost_bps=10 if scenario == 'cost' else 5)
            if scenario == 'cost':
                formed['execution_policy'] = dict(commission_rate=.0006, min_fee=5.)
            check_etf_targets(formed, frame)
            ref = inputs.save(f'{role}-{scenario}', dict(schema='qr-etf-formed-orders-v1', account=formed))
            orders = json.loads(subprocess.check_output([binary, 'form-target-orders', inputs.resolve(ref), ref['sha256']]))
            order_ref = inputs.save(f'{role}-{scenario}-orders', orders)
            axes = dict(role=role, cohort='continuous', scenario=scenario)
            bindings.append(dict(**axes, account_rule='etf_formed_cash_v1', input_ref=ref, orders_ref=order_ref))
            rows.append(dict(**axes, input_sha256=ref['sha256'], orders_ref=order_ref))
    proof = inputs.save('formation', dict(schema='qr-order-aer-formation-v1', roles=roles, members=members,
                                          order_formation_build=reference(binary)['sha256'], source_check=full))
    admission = dict(schema='qr-research-order-admission-v2', trial_id=trial, task_id=TASK, lane=LANE,
                     principal='research', build_sha256=reference(binary)['sha256'], strategy_ref=strategy_ref,
                     market_ref=market_ref, formation_ref=proof, accounts=bindings, formation_contract='aer_reconstruction',
                     clock=dict(information_cutoff=days[-1], execution_phase='open', timezone='Asia/Shanghai'))
    return admission, rows


def prepare(output):
    release = daily_release()
    settings = json.loads((release / 'installation.json').read_bytes())
    binary = release / 'qr-backtest.exe'
    if reference(binary)['sha256'] != settings['build_sha256']:
        raise ValueError('Installed Rust build differs')
    store = store_for(settings)
    audit = Ledger(store).audit(CAMPAIGN)
    if audit != json.loads(AUDIT.read_bytes()):
        raise ValueError('Checked-in R105-D audit differs from the campaign authority')
    config = audit['campaign']['config']
    if config['adapter'] != 'aer_etf' or config['asset_split'] or config['base_policy'] != 'broad_liquid_20':
        raise ValueError('Unexpected R105-D campaign contract')
    trials = {trial['id']: trial for trial in audit['trials']}
    specs = {}
    for candidate, (definition, _, _, _) in CANDIDATES.items():
        row = trials[candidate]
        if row['vault'] != 'V1' or row['status'] != 'done' or row['definition'] != definition or identity(row['spec']) != definition:
            raise ValueError('Original candidate identity differs')
        ConstructionMenu(**config['menu']).validate(row['spec']['construction'])
        specs[candidate] = row['spec']
    output.mkdir(parents=True, exist_ok=True)
    shared = EngineeringInputs(output)
    freeze_path = output / 'freeze.json'
    if freeze_path.is_file():
        prior = json.loads(freeze_path.read_bytes())
        frozen_at, visibility = prior['frozen_at'], prior['prior_results_visible']
    else:
        frozen_at = datetime.now(timezone.utc).isoformat(timespec='microseconds')
        visibility = installed_publications(LANE, frozen_at)
    adapters = [ContinuousAER(END), ContinuousAER(V1_END), ContinuousAER(END, perturb_after=V1_END), ContinuousAER(END)]
    panels = [make_panel(adapter, SEED if i < 3 else b'Independent R105-D anonymous verification')
              for i, adapter in enumerate(adapters)]
    codes, tensor, _ = panels[0]
    if set(tensor.features) != set(config['features']):
        raise ValueError('Original feature contract differs')
    market = json.loads(verified(MARKET).read_bytes())
    if market['packet']['sha256'] != ETF:
        raise ValueError('Wrong frozen R105-D market packet')
    signal_days = adapters[0]._session.last[0].index.tolist()
    days = signal_days[signal_days.index(START):]
    market.update(sessions=days, empty_account_quote_symbol='510050.SH')
    code_paths = [Path(__file__), *(Path(inspect.getfile(item)) for item in
                                  (AERETF, AERETF.bars, AERETF.features, blind, run_signal, account_market))]
    freeze = shared.save('freeze', dict(task=TASK, frozen_at=frozen_at, prior_results_visible=visibility, candidates=specs,
        campaign_audit=reference(AUDIT), historical_c5=config['c5_baseline'] + sum(audit['campaign']['counts'].values()),
        sources=dict(market=MARKET, packet=ETF, build=settings['build_sha256']), named_universe=list(codes),
        code={path.relative_to(Path.cwd()).as_posix(): shared.pin(path) for path in map(Path.resolve, code_paths)},
        window=[START, END], signal_origin=SIGNAL_START, clock='pre_open_v2', cash_cny=50000, lot=100,
        scenarios=dict(normal=[3, 2, 5, 1], cost=[6, 4, 5, 1], delay=[3, 2, 5, 2]),
        diagnostics=dict(placebo='use unconditional original offense score',
                         jitter='one at a time breadth/volatility thresholds at 80/90/110/120 percent')))
    account = account_market(shared, market, days, list(codes))
    for candidate, spec in specs.items():
        full, old, changed, permuted = [targets(adapter, panel, spec) for adapter, panel in zip(adapters, panels)]
        probes = audit_probes(full, old, changed, permuted)
        probes['original_v1'] = original_target_check(store, candidate, old)
        definition, _, breadth, offense = CANDIDATES[candidate]
        signal_code = spec['signal_code']
        no_switch = '\n'.join(line if not line.lstrip().startswith('score = ') else f'    score = {offense}'
                              for line in signal_code.splitlines())
        placebo = targets(adapters[0], panels[0], spec, code=no_switch)
        grids = {role: {day: weights for day, weights in grid.items() if day >= START}
                 for role, grid in dict(candidate=full.grid, base=full.base, neighbor=full.neighbor,
                                        no_switch=placebo.grid).items()}
        diagnostics = dict(breadth=breadth, volatility=.65, trigger_days={
            'breadth': full.returns.index[full.features['breadth_percentile'][:, 0] < breadth].tolist(),
            'volatility': full.returns.index[full.features['volatility_percentile'][:, 0] > .65].tolist()},
            jitter_target_dates_changed={})
        for cutoff in (breadth, .65):
            for multiplier in (.8, .9, 1.1, 1.2):
                jitter = signal_code.replace(str(cutoff), repr(cutoff * multiplier))
                probe = targets(adapters[0], panels[0], spec, code=jitter)
                diagnostics['jitter_target_dates_changed'][f'{cutoff}x{multiplier}'] = sum(
                    probe.grid[day] != w for day, w in grids['candidate'].items())
        inputs = EngineeringInputs(output / candidate[:8])
        inputs.root.mkdir(exist_ok=True)
        if not (output / 'market.json').is_file():
            with store.batch_connections(), store.verified_cas_scope():
                capacity_ref = capacity(shared, store, full, days, codes)
            market_ref = shared.save('market', dict(market, execution=dict(aer_inputs_ref=capacity_ref)))
        else:
            market_ref = shared.pin(output / 'market.json')
        strategy_ref = inputs.save('strategy', dict(schema='blindbox-scored-construction', construction=full.construction,
            grids=grids, base='broad_liquid_20', candidate_id=candidate, source_definition=definition,
            specification=spec, freeze_ref=freeze, diagnostic_control=no_switch))
        trial = f'r105d-{candidate[:8]}-continuous-20261211'
        admission, rows = form(inputs, account, binary, grids, strategy_ref, market_ref, probes, trial)
        inputs.save('diagnostics', diagnostics)
        with store.batch_connections():
            archive_order_inputs(store, {path: digest for digest, path in {**shared.paths, **inputs.paths}.items()}, io_workers=4)
        print(publish_spec(release, inputs.root, admission, rows), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    prepare(parser.parse_args().output.resolve())


if __name__ == '__main__':
    main()
