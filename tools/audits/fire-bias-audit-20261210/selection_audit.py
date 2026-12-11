"""Read frozen FIRE accounts and diagnose selection on comparable account cohorts."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
from scipy import sparse
from quant_research.core.experiment import canonical_hash

HERE = Path(__file__).resolve().parent
LANE = 'bank_fire_cashflow'
AER_SCRIPT = HERE.parent / 'aer-bias-audit-20261209' / 'selection_audit.py'
SPEC = importlib.util.spec_from_file_location('aer_selection_helpers', AER_SCRIPT)
AER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AER)
digest, blob, doc = AER.digest, AER.blob, AER.doc

CONTEXT_FIELDS = ('initial_cash', 'cost', 'delay', 'engine', 'execution_units', 'withdrawal', 'slot_limit')
RECIPES = {'normal': (False, 'normal'), 'withdrawal': (True, 'withdrawal')}
N_BOOTSTRAP = 1000
SEED = 1964053


def central(scope):
    """Read the central delivery ledger and the public prospective-record search in one snapshot."""
    reader = AER.ObservatoryData()
    prefix = reader.store.prefix
    with reader.store.connection() as con, con.cursor() as cur:
        cur.execute('SET TRANSACTION READ ONLY')
        cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        cur.execute(f"""SELECT h.record_key, h.revision, JSON_EXTRACT(r.body,'$.deliveries'),
                       JSON_EXTRACT(r.body,'$.service_supersessions')
                       FROM {prefix}head h JOIN {prefix}record r USING (kind,record_key,revision)
                       WHERE h.kind='research_session' AND h.record_key LIKE %s""", (LANE+'/%',))
        heads = {}
        for key, revision, raw, pointers in cur.fetchall():
            deliveries = defaultdict(list)
            for entry in json.loads(raw or '[]'):
                deliveries[entry.get('comparison_id')].append(entry)
            heads[key] = revision, deliveries, json.loads(pointers or '{}')
        cur.execute(f"""SELECT kind,record_key,revision FROM {prefix}head WHERE
                       (record_key LIKE '%%prospect%%' OR record_key LIKE '%%precommit%%' OR
                        kind LIKE '%%prospect%%' OR kind LIKE '%%commitment%%') ORDER BY kind,record_key""")
        prospective = cur.fetchall()
        cur.execute(f"""SELECT JSON_UNQUOTE(JSON_EXTRACT(body,'$.operation')),count(*)
                       FROM {prefix}event WHERE stream_key=%s GROUP BY 1""", ('lane:'+LANE,))
        events = dict(cur.fetchall())
    active = {}
    for row in scope['comparisons']:
        cid = row['comparison_id']
        revision, deliveries, pointers = heads[row['record_key']]
        records = deliveries[cid]
        latest_ref = next((r['result_ref'] for r in reversed(records) if r.get('result_ref')), None)
        if row.get('result_ref') != latest_ref:
            raise ValueError(f'冻结范围与中央当前结果不一致 {cid}')
        pointer = pointers.get(cid)
        if pointer and any(r.get('result_ref') != latest_ref for r in records if r['status'] == 'completed'):
            raise ValueError(f'当前替换回执与中央交付不一致 {cid}')
        review_refs = [r['economic_review_ref'] for r in records
                       if r['status'] == 'completed' and r.get('economic_review_ref')]
        active[cid] = revision, pointer, review_refs
    return active, dict(central_research_tasks=len(heads), lane_event_operations=events,
                        central_commitment_or_prospective_head_matches=prospective)


def read_parquet(ref, columns=None):
    return pd.read_parquet(BytesIO(blob(AER.ObservatoryData(), ref)), columns=columns)


def table_refs(reader, account, files):
    manifest_ref = account.get('manifest_ref') or files.get('manifest.json')
    if not manifest_ref or manifest_ref['sha256'] != account['manifest_sha256']:
        raise ValueError('账户 manifest 摘要未绑定')
    if account.get('tables'):
        return manifest_ref, account['tables']  # Current signed accounts are checked by read_active_replacement.
    manifest = doc(reader, manifest_ref)
    if manifest['identity'] != account['identity'] or manifest['audit']['status'] != 'passed':
        raise ValueError('冻结账户身份或账表复核不符')
    tables = {}
    for name in ('daily_equity', 'accounting', 'frozen_targets'):
        ref = files[name+'.parquet']
        if manifest['tables'][name]['sha256'] != ref['sha256']:
            raise ValueError(f'账表 {name} 摘要与账户 manifest 不符')
        tables[name] = ref
    return manifest_ref, tables


@lru_cache(maxsize=640)
def targets(path, stamp, size):
    ref = {'path': path, 'sha256': stamp, **({'bytes': size} if size is not None else {})}
    table = read_parquet(ref, ['formation_date', 'ts_code', 'target_weight'])
    table['formation_date'] = pd.DatetimeIndex(table['formation_date']).normalize()
    if table.duplicated(['formation_date', 'ts_code']).any() or not np.isfinite(table['target_weight']).all():
        raise ValueError('冻结目标有重复标的日期或非有限权重')
    return table.sort_values(['formation_date', 'ts_code'], ignore_index=True)


def withdrawal_schedule(calendar, cash, is_withdrawal):
    due = pd.Series(0., index=calendar)
    if is_withdrawal:
        months = calendar.to_period('M')
        first_sessions = calendar[~months.duplicated()]
        years = first_sessions.year - calendar[0].year - (first_sessions.month < calendar[0].month).astype(int)
        due.loc[first_sessions] = cash * .04 * 1.02 ** years / 12
    return due


def ref_key(ref):
    return ref['path'], ref['sha256'], ref.get('bytes')


def array_sha(values):
    return AER.sha256(np.asarray(values, dtype='<f8').tobytes()).hexdigest()


def date_strings(calendar):
    return calendar.strftime('%Y-%m-%d').tolist()


@lru_cache(maxsize=512)
def nav_book(nav_key, cash_key, capital, is_withdrawal):
    def ref(key):
        path, stamp, size = key
        return {'path': path, 'sha256': stamp, **({'bytes': size} if size is not None else {})}

    nav = read_parquet(ref(nav_key), ['trade_date', 'nav_cny', 'daily_return', 'withdrawal_cny',
                                     'unmet_withdrawal_cny', 'total_wealth_cny'])
    cash = read_parquet(ref(cash_key), ['trade_date', 'reported_nav', 'external_cashflow'])
    calendar = pd.DatetimeIndex(nav.pop('trade_date')).normalize()
    if (calendar.empty or not calendar.is_unique or not calendar.is_monotonic_increasing
            or not pd.DatetimeIndex(cash.pop('trade_date')).normalize().equals(calendar)):
        raise ValueError('现金流和净值交易日历缺失、乱序或不一致')
    if not np.isfinite(nav).all().all() or not np.isfinite(cash).all().all():
        raise ValueError('账户含非有限数值')
    nav.index = calendar
    actual = nav['withdrawal_cny']
    unpaid = nav['unmet_withdrawal_cny']
    due = withdrawal_schedule(calendar, capital, is_withdrawal)
    prior = nav['nav_cny'].shift(1, fill_value=capital)
    returns = (nav['nav_cny'] + actual) / prior - 1
    if (min(prior.min(), nav['nav_cny'].min()) <= 0 or (actual < -1e-8).any() or (unpaid < -1e-8).any()
            or not np.allclose(actual + unpaid, due, rtol=0, atol=1e-6)
            or not np.allclose(actual, -cash['external_cashflow'], rtol=0, atol=1e-6)
            or not np.allclose(nav['nav_cny'], cash['reported_nav'], rtol=0, atol=1e-6)
            or not np.allclose(nav['nav_cny'] + actual.cumsum(), nav['total_wealth_cny'], rtol=0, atol=1e-6)
            or not np.allclose(returns, nav['daily_return'], rtol=0, atol=1e-11)):
        raise ValueError('实际提款、应付、现金勾稽、财富或流量调整收益与冻结账不符')
    # Keep the original recorded daily return after reconciling its exact financial meaning.
    recorded = nav['daily_return']
    wealth_path = np.r_[1., (1+recorded).cumprod().to_numpy()]
    metrics = dict(total_return=float(wealth_path[-1]-1),
                   max_drawdown=float(np.min(wealth_path/np.maximum.accumulate(wealth_path)-1)),
                   end_nav_cny=float(nav['nav_cny'].iloc[-1]), withdrawn_cny=float(actual.sum()),
                   unmet_cny=float(unpaid.sum()), contract_due_cny=float(due.sum()),
                   end_wealth_cny=float(nav['total_wealth_cny'].iloc[-1]))
    signature = (array_sha(recorded), array_sha(nav['nav_cny']), array_sha(actual), array_sha(due))
    return dict(returns=recorded, due=due, metrics=metrics, signature=signature)


def load_book(reader, account, files, expected):
    identity = account['identity']
    if account['audit']['status'] != 'passed':
        raise ValueError('当前账户复核未通过')
    context = {k: identity.get(k) for k in CONTEXT_FIELDS}
    if context['initial_cash'] != expected['initial_cash'] or context['cost'] != 1 or context['delay'] != 1:
        raise ValueError('初始资本、普通费率或普通成交延迟与合同不一致')
    manifest_ref, tables = table_refs(reader, account, files)
    nav_ref, cash_ref, target_ref = (tables[k] for k in ('daily_equity', 'accounting', 'frozen_targets'))
    data = nav_book(ref_key(nav_ref), ref_key(cash_ref), context['initial_cash'], context['withdrawal'])
    calendar = data['returns'].index
    if (calendar[0].strftime('%Y-%m-%d'), calendar[-1].strftime('%Y-%m-%d')) != (expected['start'], expected['end']):
        raise ValueError('实际账户起止与中央 cohort 窗口不同')
    target = targets(*ref_key(target_ref))
    return {**data, 'context': context, 'target': target,
            'proof': dict(account_id=account['account_id'], target_id=identity.get('targets'), nav_ref=nav_ref,
                          accounting_ref=cash_ref, target_ref=target_ref, manifest_ref=manifest_ref,
                          daily_return_sha256=data['signature'][0]), 'identity': identity}


def control_kind(role, task):
    # In the top-10 restoration, the generic control is explicitly the fixed 85/7.5/7.5 allocation.
    if 'reverse' in role.lower():
        return 'reverse'
    if 'fixed' in role.lower() or ('legacy-top10-fire' in task and role.startswith('control:control:')):
        return 'fixed'
    return 'other_control'


def matched_role(book, base):
    left, right = book['identity'], base['identity']
    source_key = 'execution_sources' if left.get('execution_sources') and right.get('execution_sources') else 'sources'
    return (book['context'] == base['context'] and bool(left.get(source_key)) and left[source_key] == right.get(source_key)
            and book['returns'].index.equals(base['returns'].index) and book['due'].equals(base['due']))


def base_signature(base, cohort):
    target = base['target'][['formation_date', 'ts_code', 'target_weight']]
    # Exclude inert zero columns. Keep the actual formation sequence, including warmup.
    nonzero = target.loc[target['target_weight'].ne(0)]
    identity = [date_strings(pd.DatetimeIndex(target['formation_date'].unique())),
                date_strings(pd.DatetimeIndex(nonzero['formation_date'])), nonzero['ts_code'].tolist(),
                array_sha(nonzero['target_weight'])]
    return digest([cohort, base['context'], date_strings(base['returns'].index), base['signature'], digest(identity)])


def load_scenario(reader, row, candidate, books, files, scenario):
    is_withdrawal, suffix = RECIPES[scenario]
    if is_withdrawal:
        candidate = candidate.removesuffix(':normal') + (':'+suffix if ':' in candidate else '_'+suffix)
    if candidate not in books:
        raise ValueError('未登记当前候选账户')
    base_role = 'base:'+candidate
    if row['base_role'] != 'deployed' or base_role not in books:
        raise ValueError('当前结果缺原合同部署 Base 角色')
    base_account = books[base_role]
    base = load_book(reader, base_account, files[base_account['account_id']], row)
    if base['context']['withdrawal'] is not is_withdrawal:
        raise ValueError('合同 Base 的提款情景与角色名不一致')
    if row.get('base_normal_id') and not is_withdrawal:
        if row['base_normal_id'] not in (base_account['account_id'], base_account.get('original_account_id')):
            raise ValueError('中央原 Base 账户 ID 与实际普通 Base 不同')
    roles, omitted = {}, {}
    for role, account in books.items():
        if (role.startswith(('base:', 'deployed')) or any(s in role.split(':')[-1] for s in ('_cost', '_delay'))
                or role.split(':')[-1] in ('cost', 'delay', 'withdrawal_cost')
                or account['identity'].get('withdrawal') is not is_withdrawal):
            continue
        try:
            book = load_book(reader, account, files[account['account_id']], row)
            if not matched_role(book, base):
                raise ValueError('交易来源、资金、费用、提款或实际日历与原 Base 不同')
            book['kind'] = 'candidate' if role == candidate else control_kind(role, row['run_id'])
            roles[role] = book
        except (ValueError, KeyError, RuntimeError, OSError) as exc:
            omitted[role] = f'{type(exc).__name__}: {exc}'
    return dict(cohort=row['cohort'], scenario=scenario, row=row, base=base, base_role=base_role,
                signature=base_signature(base, row['cohort']), candidate=candidate, roles=roles, omitted=omitted)


def load(row, active):
    cid = row['comparison_id']
    provenance = dict(comparison_id=cid, result_ref=row.get('result_ref'), plan_ref=row.get('plan_ref'),
                      economic_review_ref=row.get('economic_review_ref'), central_revision=active[0],
                      current_signed_replacement=bool(active[1]))
    if row['status'] != 'completed' or not row.get('result_ref'):
        return [], provenance, {'comparison': f"中央状态为 {row['status']}，无可用完成账户"}
    reader = AER.ObservatoryData()
    try:
        with reader.store.batch_connections():
            result = doc(reader, row['result_ref'])
            if result.get('status') == 'blocked':
                raise ValueError('中央交付指向撤销或阻塞通知，该结果没有有效普通账户')
            if result.get('delivery_comparison_id') != cid:
                raise ValueError('当前结果未绑定中央比较 ID')
            review = doc(reader, row['economic_review_ref']) if row.get('economic_review_ref') else {}
            if review and review['comparison_id'] != cid:
                raise ValueError('经济复盘未绑定中央比较 ID')
            if active[1]:
                result, current = AER.read_active_replacement(
                    active[1], result_ref=row['result_ref'], comparison_id=cid, lane=LANE, task_id=row['run_id'],
                    original_plan_ref=row['plan_ref'], original_review_ref=row.get('economic_review_ref'),
                    original_review_refs=active[2], store=reader.store)
                books = current['accounts']
                receipt = current['manifest']
                provenance.update(service_run_id=receipt['run_id'], environment=receipt['environment'],
                                  artifact_ref=receipt['artifact_ref'], build_sha256=result['build_sha256'])
            else:
                if result.get('service_supersession'):
                    raise ValueError('替换结果缺中央当前服务指针')
                books = {**result['accounts'], **result.get('base_accounts', {})}
            if row.get('plan_ref') and result.get('plan_id'):
                plan = doc(reader, row['plan_ref'])
                if canonical_hash(plan) != result['plan_id']:
                    raise ValueError('结果 plan_id 与冻结计划不同')
                delivery = plan.get('delivery_contract') or {}
                provenance.update(base_provider=(delivery.get('base_provider') or {}).get('provider_id'),
                                  historical_supplement=bool(plan.get('historical_supplement')),
                                  recorded_evidence_stage=(result.get('design') or {}).get('evidence_stage'))
            files = defaultdict(dict)
            for ref in review.get('account_refs', []):
                path = Path(ref['path'])
                files[path.parent.name][path.name] = ref
            scenarios, errors = [], {}
            for scenario in RECIPES:
                try:
                    item = load_scenario(reader, row, row['candidate_role'], books, files, scenario)
                    item['signed'] = bool(active[1])
                    scenarios.append(item)
                except (ValueError, KeyError, RuntimeError, OSError) as exc:
                    errors[scenario] = f'{type(exc).__name__}: {exc}'
            return scenarios, provenance, errors
    except Exception as exc:
        return [], provenance, {'comparison': f'{type(exc).__name__}: {exc}'}


def behavior_clusters(books, calendar):
    """U16 complete linkage on last-known target weight per account session and instrument."""
    names = sorted(books, key=lambda key: (books[key]['kind'] != 'candidate', key))
    assets = sorted({code for b in books.values() for code in b['target']['ts_code'].unique()})
    width = len(assets)
    columns = pd.Index(assets)
    vectors = []
    by_target = {}
    for name in names:
        book = books[name]
        stamp = book['proof']['target_ref']['sha256']
        if stamp not in by_target:
            target = book['target']
            dates = pd.DatetimeIndex(target['formation_date'].unique())
            # Sentinel row zero covers accounts that have no target before the first formation.
            source = sparse.csr_matrix((target['target_weight'].to_numpy(),
                                        (1+dates.get_indexer(target['formation_date']),
                                         columns.get_indexer(target['ts_code']))), shape=(len(dates)+1, width))
            source.eliminate_zeros()
            aligned = source[dates.searchsorted(calendar, side='right')].tocoo()
            vector = sparse.csr_matrix((aligned.data, (np.zeros(aligned.nnz, dtype=int),
                                        aligned.row*width+aligned.col)), shape=(1, len(calendar)*width))
            by_target[stamp] = vector
        vectors.append(by_target[stamp])
    weights = sparse.vstack(vectors, format='csr')
    dot = (weights @ weights.T).toarray()
    sums = np.asarray(weights.sum(axis=1)).ravel()
    covariance = dot - np.outer(sums, sums) / max(weights.shape[1], 1)
    variances = np.maximum(np.diag(covariance), 0)
    close = covariance > .98*np.sqrt(np.outer(variances, variances))
    hashes = [digest([v.indices.tolist(), array_sha(v.data)]) for v in vectors]
    clusters = {}
    for index, key in enumerate(names):
        peer = next((ref for ref, members in clusters.items()
                     if all(close[index, other] or hashes[index] == hashes[other] for other in members)), key)
        clusters.setdefault(peer, []).append(index)
    return {key: [names[index] for index in members] for key, members in clusters.items()}


def group_statistics(books, clustering, baseline):
    eligible = {key for key, book in books.items()
                if book['selection_eligible'] and (book['returns']-baseline).std(ddof=1) > 1e-15}
    usable_clusters = [[k for k in members if k in eligible] for members in clustering.values()]
    reps = [members[0] for members in usable_clusters if members]
    observed = len(reps)
    metrics = dict(expected_max_sharpe=None, pbo=None, spa_pvalue=None, observed_columns=observed,
                   n_is_lower_bound=True, effective_n=len(clustering), cscv_folds=0)
    sensitivity_reps = []
    if observed > 1:
        matrix = pd.DataFrame({name: books[name]['returns'] for name in reps})
        raw = AER.diag._c5_family(matrix, [reps[0]], len(clustering), baseline, None, 8, 20, N_BOOTSTRAP, SEED)
        metrics.update({k: v for k, v in raw[reps[0]].items() if k not in ('status', 'dsr', 'behavior_clusters')})
        if metrics['pbo'] is None:
            sensitivity = AER.stable_pbo_sensitivity(matrix, baseline)
            if sensitivity:
                values = matrix.subtract(baseline, axis=0).to_numpy()
                blocks = values[:len(values)//8*8].reshape(8, len(values)//8, -1)
                keep = np.ones(observed, dtype=bool)
                for indices in AER.combinations(range(8), 4):
                    keep &= blocks[list(indices)].reshape(-1, observed).std(axis=0, ddof=1) > 1e-15
                sensitivity_reps = [name for name, ok in zip(reps, keep) if ok]
                metrics['pbo_sensitivity_fold_nonconstant'] = sensitivity
    else:
        metrics['reason'] = f'仅 {observed} 个可计算非恒定逐日超额代表列，至少需要两个'
    return metrics, reps, sensitivity_reps, eligible


def diagnostics(items, group_id):
    base = items[0]['base']
    baseline = base['returns']
    books, by_comparison, failures = {}, {}, {}
    for item in items:
        cid = item['row']['comparison_id']
        by_comparison[cid] = item
        failures.update({cid+'/'+role: why for role, why in item['omitted'].items()})
        for role, book in item['roles'].items():
            full = book['metrics']['unmet_cny'] < 1e-6 and item['base']['metrics']['unmet_cny'] < 1e-6
            books[cid+'/'+role] = {**book, 'selection_eligible': bool(full), 'role': role, 'cid': cid,
                                   'strategy_id': item['row']['candidate_id'], 'signed': item['signed']}
    if not books:
        return None, {}
    clustering = behavior_clusters(books, baseline.index)
    metrics, reps, sensitive, eligible = group_statistics(books, clustering, baseline)
    representative_proofs = {key: books[key]['proof'] for key in reps}
    by_kind = defaultdict(list)
    lookup = {}
    cluster_lookup = {member: cluster for cluster, members in clustering.items() for member in members}
    for key, book in books.items():
        cid = book['cid']
        baseline_metrics = by_comparison[cid]['base']['metrics']
        excess = book['metrics']['total_return'] - baseline_metrics['total_return']
        wealth_delta = book['metrics']['end_wealth_cny'] - baseline_metrics['end_wealth_cny']
        paid_delta = book['metrics']['withdrawn_cny'] - baseline_metrics['withdrawn_cny']
        comparable = book['selection_eligible']
        outcome = ('higher' if excess > 1e-10 else 'lower' if excess < -1e-10 else 'equal') if comparable else 'spending_shortfall'
        data = dict(comparison_id=cid, role=book['role'], strategy_id=book['strategy_id'],
                    behavior_cluster=cluster_lookup[key], group_id=group_id, scenario=items[0]['scenario'],
                    signed=book['signed'], outcome=outcome, excess_total_return=excess if comparable else None,
                    terminal_wealth_difference_cny=wealth_delta, actual_withdrawal_difference_cny=paid_delta,
                    account=book['proof'], metrics=book['metrics'])
        if book['kind'] == 'candidate':
            data['dsr'] = AER.target_dsr((book['returns']-baseline).to_numpy(),
                                         metrics['expected_max_sharpe']) if key in eligible else None
            data['base'] = by_comparison[cid]['base']['proof']
            data['base_metrics'] = baseline_metrics
            lookup[cid] = data
        by_kind[book['kind']].append(data)
    counts = {kind: dict(Counter(member['outcome'] for member in rows)) for kind, rows in by_kind.items()}
    candidate_keys = {key for key, book in books.items() if book['kind'] == 'candidate'}
    candidate_clusters = sum(any(member in candidate_keys for member in members) for members in clustering.values())
    group = dict(group_id=group_id, cohort=items[0]['cohort'], scenario=items[0]['scenario'],
                 start=baseline.index[0].strftime('%Y-%m-%d'), end=baseline.index[-1].strftime('%Y-%m-%d'),
                 sessions=len(baseline), context=base['context'], base_role=items[0]['base_role'], base=base['proof'],
                 base_metrics=base['metrics'], base_series_sha256=base['signature'][0],
                 candidates=by_kind['candidate'], reverse_controls=by_kind['reverse'],
                 fixed_controls=by_kind['fixed'], other_controls=by_kind['other_control'], outcomes=counts,
                 observed_candidate_count=len(candidate_keys), observed_control_count=len(books)-len(candidate_keys),
                 observed_distinct_strategy_ids=len({books[k]['strategy_id'] for k in candidate_keys}),
                 behavior_clusters_with_candidate=candidate_clusters, behavior_clusters_observed=len(clustering),
                 actual_independent_search_count=None, behavior_clusters=clustering, c5=metrics,
                 representative_account_refs=representative_proofs, representative_order=reps,
                 pbo_sensitivity_representative_order=sensitive, failed_roles=failures,
                 signed_candidate_count=sum(books[k]['signed'] for k in candidate_keys),
                 c5_omitted=sorted(set(books)-eligible))
    return group, lookup


def historical_selection(strategy):
    item = strategy['item_id']
    if item.startswith('BFI21A2'):
        return dict(status='historically_ranked', old_window=['2018-11-22', '2026-06-05'], old_sharpe_rank=1,
                    finding='按旧库 Sharpe 排名选入重建，旧排名期与新历史账户重叠。',
                    reports=['reports/legacy-top10-review-20261115/README.md',
                             'reports/legacy-top10-migration-20261115/README.md'])
    if item.startswith(('BFI13B2', 'BFI09D1')):
        return dict(status='historical_performance_screened',
                    finding='先核旧模型结果及执行限制，再选 B2、D1 做可执行重建。',
                    reports=['reports/research-base-replacement-fire-20261117/README.md'])
    if item in ('FIRE65-01', 'FIRE66-05', 'FIRE68-04'):
        return dict(status='selected_historical_supplement',
                    finding='已见部分年度和连续结果后选入历史补格。现有记录不足以认定按收益名次遴选。',
                    reports=['reports/selected-history-backfill-20261112/README.md'])
    return None


def definition_chronology(strategy):
    if strategy['item_id'] in {f'FIRE80-0{i}' for i in range(1, 6)}:
        return dict(git_revision='2f7d1ceb803be2a764d91dfe4c8936059650388b',
                    git_at='2026-11-18T06:34:30+08:00', account_end='2026-11-17',
                    path='reports/research-fire-dividend-decomposition-20261118/requirements.md',
                    finding='可查版本的提交晚于最后账户交易日，报告另记目标和收益前的内部准备。')
    return None


def compile_rows(scope, groups, diagnostics_by_cid, errors, provenance):
    by_strategy = defaultdict(list)
    for row in scope['comparisons']:
        by_strategy[row['candidate_id']].append(row)
    group_by_id = {g['group_id']: g for g in groups}
    rows = []
    for strategy in scope['strategies']:
        sid = strategy['id']
        comparisons = by_strategy[sid]
        observations = [d for r in comparisons for d in diagnostics_by_cid[r['comparison_id']]]
        observations.sort(key=lambda d: (d['scenario'] != 'normal', group_by_id[d['group_id']]['cohort'] != 'continuous',
                                         -group_by_id[d['group_id']]['sessions'], d['comparison_id']))
        main = observations[0] if observations else None
        group = group_by_id[main['group_id']] if main else None
        documented = historical_selection(strategy)
        exposure = []
        for row in comparisons:
            timestamp = row.get('started_at')
            prior = bool(timestamp and row.get('end') and pd.Timestamp(row['end']).date() < pd.Timestamp(timestamp).date())
            exposure.append(dict(comparison_id=row['comparison_id'], cohort=row['cohort'], start=row['start'], end=row['end'],
                                 central_task_started_at=timestamp, window_ended_before_task_start=prior,
                                 definition_frozen_at=None, plan_ref=row.get('plan_ref'),
                                 recorded_evidence_stage=provenance[row['comparison_id']].get('recorded_evidence_stage')))
        normal = sum(d['scenario'] == 'normal' for d in observations)
        withdrawal = sum(d['scenario'] == 'withdrawal' for d in observations)
        blocked = sum(r['status'] != 'completed' for r in comparisons)
        if group:
            reason = f"已核对{normal}格普通账、{withdrawal}格提款账。代表组有{group['observed_candidate_count']}个候选观察。"
            if main['dsr'] is not None:
                reason += f" 代表格 DSR={main['dsr']:.4f}，相对真实 Base 的累计净收益差为{main['excess_total_return']*100:+.2f}个百分点。"
            else:
                reason += f" 代表组有{group['c5']['observed_columns']}个可计算的行为代表列，代表格 DSR 不可得。"
        else:
            reason = f'已登记{len(comparisons)}格，其中{blocked}格受阻。缺少可配对的当前候选与 Base 账户。'
        if documented:
            reason += ' '+documented['finding']
        reason += ' 在已查登记和材料中未找到独立前瞻确认。'
        evidence = dict(item_id=strategy['item_id'], main_group=group['group_id'] if group else None,
                        observed_candidate_count=group['observed_candidate_count'] if group else 0,
                        behavior_clusters_with_candidate=group['behavior_clusters_with_candidate'] if group else 0,
                        primary_diagnostic=main, diagnostics=[dict(comparison_id=d['comparison_id'], group_id=d['group_id'],
                                                                  scenario=d['scenario'], dsr=d['dsr']) for d in observations],
                        result_refs=[{k: r.get(k) for k in ('comparison_id','cohort','status','result_ref','economic_review_ref')}
                                     for r in comparisons], exposure=exposure, retrospective_selection=documented,
                        prospective='no_independent_confirmation_found_in_registered_sources',
                        unavailable=[dict(comparison_id=r['comparison_id'], reasons=errors[r['comparison_id']])
                                     for r in comparisons if r['comparison_id'] in errors])
        rows.append(dict(strategy_id=sid, status='limited', reason=reason, evidence=evidence))
    return rows


def signed_sensitivity(result):
    """Repeat C5 on each group's verified service subset without inheriting its mixed ranks."""
    file_columns = ['trade_date', 'daily_return']

    def reread(proof):
        nav = read_parquet(proof['nav_ref'], file_columns)
        result = nav.set_index(pd.DatetimeIndex(nav['trade_date']).normalize())['daily_return']
        if array_sha(result) != proof['daily_return_sha256']:
            raise ValueError('服务账表逐日收益摘要不同')
        return result

    for group in result['groups']:
        if not group['signed_candidate_count']:
            continue
        observed = {}
        original_order = group['representative_order']
        all_members = [*group['candidates'], *group['reverse_controls'], *group['fixed_controls'], *group['other_controls']]
        signed_rows = [r for r in all_members if r['signed']]
        if len(signed_rows) == len(all_members):
            group['signed_only_sensitivity'] = dict(same_as_group=True)
            continue
        signed_base = next(r['base'] for r in group['candidates'] if r['signed'])
        baseline = reread(signed_base)
        candidate_keys = {r['comparison_id']+'/'+r['role'] for r in group['candidates'] if r['signed']}
        for row in signed_rows:
            key = row['comparison_id']+'/'+row['role']
            proof = row['account']
            returns = reread(proof)
            if not returns.index.equals(baseline.index):
                raise ValueError('当前服务账户的逐日历与 Base 不一致')
            observed[key] = dict(proof=proof, target=targets(*ref_key(proof['target_ref'])), returns=returns,
                                 kind='candidate' if key in candidate_keys else 'control',
                                 selection_eligible=row['outcome'] != 'spending_shortfall')
        clusters = behavior_clusters(observed, baseline.index)
        c5, reps, stable, eligible = group_statistics(observed, clusters, baseline)
        group['signed_only_sensitivity'] = dict(c5=c5, base=signed_base, observed_candidate_count=len(candidate_keys),
            observed_control_count=len(observed)-len(candidate_keys),
            behavior_clusters_with_candidate=sum(bool(candidate_keys.intersection(m)) for m in clusters.values()),
            same_representatives_as_group=reps == original_order, representative_order=reps,
            pbo_sensitivity_representative_order=stable,
            representative_account_refs={key: observed[key]['proof'] for key in reps},
            candidate_dsr={key: AER.target_dsr((observed[key]['returns']-baseline).to_numpy(), c5['expected_max_sharpe'])
                           if key in eligible else None for key in sorted(candidate_keys)})
    return result


def add_scope_details(result, scope):
    strategies = {row['id']: row for row in scope['strategies']}
    for row in result['rows']:
        evidence = row['evidence']
        evidence['definition_public_chronology'] = definition_chronology(strategies[row['strategy_id']])
        for overlap in evidence['exposure']:
            start, timestamp = overlap['start'], overlap['central_task_started_at']
            if timestamp:
                task_date = pd.Timestamp(timestamp).tz_convert('Asia/Shanghai').date()
                overlap['window_start_precedes_task_date'] = bool(start and pd.Timestamp(start).date() < task_date)
                overlap['window_ended_before_task_start'] = bool(overlap['end'] and pd.Timestamp(overlap['end']).date() < task_date)
            else:
                overlap['window_start_precedes_task_date'] = False
    result['coverage']['verified_current_signed_replacements'] = sum(
        bool(proof.get('service_run_id')) for proof in result['comparison_provenance'].values())
    result['coverage']['windows_ending_before_task_start_date'] = sum(
        e['window_ended_before_task_start'] for r in result['rows'] for e in r['evidence']['exposure'])
    result['coverage']['windows_starting_before_task_start_date'] = sum(
        e['window_start_precedes_task_date'] for r in result['rows'] for e in r['evidence']['exposure'])
    result['coverage']['documented_retrospective_selection_strategies'] = sum(
        bool(r['evidence']['retrospective_selection']) for r in result['rows'])
    git = subprocess.run(['git', 'ls-files', '--', '*precommit*', '*prospective*'], cwd=HERE.parent.parent,
                         check=True, capture_output=True, encoding='utf-8')
    result['prospective_search']['git_tracked_path_search_matches'] = git.stdout.splitlines()
    result['methodology']['signed_sensitivity'] = '分别在当前已签候选、其实际 Base 和已签控制的同组子矩阵重算 C5。'
    return result


def run(scope):
    if scope['lane'] != LANE:
        raise ValueError('审计范围与 FIRE lane 不符')
    active, search = central(scope)
    periods = defaultdict(list)
    for row in scope['comparisons']:
        periods[row['cohort'], row['start'], row['end']].append(row)
    groups, provenance, errors = [], {}, {}
    diagnostics_by_cid = defaultdict(list)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for period, comparisons in sorted(periods.items(), key=lambda item: -len(item[1])):
            def load_row(row):
                return load(row, active[row['comparison_id']])

            families = defaultdict(list)
            for items, proof, omitted in pool.map(load_row, comparisons):
                cid = proof['comparison_id']
                provenance[cid] = proof
                if omitted:
                    errors[cid] = omitted
                for item in items:
                    if item['candidate'] not in item['roles']:
                        errors.setdefault(cid, {})[item['scenario']] = item['omitted'].get(item['candidate'], '当前候选角色不可用')
                    families[item['signature']].append(item)
            for sig, items in sorted(families.items()):
                group, details = diagnostics(items, sig)
                if group:
                    groups.append(group)
                for cid, detail in details.items():
                    diagnostics_by_cid[cid].append(detail)
            print(period, len(comparisons), len(families), sum(c['comparison_id'] in errors for c in comparisons), flush=True)
            targets.cache_clear()
            nav_book.cache_clear()
    rows = compile_rows(scope, groups, diagnostics_by_cid, errors, provenance)
    return dict(schema='fire-selection-audit-v1', lane=LANE, source_revision=scope['source_revision'], rows=rows,
                groups=groups, comparison_provenance=provenance, coverage=dict(
                    strategies=len(rows), comparisons=len(scope['comparisons']),
                    assessed_comparisons=sum(map(len, periods.values())),
                    current_signed_replacements=sum(p.get('current_signed_replacement', False) for p in provenance.values()),
                    normal_candidate_comparisons=sum(any(d['scenario'] == 'normal' for d in v) for v in diagnostics_by_cid.values()),
                    withdrawal_candidate_comparisons=sum(any(d['scenario'] == 'withdrawal' for d in v) for v in diagnostics_by_cid.values()),
                    strategies_with_dsr=sum(any(d['dsr'] is not None for d in r['evidence']['diagnostics']) for r in rows),
                    unavailable_comparisons=len(errors)),
                prospective_search={**search, 'tracked_commitment_registry': None,
                                    'accepted_independent_outcomes': 0,
                                    'requirement': '同冻结定义的 Git 和 MySQL 预先登记，发生日起独立候选和 Base 实账，以及全部预承诺计数。'},
                methodology=dict(
                    grouping='同 cohort、起止、交易日历、资本、普通费率与延迟、引擎与执行单位、提款标记、Base 冻结形成权重和每日实际 NAV、收益、已付及应付轨迹。角色与该格 Base 核实同执行来源。不同来源版本只有 Base 内容和执行口径完全相同才合组。',
                    withdrawal='月首交易日按初始本金年率 4% 除以 12 支取，起账月每周年名义金额增 2%。核账面实付及欠付之和等于应付并核现金流水；以 (期末净值+当日实付)/期初净值−1 核原逐日收益。提款本金单列，欠付账户留金额对比并排除在收益择优矩阵之外。',
                    clustering='每个交易日以最近已冻结形成日目标权重作行为向量，起首目标前为零；统一日期×标的，经 Pearson 严格 >0.98 或向量完全相同做 complete-link，候选优先作代表。含候选的簇另列。不同形成时钟的交易效果仍以各自实账验证。',
                    c5='同日账户减 Base 算逐日超额 Sharpe。逐策略 DSR 使用自身超额及本组候选与控制行为簇的门槛，使用组 DSR 门槛的 N 仅是观察口径；PBO 为 8 个连续等长块的 CSCV，SPA 为仓库 20 日同步居中区块 bootstrap（1000 次，种子 1964053）。',
                    limits='以混合来源组统计描述可回看的历史，在有签比较组另用当前签发账户作敏感性诊断。行为簇是有据可读行为的描述性下界，无法推定已实际试过的独立策略次数。场外预筛、来源未登记试验与未披露对照晋升仍不可穷尽。独立年度不拼接。',
                    exposure='任务启动晚于窗口末日可核该比较是追溯；任务启动不充当定义冻结或首次接触结果时间。事后选择需另有原报告记载。无独立确认的历史统计统一判受限。'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--signed-sensitivity-only', action='store_true', help='从同一范围已核对 JSON 复算签发组')
    args = parser.parse_args()
    scope = json.loads((HERE/'scope.json').read_bytes())
    path = HERE/'selection.json'
    if args.signed_sensitivity_only:
        result = json.loads(path.read_bytes())
        if result['source_revision'] != scope['source_revision']:
            raise ValueError('签发组读回与冻结范围版本不同')
        central(scope)
    else:
        result = run(scope)
    result = add_scope_details(signed_sensitivity(result), scope)
    path.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
