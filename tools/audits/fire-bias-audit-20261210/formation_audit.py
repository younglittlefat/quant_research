"""Read frozen FIRE formation and household ledgers without running funded accounts."""

import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
import importlib.util
import json
from io import BytesIO
from pathlib import Path
from types import ModuleType, SimpleNamespace

import numpy as np
import pandas as pd

from quant_research_observatory.data import ObservatoryData


DIR = Path(__file__).resolve().parent
DATA = ObservatoryData()


def verified_bytes(ref):
    path = DATA.resolve_ref(ref)
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == ref['sha256'], ref
    assert ref.get('bytes', len(raw)) == len(raw), ref
    return raw


def read(ref):
    return json.loads(verified_bytes(ref))


@lru_cache(maxsize=80)
def read_plan(digest, path):
    return read({'sha256': digest, 'path': path})


def table(ref, manifest, name):
    entry = manifest['tables'][name]
    relative = Path(ref.get('path', '__missing__/manifest.json')).parent / entry['file']
    source = {'path': str(relative), 'sha256': entry['sha256']}
    frame = pd.read_parquet(BytesIO(verified_bytes(source)))
    assert len(frame) == entry['rows'], (name, len(frame), entry)
    return frame, source['sha256']


def manifest_for(account, comparison):
    digest = account['manifest_sha256']
    ref = account.get('manifest_ref')
    if not ref:
        ref = {'path': str(Path(comparison.get('account_root') or '__missing__') / 'accounts'
                           / account['account_id'] / 'manifest.json'), 'sha256': digest}
    assert ref['sha256'] == digest
    return ref, read(ref)


def role_for(accounts, variant):
    options = ('candidate', 'candidate:normal') if variant == 'normal' else (
        'candidate_' + variant, 'candidate:' + variant)
    return next((key for key in options if key in accounts), None)


def account_binding(account):
    identity = account.get('identity', {})
    return {k: identity[k] for k in ('engine', 'sources', 'targets', 'formation_receipt',
                                      'withdrawal', 'cost', 'delay') if k in identity}


def relevant_code(files):
    return {name: digest for name, digest in files.items()
            if name in ('provider', 'study.py', 'lanes/stocks.py', 'markets/cash_account.py')
            or any(token in name for token in ('fire', 'signal', 'provider.py'))}


def comparison_binding(comparison):
    base = {k: comparison[k] for k in ('comparison_id', 'cohort', 'start', 'end', 'status', 'formula_key')}
    base['sha256'] = {label: comparison[key]['sha256'] for label, key in (
        ('result', 'result_ref'), ('plan', 'plan_ref'), ('workload', 'workload_ref'))}
    results = {}
    errors = {}
    for key in ('result_ref', 'plan_ref', 'workload_ref'):
        reference = comparison[key]
        try:
            results[key] = (read_plan(reference['sha256'], reference['path']) if key == 'plan_ref'
                            else read(reference))
        except Exception as exc:
            errors[key] = f'{type(exc).__name__}: {exc}'
    if errors:
        base['read_errors'] = errors
        return base
    result, plan, workload = (results[k] for k in ('result_ref', 'plan_ref', 'workload_ref'))
    base['result_status'] = result.get('status')
    base['service_run_id'] = result.get('service_run_id')
    experiment = next((exp for exp in plan.get('experiments', [])
                       if exp.get('item_id') == workload.get('item_id')), {})
    base['planned_formula_key'] = experiment.get('formula_key')
    accounts = result.get('accounts') or {}
    base['roles'] = {}
    native_roles = workload.get('native_accounts') or {}
    base['plan_workload_result_match'] = bool(
        workload.get('plan_id') and workload.get('plan_id') == result.get('plan_id')
        and workload.get('item_id') == result.get('item_id')
        and comparison['comparison_id'] == result.get('delivery_comparison_id'))
    base['source_identities'] = plan.get('source_identities', {})
    base['policy_refs'] = {k: v for k, v in plan.get('research_policy', {}).items()
                           if isinstance(v, dict) and len(v.get('sha256', '')) == 64}
    for variant in ('normal', 'withdrawal', 'withdrawal_cost'):
        role = role_for(accounts, variant)
        if role is None:
            continue
        issued = accounts[role]
        native = native_roles.get(role) or native_roles.get(role_for(native_roles, variant)) or {}
        binding = account_binding(issued)
        base['roles'][variant] = {'role': role, 'account_id': issued.get('account_id'),
                                  'manifest_sha256': issued.get('manifest_sha256'), **binding,
                                  'workload_role': role_for(native_roles, variant),
                                  'workload_account_id': native.get('account_id'),
                                  'workload_binding': account_binding(native)}
        if variant == 'normal':
            base['code'] = relevant_code(issued.get('identity', {}).get('computation_files', {}))
            base['workload_code'] = relevant_code(native.get('identity', {}).get('computation_files', {}))
    base['base_normal'] = next(({'role': key, 'account_id': account.get('account_id'),
                                 'manifest_sha256': account.get('manifest_sha256'), **account_binding(account)}
                                for key, account in (result.get('base_accounts') or {}).items()
                                if key in ('base:candidate', 'base:candidate:normal', 'base:normal', 'base')), None)
    approval = result.get('service_supersession') or {}
    approved = approval.get('approved_plan_ref')
    if approved:
        base['sha256']['approved_service_plan'] = approved['sha256']
        try:
            service_plan = read(approved)
            execution = service_plan.get('execution') or {}
            base['service_execution'] = {'schema': execution.get('schema'), **{
                name: ref['sha256'] for name, ref in execution.items()
                if isinstance(ref, dict) and 'sha256' in ref}}
        except Exception as exc:
            base['service_plan_read_error'] = f'{type(exc).__name__}: {exc}'
    return base


def target_evidence(comparison, result):
    role = role_for(result.get('accounts', {}), 'normal')
    if role is None:
        return {}, None, None
    ref, manifest = manifest_for(result['accounts'][role], comparison)
    frozen, frozen_sha = table(ref, manifest, 'frozen_targets')
    receipt, receipt_sha = table(ref, manifest, 'formation_receipt')
    positive = frozen.loc[frozen.target_weight.gt(1e-12)].copy()
    positive['formation_date'] = pd.to_datetime(positive.formation_date)
    first = positive.formation_date.min()
    last = positive.formation_date.max()
    known = pd.to_datetime(positive['available_at']) if 'available_at' in positive else None
    late = positive.loc[known.gt(positive.formation_date)] if known is not None else positive.iloc[:0]
    evidence = {'role': role, 'manifest_sha256': ref['sha256'], 'targets_sha256': frozen_sha,
                'formation_receipt_sha256': receipt_sha, 'positive_rows': len(positive),
                'formation_count': positive.formation_date.nunique(),
                'first': str(first.date()), 'last': str(last.date()),
                'first_weights': dict(positive.loc[positive.formation_date.eq(first),
                                                  ['ts_code', 'target_weight']].itertuples(index=False, name=None)),
                'available_at_rows': int(known.notna().sum()) if known is not None else 0,
                'available_after_formation': json.loads(late.head(10).to_json(orient='records', date_format='iso')),
                'receipt_columns': list(receipt), 'selected_universe': positive.ts_code.nunique()}
    return evidence, frozen, receipt


def cash_evidence(comparison, result, variant):
    role = role_for(result.get('accounts', {}), variant)
    if role is None:
        return {}
    account = result['accounts'][role]
    ref, manifest = manifest_for(account, comparison)
    equity, equity_sha = table(ref, manifest, 'daily_equity')
    book, book_sha = table(ref, manifest, 'accounting')
    actions, actions_sha = table(ref, manifest, 'corporate_actions')
    dates = pd.to_datetime(equity.trade_date)
    assert dates.equals(pd.to_datetime(book.trade_date)), role
    capital = float(manifest['identity']['initial_cash'])
    previous = dates.dt.to_period('M').shift()
    obligation = np.zeros(len(dates))
    if variant != 'normal':
        due_dates = dates.dt.to_period('M').ne(previous)
        active = dates[due_dates].dt
        starts = dates.iloc[0]
        years = (active.year - starts.year - active.month.lt(starts.month)).clip(lower=0)
        obligation[due_dates] = capital * .04 / 12 * 1.02 ** years
    paid = equity.withdrawal_cny.to_numpy()
    unmet = equity.unmet_withdrawal_cny.to_numpy()
    paid_actions = actions.loc[actions.phase.isin(['pay_close', 'weekend_pay_open'])].copy()
    phases = {str(k): int(v) for k, v in actions.phase.value_counts().items()}
    settle = paid_actions.groupby(pd.to_datetime(paid_actions.trade_date)).cash.sum().reindex(dates, fill_value=0)
    return {'role': role, 'manifest_sha256': ref['sha256'], 'daily_equity_sha256': equity_sha,
            'accounting_sha256': book_sha, 'corporate_actions_sha256': actions_sha,
            'first_session': str(dates.iloc[0].date()), 'last_session': str(dates.iloc[-1].date()),
            'withdrawal_schedule_discrepancy_days': int(np.count_nonzero(np.abs(obligation - paid - unmet) > .011)),
            'expected_cny': round(float(obligation.sum()), 6), 'withdrawn_cny': round(float(paid.sum()), 6),
            'unmet_cny': round(float(unmet.sum()), 6),
            'first_withdrawals': [{'date': str(dates.iloc[i].date()), 'due': round(float(obligation[i]), 6),
                                   'paid': float(paid[i]), 'unmet': float(unmet[i])}
                                  for i in np.flatnonzero(obligation)[:3]],
            'max_external_cash_error_cny': float(np.max(np.abs(book.external_cashflow + paid))),
            'max_wealth_error_cny': float(np.max(np.abs(equity.total_wealth_cny - equity.nav_cny - paid.cumsum()))),
            'cash_dividend_cny': round(float(paid_actions.cash.sum()), 6),
            'max_dividend_settlement_error_cny': float(np.max(np.abs(settle.to_numpy() - book.settlement_cashflow))),
            'first_payments': json.loads(paid_actions.head(3).to_json(orient='records', date_format='iso')),
            'corporate_action_phases': phases}


def round6_formation(scope):
    """Replay the archived ranking only, with the actual pre- and post-decision statements."""
    from quant_research.adapters.storage import Snapshot
    from quant_research.lanes.fire_complements import MODELS

    sample = [c for c in scope['comparisons'] if ':FIRE-R6-' in c['comparison_id']
              and c['cohort'] == 'custom_2022-01-04_2025-12-31' and c['status'] == 'completed']
    bindings = {c['comparison_id']: comparison_binding(c) for c in sample}
    digests = {x['workload_code']['lanes/stocks.py'] for x in bindings.values()}
    assert len(digests) == 1
    code_sha = digests.pop()
    old = ModuleType('archived_stocks')
    exec(compile(verified_bytes({'sha256': code_sha}), 'frozen:lanes/stocks.py', 'exec'), old.__dict__)
    root = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3/stocks')
    snapshot = Snapshot(root)
    assert all(b['source_identities']['stocks'] == snapshot.identity for b in bindings.values())
    manifest = json.loads((root / 'manifest.json').read_bytes())
    names = ('formation_features', 'balance_detail', 'income_detail', 'income', 'cashflow', 'indicator', 'eps_supplement')
    inputs = {name: snapshot.table(name) for name in names}
    visibility = {name: pd.concat([pd.to_datetime(inputs[name][col])
                                   for col in ('ann_date', 'f_ann_date') if col in inputs[name]],
                                  axis=1).max(axis=1) for name in names[1:]}
    calendar = pd.DatetimeIndex(sorted(pd.to_datetime(snapshot.table('quotes').trade_date).unique()))
    targets = {}
    for c in sample:
        target_sample, frozen, _ = target_evidence(c, read(c['result_ref']))
        idx = int(c['comparison_id'][-2:]) - 1
        targets[list(MODELS)[idx]] = (c, frozen, target_sample['targets_sha256'])

    class Source:
        def __init__(self, day, prefix):
            self.day, self.prefix = day, prefix

        def table(self, name):
            frame = inputs[name]
            if name == 'formation_features':
                return frame.loc[pd.to_datetime(frame.formation_date).eq(self.day)]
            if self.prefix:
                return frame.loc[visibility[name].le(self.day)]
            return frame

    def make_targets(frame, day, key, fields):
        ranked = frame[list(fields)].rank(pct=True)
        working = frame.assign(**{key: ranked.min(axis=1).where(ranked.notna().all(axis=1))})
        out, _ = old.targets(working, 'bank_fire_cashflow', key, end=str(day.date()))
        return out.set_index('ts_code').sort_index()

    evidence = defaultdict(list)
    for date in ('2022-01-04', '2023-03-31', '2024-12-24', '2025-06-26'):
        day = pd.Timestamp(date)
        gross = old.build(Source(day, False), calendar)
        prefix = old.build(Source(day, True), calendar)
        for key, (c, frozen, targets_sha) in targets.items():
            fields = MODELS[key][1]
            full = make_targets(gross, day, key, fields)
            early = make_targets(prefix, day, key, fields)
            actual = frozen.loc[pd.to_datetime(frozen.formation_date).eq(day)].set_index('ts_code').sort_index()
            changes = sorted(set(full.index) ^ set(early.index))
            available_diff = gross.set_index('ts_code').available_at.compare(prefix.set_index('ts_code').available_at)
            candidates = list(dict.fromkeys(changes + available_diff.index.astype(str).tolist()))
            revision_witnesses = []
            for code in candidates:
                if code not in available_diff.index:
                    continue
                for name in ('balance_detail', 'income_detail', 'cashflow'):
                    source = inputs[name]
                    included = source.loc[source.ts_code.eq(code)].assign(visible=visibility[name])
                    fiscal = pd.to_datetime(included.end_date)
                    included = included[fiscal.dt.month.eq(12) & fiscal.dt.day.eq(31)]
                    if 'report_type' in included:
                        included = included[included.report_type.astype(str).eq('1')]
                    for fiscal_date, group in included.groupby('end_date'):
                        earlier = group.loc[group.visible.lt(day)].sort_values('visible')
                        future = group.loc[group.visible.gt(day)].sort_values('visible')
                        if len(earlier) and len(future):
                            revision_witnesses.append({'code': code, 'source': name, 'fiscal_end': str(fiscal_date),
                                                       'known_date': str(earlier.visible.iloc[-1].date()),
                                                       'later_revision_date': str(future.visible.iloc[-1].date()),
                                                       'sha256': manifest['entries'][name]['sha256']})
                if len(revision_witnesses) >= 3:
                    break
            evidence[c['comparison_id']].append({
                'date': date, 'code_sha256': code_sha, 'snapshot_identity': snapshot.identity,
                'feature_sha256': manifest['entries']['formation_features']['sha256'],
                'result_sha256': c['result_ref']['sha256'], 'frozen_targets_sha256': targets_sha,
                'full_matches_frozen_weights': actual.target_weight.equals(full.target_weight),
                'prefix_only': sorted(set(early.index) - set(full.index)),
                'full_only': sorted(set(full.index) - set(early.index)), 'revision_witnesses': revision_witnesses[:6],
                'changed_report_availability_codes': len(available_diff), 'stock_weight': .075,
            })
    return dict(evidence)


def read_parquet(ref):
    return pd.read_parquet(BytesIO(verified_bytes(ref)))


def report_versions(difference, inputs, code_rows, visibility, references, day, selection_changes):
    evidence = []
    ordered = list(dict.fromkeys([*selection_changes, *difference.index.astype(str)]))
    for code in ordered:
        if code not in difference.index:
            continue
        for name, clock in visibility.items():
            frame = inputs[name]
            indices = code_rows[name].get(code)
            if indices is None:
                continue
            rows = frame.iloc[indices].assign(visible=clock)
            fiscal = pd.to_datetime(rows.end_date)
            rows = rows[fiscal.dt.month.eq(12) & fiscal.dt.day.eq(31)]
            if 'report_type' in rows:
                rows = rows[rows.report_type.astype(str).eq('1')]
            for fiscal_date, group in rows.groupby('end_date', sort=False):
                known = group.loc[group.visible.lt(day)].sort_values('visible')
                later = group.loc[group.visible.gt(day)].sort_values('visible')
                if known.empty or later.empty:
                    continue
                evidence.append({'code': code, 'table': name, 'sha256': references[name]['sha256'],
                                 'fiscal_end': str(fiscal_date), 'known_date': str(known.visible.iloc[-1].date()),
                                 'future_date': str(later.visible.iloc[-1].date()),
                                 'code_selection_changed': code in selection_changes})
                if len(evidence) == 3:
                    return evidence
    return evidence


def financial_period_formation(scope, by_strategy):
    """Confirm the later, coherent generation independently on its own financial snapshots."""
    from quant_research.lanes.fire_complements import MODELS

    catalog_sha = 'f8144e5b3aed3e7d12b5dcbbf91b7aff715918802afa89b97ec13c3974578648'
    catalog = read({'sha256': catalog_sha})
    calendar_sha = 'fb95a7f421d0c523d36da944c19efbec10e4e6c70fbcc3974286c5862a05ee00'
    calendar = pd.DatetimeIndex([row['date'] for row in read({'sha256': calendar_sha})['rows']
                                 if row['is_open'] and row['date'] <= '2026-09-30'])
    protocol_ids = {
        'conjunctions': '255f3a9ad638c9717ad7ce0478aacd8377cb1903d83ce3401b4391506d6a6a9b',
        'single_factors': 'f69b590e4cd8d003e94e6d3c6250e53392765e6b1c588efd4dcaefec6e6564d4',
    }
    matches = defaultdict(list)
    for kind, protocol_sha in protocol_ids.items():
        protocol = read({'sha256': protocol_sha})
        snap_ref = protocol.get('stock_snapshot_ref') or protocol['new_snapshot_ref']
        manifest = read(snap_ref)
        old = ModuleType('archived_financial_stocks')
        ref = protocol['original_stocks_ref']
        original = verified_bytes(ref).decode('utf-8-sig')
        before = "reports.sort_values('available_at')"
        after = "reports.sort_values(['available_at','ts_code','end_date'],kind='stable')"
        assert original.count(before) == 1
        exec(compile(original.replace(before, after), 'frozen:financial_asof_order', 'exec'), old.__dict__)
        fields = ('formation_features', 'balance_detail', 'income_detail', 'income', 'cashflow',
                  'indicator', 'eps_supplement')
        relative = Path(snap_ref['path']).parent
        refs = {name: {'path': str(relative / manifest['entries'][name]['file']),
                       'sha256': manifest['entries'][name]['sha256']} for name in fields}
        inputs = {name: read_parquet(refs[name]) for name in fields}
        visibility = {name: pd.concat([pd.to_datetime(inputs[name][col])
                                       for col in ('ann_date', 'f_ann_date') if col in inputs[name]],
                                      axis=1).max(axis=1) for name in fields[1:]}
        code_rows = {name: inputs[name].groupby('ts_code', sort=False).indices for name in visibility}
        selections = {}
        models = dict(MODELS)
        dated_results = defaultdict(set)
        for strategy in scope['strategies']:
            item = strategy['item_id']
            if (kind == 'conjunctions' and not item.startswith(('FIRE-R6-', 'FIRE-R8-'))) or (
                    kind == 'single_factors' and not item.startswith('F40-')):
                continue
            row = catalog['items'][item]
            data = row['directions']['1']
            if item.startswith('FIRE-R8-') and row['key'] not in models:
                plan = read(row['original_plan_ref'])
                body = ast.parse(verified_bytes(plan['research_policy']['study_ref']).decode('utf-8-sig'))
                models.update(ast.literal_eval(next(node.value for node in body.body
                    if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == 'MODELS'
                                                            for target in node.targets))))
            key = row['key']
            selections[item] = (key, read_parquet(data['targets_ref']), data['targets_ref']['sha256'])
            for c, binding in by_strategy[strategy['id']]:
                issued = binding.get('roles', {}).get('normal', {})
                source = issued.get('sources', {})
                if source.get('period_catalog') != catalog_sha or not binding.get('plan_workload_result_match'):
                    continue
                try:
                    sample, frozen, _ = target_evidence(c, read(c['result_ref']))
                except Exception as exc:
                    binding['coherent_target_read_error'] = f'{type(exc).__name__}: {exc}'
                    continue
                for date, group in frozen.groupby('formation_date'):
                    day = str(pd.Timestamp(date).date())
                    if c['start'] <= day < c['end']:
                        frozen_weights = group.set_index('ts_code').target_weight.sort_index()
                        dated_results[(item, day)].add((c['comparison_id'], sample['targets_sha256'],
                            c['result_ref']['sha256'], tuple(frozen_weights.items())))

        class Source:
            def __init__(self, day, prefix):
                self.day, self.prefix = day, prefix

            def table(self, name):
                frame = inputs[name]
                if name == 'formation_features':
                    return frame.loc[pd.to_datetime(frame.formation_date).eq(self.day)]
                return frame.loc[visibility[name].le(self.day)] if self.prefix else frame

        for day_text in protocol['expected_dates']:
            day = pd.Timestamp(day_text)
            complete = old.build(Source(day, False), calendar)
            prefix = old.build(Source(day, True), calendar)
            changed_reports = complete.set_index('ts_code').available_at.compare(prefix.set_index('ts_code').available_at)
            selector_source = original.replace("days>='2022-01-04'", f"days>='{day_text}'")
            selector = ModuleType('archived_period_selector')
            exec(compile(selector_source, 'frozen:period_decision', 'exec'), selector.__dict__)
            for item, (key, signed, signed_sha) in selections.items():
                actual = signed.loc[pd.to_datetime(signed.formation_date).eq(day)].set_index('ts_code').target_weight.sort_index()
                if actual.empty:
                    continue
                target_sets = []
                for frame in (complete, prefix):
                    if key in models:
                        ranked = frame[list(models[key][1])].rank(pct=True)
                        frame = frame.assign(**{key: ranked.min(axis=1).where(ranked.notna().all(axis=1))})
                    # The original selector's ordinal start is overridden only when probing 2020–2021.
                    try:
                        target, _ = selector.targets(frame, 'bank_fire_cashflow', key, end=day_text)
                    except old.EvidenceError:
                        break
                    target_sets.append(target.set_index('ts_code').target_weight.sort_index())
                if len(target_sets) != 2:
                    continue
                full, early = target_sets
                if not actual.equals(full) or full.equals(early):
                    continue
                full_only, prefix_only = sorted(set(full.index) - set(early.index)), sorted(set(early.index) - set(full.index))
                affected = [(cid, frozen_sha, result_sha) for cid, frozen_sha, result_sha, weights
                            in sorted(dated_results[(item, day_text)]) if tuple(full.items()) == weights]
                if not affected:
                    continue
                revisions = report_versions(changed_reports, inputs, code_rows, visibility, refs, day,
                                            [*prefix_only, *full_only])
                for cid, frozen_sha, result_sha in affected:
                    matches[cid].append({'date': day_text, 'code_sha256': ref['sha256'],
                        'protocol_sha256': protocol_sha, 'catalog_sha256': catalog_sha,
                        'calendar_sha256': calendar_sha, 'snapshot_manifest_sha256': snap_ref['sha256'],
                        'input_shas': {name: source['sha256'] for name, source in refs.items()},
                        'result_sha256': result_sha, 'frozen_targets_sha256': frozen_sha,
                        'catalog_targets_sha256': signed_sha, 'full_matches_frozen_weights': True,
                        'prefix_only': prefix_only, 'full_only': full_only,
                        'revision_witnesses': revisions,
                        'changed_report_availability_codes': len(changed_reports), 'stock_weight': .075})
        print('financial-prefix', kind, len(matches), flush=True)
    return dict(matches)


def price_and_action_probe(scope):
    """Compare real FIRE67 formation paths under bounded input perturbations."""
    comparisons = sorted((c for c in scope['comparisons'] if ':FIRE67-' in c['comparison_id']
                          and c['round_number'] == 67 and c['status'] == 'completed'),
                         key=lambda c: c['comparison_id'])
    root = DIR.parents[1]
    plan = read(comparisons[0]['plan_ref'])
    refs = plan['research_policy']
    def local_source(name):
        ref = refs[name]
        tail = str(ref['path']).replace('\\', '/').split('/tools/research/', 1)[1]
        path = root / 'tools/research' / tail
        assert path.read_bytes() == verified_bytes(ref), path
        return path

    study_path = local_source('study_ref')
    local_source('policy_ref')
    spec = importlib.util.spec_from_file_location('audit_fire67_study', study_path)
    study = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study)
    policy = study.policy
    frozen_frame = {'path': str(policy.f64.FRAME), 'sha256': policy.f64.FRAME_SHA}
    policy.f64.FRAME = DATA.resolve_ref(frozen_frame)
    adapter = study.adapter()
    assert adapter.sources == plan['source_identities']
    day = pd.Timestamp('2022-01-04')
    frame = adapter.source_frame
    asof = frame.loc[frame.formation_date.le(day)].copy()
    events = policy.actions(adapter.market)
    market = adapter.market
    cutoff = market.day_index[day] + 1
    dates = market.calendar[:cutoff]
    future_event = (events[['record_date', 'ex_date', 'pay_date', 'share_available_date']]
                    .min(axis=1).gt(day))
    event_prefix = events.loc[~future_event].copy()
    future_events = events.copy()
    future_events.loc[future_event, 'cash_per_share'] *= 50
    future_price = market.arrays['close'].copy()
    future_price[cutoff:] *= 11

    def market_view(calendar, arrays, names=None, day_delta=pd.Timedelta(0)):
        translate = names or {}
        return SimpleNamespace(calendar=calendar, arrays=arrays,
            day_index={value: index for index, value in enumerate(calendar)},
            code_index={translate.get(key, key): index for key, index in market.code_index.items()},
            suspensions={(day + day_delta, translate.get(code, code)) for day, code in market.suspensions})

    prefix_market = market_view(dates, {key: val[:cutoff] for key, val in market.arrays.items()})
    future_market = market_view(market.calendar, {**market.arrays, 'close': future_price})
    order = sorted(market.code_index)
    renamed = dict(zip(order, np.roll(order, 17)))
    reverse = {value: key for key, value in renamed.items()}
    anonymous = asof.assign(ts_code=asof.ts_code.map(lambda c: renamed.get(c, c)))
    anonymous_events = event_prefix.assign(ts_code=event_prefix.ts_code.map(lambda c: renamed.get(c, c)))
    anonymous_market = market_view(dates, prefix_market.arrays, renamed)
    shift = pd.Timedelta(days=19)
    shifted_market = market_view(dates + shift, prefix_market.arrays, day_delta=shift)
    def shifted(data):
        answer = data.copy()
        for field in answer.select_dtypes(include=['datetime']).columns:
            answer[field] += shift
        return answer

    stock_snapshot = adapter.context.snapshot('stocks')
    history = stock_snapshot.table('industry').copy()
    for column in ('in_date', 'out_date'):
        history[column] = pd.to_datetime(history[column])
    industry = history.loc[history.in_date.le(day) & (history.out_date.isna() | history.out_date.gt(day))]
    evidence = {}
    subsequent_delistings = {key: str(delisted) for key, delisted in market.delisted.items()
                             if pd.Timestamp(delisted) > day}
    for comparison, key in zip(comparisons, policy.KEYS):
        frozen_sample, frozen, _ = target_evidence(comparison, read(comparison['result_ref']))
        current = policy.pool(key, frame, day, market, events)
        selection = policy.choose(current, key, 'candidate')
        actual = frozen.loc[pd.to_datetime(frozen.formation_date).eq(day) &
                            ~frozen.ts_code.isin(policy.BONDS)]
        assert set(selection) == set(actual.ts_code), key
        if key == 'inventory_receipts':
            known = asof.copy()
            known.loc[known.ts_code.eq(selection[0]), 'p_cash_c_fr_sale_sg'] = np.nan
            known_market = prefix_market
        else:
            known = asof
            changed = prefix_market.arrays['close'].copy()
            changed[max(0, cutoff - 240):, market.code_index[selection[0]]] = np.nan
            known_market = market_view(dates, {**prefix_market.arrays, 'close': changed})
        prefix = policy.pool(key, asof, day, prefix_market, event_prefix)
        future = policy.pool(key, frame, day, future_market, future_events)
        changed_selection = policy.choose(policy.pool(key, known, day, known_market, event_prefix), key, 'candidate')
        anonymous_selection = policy.choose(policy.pool(key, anonymous, day, anonymous_market, anonymous_events),
                                           key, 'candidate')
        shifted_selection = policy.choose(policy.pool(key, shifted(asof), day + shift, shifted_market,
                                                       shifted(event_prefix)), key, 'candidate')
        dates_rows = frame.loc[frame.formation_date.eq(day)]
        covered = current[['ts_code', 'industry']].merge(industry[['ts_code', 'l1_code']], on='ts_code', how='left')
        coverage = covered.groupby('ts_code').apply(lambda g: g.industry.eq(g.l1_code).any(), include_groups=False)
        evidence[comparison['comparison_id']] = {'date': str(day.date()), 'key': key,
            'result_sha256': comparison['result_ref']['sha256'], 'target_sha256': frozen_sample['targets_sha256'],
            'policy_sha256': refs['policy_ref']['sha256'], 'feature_frame_sha256': frozen_frame['sha256'],
            'snapshot_identities': adapter.sources,
            'industry_sha256': stock_snapshot.manifest['entries']['industry']['sha256'],
            'market_arrays_and_events_prefix_same': set(policy.choose(prefix, key, 'candidate')) == set(selection),
            'future_close_and_future_events_perturbation_same': set(policy.choose(future, key, 'candidate')) == set(selection),
            'past_input_withheld_code': selection[0], 'past_input_sensitivity': sorted(set(selection) ^ set(changed_selection)),
            'renaming_same_after_inverse': {reverse[c] for c in anonymous_selection} == set(selection),
            'calendar_shift_days': int(shift.days), 'calendar_shift_same': set(shifted_selection) == set(selection),
            'pool_size': len(current), 'frozen_codes': selection, 'positive_stock_weight': .05,
            'source_feature_names': len(dates_rows), 'pool_industry_interval_matches': int(coverage.sum()),
            'contemporaneous_feature_rows_with_later_delisting': {
                code: date for code, date in subsequent_delistings.items() if code in set(dates_rows.ts_code)},
            'pool_members_with_later_delisting': {
                code: date for code, date in subsequent_delistings.items() if code in set(current.ts_code)},
            'industry_publication_vintage_available': False,
            'event_rows_after_all_observed_clocks': int(future_event.sum()),
            'universe_scope': '当期冻结截面、股性与历史行业生效区间。未证明同期退市全集或分类首发时刻。',
            'signal_scope': '真实冻结预计算财务截面下游；未来原始财报修订、分类版本和逐事件公告时点需另证。'}
    first = comparisons[0]
    result = read(first['result_ref'])
    cash_dates = {}
    events_by_id = events.set_index('event_id')
    for variant in ('normal', 'withdrawal', 'withdrawal_cost'):
        role = role_for(result['accounts'], variant)
        ref, manifest = manifest_for(result['accounts'][role], first)
        actual, actual_sha = table(ref, manifest, 'corporate_actions')
        settled = actual.loc[actual.phase.isin(['pay_close', 'weekend_pay_open'])].copy()
        merged = settled.merge(events_by_id[['record_date', 'ex_date', 'pay_date', 'cash_per_share']],
                               left_on='event_id', right_index=True, how='left', validate='many_to_one')
        require_date = merged.pay_date.map(lambda d: market.calendar[market.calendar.searchsorted(d)]
                                           if pd.notna(d) and d <= market.calendar[-1] else pd.NaT)
        cash_dates[role] = {'action_ledger_sha256': actual_sha, 'paid_records': len(merged),
                            'missing_source_event': int(merged.pay_date.isna().sum()),
                            'wrong_pay_session': int(pd.to_datetime(merged.trade_date).ne(require_date).sum()),
                            'first_source_event_rows': json.loads(merged.head(3).to_json(orient='records', date_format='iso'))}
    evidence[first['comparison_id']]['account_dividend_source_clock'] = cash_dates
    return evidence


def margin_clock(scope):
    from quant_research.adapters.storage import Snapshot

    snapshots = Snapshot(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3/stocks'))
    market_calendar = pd.DatetimeIndex(sorted(pd.to_datetime(snapshots.table('quotes').trade_date).unique()))
    balances = snapshots.table('margin').assign(trade_date=lambda frame: pd.to_datetime(frame.trade_date, format='mixed'))
    selected = ('FIRE72-03', 'FIRE73-01', 'FIRE73-05', 'FIRE74-01')
    evidence = {}
    for c in scope['comparisons']:
        if c['comparison_id'].split(':')[-1] not in selected or c['round_number'] not in (72, 73, 74):
            continue
        plan = read(c['plan_ref'])
        assert plan['source_identities']['stocks'] == snapshots.identity
        refs = plan['research_policy']
        rules = verified_bytes(refs['source_rules_ref']).decode('utf-8-sig')
        rule_tree = ast.parse(rules)
        history = [node for node in rule_tree.body if isinstance(node, ast.FunctionDef)
                   and 'a.market.day_index[day] - 1' in ast.unparse(node)]
        assert history, c['comparison_id']
        source_check = read(refs['source_check_ref'])
        key = c['formula_key'].split(':')[-2]
        probe = next((row if row.get('key') == key else {'formation': row['formation'], **row.get(key, {})}
                      for row in source_check['rows'] if row['formation'] == '2024-12-24'
                      and (key in row or row.get('key') == key)), None)
        assert probe and not probe.get('warmup'), c['comparison_id']
        day = pd.Timestamp(probe['formation'])
        previous = market_calendar[market_calendar.searchsorted(day) - 1]
        detail, frozen, _ = target_evidence(c, read(c['result_ref']))
        chosen = frozen.loc[pd.to_datetime(frozen.formation_date).eq(day), 'ts_code']
        facts = balances.loc[balances.trade_date.eq(previous) & balances.ts_code.isin(chosen),
                             ['ts_code', 'trade_date', 'rzye', 'rzmre', 'rzche']].head(3)
        evidence[c['comparison_id']] = {'result_sha256': c['result_ref']['sha256'],
            'frozen_targets_sha256': detail['targets_sha256'], 'source_rules_sha256': refs['source_rules_ref']['sha256'],
            'source_check_sha256': refs['source_check_ref']['sha256'], 'source_prior_session': str(previous.date()),
            'margin_sha256': snapshots.manifest['entries']['margin']['sha256'], 'probe': probe,
            'source_balances_cny': json.loads(facts.to_json(orient='records', date_format='iso')),
            'source_publication_timestamps_available': False}
    return evidence


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--round6-probe', action='store_true')
    parser.add_argument('--price-probe', action='store_true')
    args = parser.parse_args()
    scope_bytes = (DIR / 'scope.json').read_bytes()
    scope = json.loads(scope_bytes)
    output = DIR / 'formation.json'
    if args.round6_probe:
        print(json.dumps(round6_formation(scope), ensure_ascii=False))
        return
    if args.price_probe:
        print(json.dumps(price_and_action_probe(scope), ensure_ascii=False))
        return
    if args.verify:
        report = json.loads(output.read_bytes())
        assert report['source_revision'] == scope['source_revision']
        assert report['scope_sha256'] == sha256(scope_bytes).hexdigest()
        assert [r['strategy_id'] for r in report['rows']] == [s['id'] for s in scope['strategies']]
        assert sum(len(r['evidence']['comparisons']) for r in report['rows']) == len(scope['comparisons'])
        expected = {(c['candidate_id'], c['comparison_id']): c for c in scope['comparisons']}
        for row in report['rows']:
            evidence = row['evidence']
            for comparison in evidence['comparisons']:
                source = expected[(row['strategy_id'], comparison['comparison_id'])]
                assert comparison['sha256']['result'] == source['result_ref']['sha256']
            for affected in row['affected_comparisons']:
                hits = evidence['financial_revision_counterexamples'][affected]
                assert any(item['full_matches_frozen_weights'] and (item['full_only'] or item['prefix_only'])
                           for item in hits)
            assert (row['status'] == 'fail') == bool(row['affected_comparisons'])
        print(sha256(output.read_bytes()).hexdigest(), Counter(r['status'] for r in report['rows']))
        return
    by_strategy = defaultdict(list)
    with ThreadPoolExecutor(max_workers=4) as workers:
        for i, (comparison, binding) in enumerate(zip(scope['comparisons'],
                                                       workers.map(comparison_binding, scope['comparisons'])), 1):
            by_strategy[comparison['candidate_id']].append((comparison, binding))
            if i % 100 == 0:
                print('readback', i, flush=True)
    rows, cases = audit_rows(scope, by_strategy)
    report = {'source_revision': scope['source_revision'], 'scope_sha256': sha256(scope_bytes).hexdigest(),
              'rows': rows, 'representative_evidence': cases}
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def audit_rows(scope, by_strategy):
    def audit_strategy(strategy):
        entries = by_strategy[strategy['id']]
        eligible = [(c, b) for c, b in entries if b.get('roles', {}).get('normal')]
        eligible.sort(key=lambda pair: (pair[0]['round_number'] is None,
                                        pair[0]['cohort'] != 'continuous', pair[0]['start']))
        detail = {}
        for comparison, binding in eligible:
            try:
                result = read(comparison['result_ref'])
                detail, _, _ = target_evidence(comparison, result)
                if detail:
                    detail['comparison_id'] = comparison['comparison_id']
                    detail['result_sha256'] = comparison['result_ref']['sha256']
                    break
            except Exception as exc:
                binding['representative_read_error'] = f'{type(exc).__name__}: {exc}'
        if detail:
            head = (f'{strategy["name"]}的「{comparison["cohort"]}」普通户冻结目标'
                    f'包含{detail["formation_count"]}个形成日、{detail["selected_universe"]}个有正权重的证券。')
            late_count = len(detail['available_after_formation'])
            if late_count:
                head += f'抽查发现至少{late_count}条所载可用日迟于形成日，尚需核实该列的来源及真实决策依赖。'
            elif detail['available_at_rows']:
                head += f'{detail["available_at_rows"]}条正权重记录的所载可用日未晚于形成日。'
            else:
                head += '冻结目标未附逐条可用日。'
            head += '仍缺完整上游形成、当期全池及历史首次披露的验证。'
        elif eligible:
            head = f'{strategy["name"]}已绑定普通账户身份，原始冻结目标表未能读回，形成与选池时钟仍待证。'
        else:
            head = f'{strategy["name"]}在本范围未取得可绑定的普通账户，无法从当前结果核实形成、选池与提款。'
        return {'strategy_id': strategy['id'], 'status': 'limited', 'reason': head,
                'affected_comparisons': [], 'evidence': {'comparisons': [b for _, b in entries],
                'signal_and_universe_sample': detail}}

    rows = []
    with ThreadPoolExecutor(max_workers=4) as workers:
        for i, row in enumerate(workers.map(audit_strategy, scope['strategies']), 1):
            rows.append(row)
            if i % 50 == 0:
                print('targets', i, flush=True)
    cases = {}
    wanted = {
        ('FIRE67-01', 'custom_2022-01-04_2025-12-31'), ('FIRE70-05', 'cash_start_2025'),
        ('FIRE80-01', 'continuous'), ('FIRE-R6-04', 'cash_start_2023'),
        ('FIRE53-01', 'cash_start_2024'), ('FIRE68-04', 'cash_start_2023'),
    }
    for strategy in scope['strategies']:
        for comparison, binding in by_strategy[strategy['id']]:
            if (strategy['item_id'], comparison['cohort']) not in wanted or not binding.get('roles'):
                continue
            key = comparison['comparison_id']
            case = {'result_sha256': comparison['result_ref']['sha256'], 'cohort': comparison['cohort']}
            result = read(comparison['result_ref'])
            for variant in ('normal', 'withdrawal', 'withdrawal_cost'):
                try:
                    case[variant] = cash_evidence(comparison, result, variant)
                except Exception as exc:
                    case[variant] = {'read_error': f'{type(exc).__name__}: {exc}'}
            cases[key] = case
    hard = {}
    for probe, candidates in (('original_round6', lambda: round6_formation(scope)),
                              ('coherent_period_financials', lambda: financial_period_formation(scope, by_strategy))):
        try:
            tested = candidates()
        except Exception as exc:
            cases[probe] = {'diagnostic_error': f'{type(exc).__name__}: {exc}'}
            print(probe, cases[probe], flush=True)
            continue
        cases[probe] = {'tested_comparisons': len(tested), 'scope': '仅形成与选池，未运行资金账户'}
        hard.update({cid: [item for item in items if item['full_matches_frozen_weights']
                           and (item['full_only'] or item['prefix_only'])]
                     for cid, items in tested.items()})
    representative = {}
    for kind, run in (('fire67_formation', price_and_action_probe), ('margin_source_clock', margin_clock)):
        try:
            representative[kind] = run(scope)
        except Exception as exc:
            representative[kind] = {'diagnostic_error': f'{type(exc).__name__}: {exc}'}
            print(kind, representative[kind], flush=True)
    for row in rows:
        evidence = row['evidence']
        financial = {c['comparison_id']: hard[c['comparison_id']] for c in evidence['comparisons']
                     if hard.get(c['comparison_id'])}
        if financial:
            row['status'] = 'fail'
            row['affected_comparisons'] = list(financial)
            evidence['financial_revision_counterexamples'] = financial
            example = next(iter(financial.values()))[0]
            row['reason'] = (f'{example["date"]}所用财报形成先在全期保留最后修订，再筛可见日，'
                             f'导致当时已公布的旧稿被事后修订挤掉。全量输入重现冻结目标；'
                             f'移除尚未公告的记录后，新增{example["prefix_only"][0]}、移出'
                             f'{example["full_only"][0]}（各占{example["stock_weight"]:.1%}）。'
                             f'列明{len(financial)}个已核目标发生变化的比较。')
        for kind, proof in representative.items():
            matches = {c['comparison_id']: proof[c['comparison_id']] for c in evidence['comparisons']
                       if c['comparison_id'] in proof}
            if matches:
                evidence[kind] = matches
            if matches and kind == 'fire67_formation':
                match = next(iter(matches.values()))
                row['reason'] += (f'{match["date"]}复现{match["pool_size"]}股合格池后的冻结名单。'
                                  '已核行情与公司行动前缀、未来扰动、已知输入灵敏度、代码置换及日历平移。')
            if matches and kind == 'margin_source_clock':
                match = next(iter(matches.values()))
                row['reason'] += (f'抽查{match["probe"]["formation"]}融资窗口，冻结源码截在上一会话'
                                  f'{match["source_prior_session"]}；供应商逐条首次发布时间仍待证。')
        cash_sample = {c['comparison_id']: c['comparison_id'] for c in evidence['comparisons']
                       if c['comparison_id'] in cases}
        if cash_sample:
            evidence['cashflow_samples'] = list(cash_sample)
            case = cases[next(iter(cash_sample))]
            ordinary = case.get('normal', {})
            stress = case.get('withdrawal', {})
            if 'withdrawn_cny' in ordinary and 'expected_cny' in stress:
                row['reason'] += (f'实账抽核中普通户提款{ordinary["withdrawn_cny"]:,.2f}元，'
                                  f'压力户应提{stress["expected_cny"]:,.2f}元、实提'
                                  f'{stress["withdrawn_cny"]:,.2f}元。')
    return rows, {**cases, **representative}


if __name__ == '__main__':
    main()
