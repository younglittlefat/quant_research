"""Diagnose selection on existing EMN and FSTA ordinary accounts."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import subprocess
import threading

import numpy as np
import pandas as pd
from quant_research.core.experiment import canonical_hash


HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
LANES = ('equity_market_neutral', 'financial_sector_tactical_allocation')
SPEC = importlib.util.spec_from_file_location(
    'fire_selection_helpers', HERE.parent / 'fire-bias-audit-20261210' / 'selection_audit.py')
FIRE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FIRE)
AER = FIRE.AER
THREAD = threading.local()
CONTEXT_FIELDS = ('initial_cash', 'cost', 'delay', 'engine', 'execution_units', 'slot_limit', 'fire', 'withdrawal')
FSTA_CONTROL_ITEMS = {f'FSTA-LEGACY-{i:02d}' for i in (4, 8, 12, *range(13, 21))}
EMN_CONTROL_ITEMS = {'EMN35-B4', 'EMN43-E2', 'EMN48-E3'}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def reader():
    if not hasattr(THREAD, 'reader'):
        THREAD.reader = AER.ObservatoryData()
    return THREAD.reader


@lru_cache(maxsize=512)
def cached_document(path, stamp, size):
    return AER.doc(reader(), dict(path=path, sha256=stamp, **({'bytes': size} if size is not None else {})))


def document(ref):
    return cached_document(*FIRE.ref_key(ref))


def central(scope):
    lane, store = scope['lane'], reader().store
    prefix = store.prefix
    with store.connection() as con, con.cursor() as cur:
        cur.execute('SET TRANSACTION READ ONLY')
        cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        cur.execute(f"""SELECT h.record_key,h.revision,JSON_EXTRACT(r.body,'$.deliveries'),
                       JSON_EXTRACT(r.body,'$.service_supersessions'), JSON_EXTRACT(r.body,'$.started_at')
                       FROM {prefix}head h JOIN {prefix}record r USING(kind,record_key,revision)
                       WHERE h.kind='research_session' AND h.record_key LIKE %s""", (lane+'/%',))
        heads = {}
        for key, revision, raw, pointers, started in cur.fetchall():
            by_comparison = defaultdict(list)
            for delivery in json.loads(raw or '[]'):
                by_comparison[delivery.get('comparison_id') or delivery.get('trial_id')].append(delivery)
            heads[key] = revision, by_comparison, json.loads(pointers or '{}'), json.loads(started or 'null')
        cur.execute(f"""SELECT kind,record_key,revision FROM {prefix}head
                       WHERE kind REGEXP 'prospect|precommit|commitment'
                       OR record_key REGEXP 'prospect|precommit|commitment'
                       ORDER BY kind,record_key""")
        commitments = cur.fetchall()
        cur.execute(f"""SELECT seq,sha256,body FROM {prefix}event WHERE stream_key=%s
                       AND JSON_UNQUOTE(JSON_EXTRACT(body,'$.operation')) REGEXP 'plan|prospect|commitment|precommit'
                       ORDER BY seq""", ('lane:'+lane,))
        plans, event_commitments = {}, []
        for seq, stamp, raw in cur.fetchall():
            event = json.loads(raw)
            payload = event.get('payload') or {}
            proof = dict(seq=seq, sha256=stamp, at=event.get('at'), operation=event['operation'])
            if event['operation'] == 'plan' and payload.get('trial_id'):
                plans.setdefault(payload['trial_id'], proof)
            elif any(term in event['operation'] for term in ('prospect', 'commitment', 'precommit')):
                event_commitments.append(proof)
    active = {}
    for row in scope['comparisons']:
        cid = row['comparison_id']
        revision, deliveries, pointers, started = heads[row['record_key']]
        history = deliveries[cid]
        latest_ref = next((d['result_ref'] for d in reversed(history) if d.get('result_ref')), None)
        latest_review = next((d['economic_review_ref'] for d in reversed(history) if d.get('economic_review_ref')), None)
        pointer = pointers.get(cid)
        reviews = [d['economic_review_ref'] for d in history if d['status'] == 'completed' and d.get('economic_review_ref')]
        check((revision, latest_ref, latest_review, started) ==
              (row['revision'], row.get('result_ref'), row.get('economic_review_ref'), row.get('started_at')),
              f'范围与当前中央比较状态不一致 {cid}')
        if pointer:
            check(pointer['result_ref'] == latest_ref and all(d.get('result_ref') in (None, latest_ref)
                  for d in history if d['status'] == 'completed'), f'服务替换指针不一致 {cid}')
        active[row['record_key'], cid] = (pointer, reviews, plans.get(row.get('trial_id')))
    return active, dict(central_research_task_heads=len(heads), central_trial_plan_events=len(plans),
                        commitment_head_matches=commitments, lane_commitment_event_matches=event_commitments)


def parquet(ref):
    return pd.read_parquet(BytesIO(AER.blob(reader(), ref)))


@lru_cache(maxsize=768)
def nav_book(nav_key, capital):
    path, stamp, size = nav_key
    nav = parquet(dict(path=path, sha256=stamp, **({'bytes': size} if size is not None else {})))
    calendar = pd.DatetimeIndex(nav['trade_date']).normalize()
    check(len(calendar) > 1 and calendar.is_unique and calendar.is_monotonic_increasing, '普通账户会话缺失、重复或乱序')
    if 'nav_cny' in nav:
        value = nav['nav_cny'].to_numpy(dtype=float)
        exposure = nav['exposure']
    else:
        # FSTA's native weight engine stores NAV divided by declared AUM.
        value = nav['nav'].to_numpy(dtype=float) * capital
        exposure = 1 - nav['cash_weight'] - nav.get('segregated_claim_cny', 0)/value
    rates = nav['daily_return'].to_numpy(dtype=float)
    expected = value / np.r_[capital, value[:-1]] - 1
    check(np.isfinite(value).all() and (value > 0).all() and np.isfinite(rates).all()
          and np.allclose(rates, expected, rtol=0, atol=1e-10), '普通净值、初始本金与记录收益无法勾稽')
    if 'withdrawal_cny' in nav:
        check(not nav[['withdrawal_cny', 'unmet_withdrawal_cny']].ne(0).any().any(), '普通账户含提款')
    check(np.isfinite(exposure).all(), '账面敞口存在非有限值')
    risk_path = np.r_[capital, value]
    return dict(returns=pd.Series(rates, index=calendar),
                nav_sha256=FIRE.array_sha(value), returns_sha256=FIRE.array_sha(rates),
                metrics=dict(total_return=float(value[-1]/capital-1), end_nav=float(value[-1]),
                             max_drawdown=float(np.min(risk_path/np.maximum.accumulate(risk_path)-1)),
                             average_exposure=float(exposure.mean()), max_exposure=float(exposure.max())))


def role_book(account, files, capital, signed):
    check(account['audit']['status'] == 'passed', '普通角色账户审计未通过')
    manifest_ref = account.get('manifest_ref') or files['manifest.json']
    check(manifest_ref['sha256'] == account['manifest_sha256'], '账户 manifest 摘要未绑定')
    if signed:
        table_refs = account['tables']
    else:
        manifest = document(manifest_ref)
        check(manifest['identity'] == account['identity'] and manifest['audit']['status'] == 'passed',
              '冻结 manifest 的账户身份或审计不符')
        table_refs = {name: files[name+'.parquet'] for name in ('daily_equity', 'frozen_targets')}
        for name, ref in table_refs.items():
            check(manifest['tables'][name]['sha256'] == ref['sha256'], f'冻结 {name} 未绑定到实际账户')
    nav_ref, target_ref = (table_refs[name] for name in ('daily_equity', 'frozen_targets'))
    nav = nav_book(FIRE.ref_key(nav_ref), capital)
    target = FIRE.targets(*FIRE.ref_key(target_ref))
    gross = target.groupby('formation_date', sort=False)['target_weight'].sum()
    check(not (target['target_weight'] < -1e-10).any() and not (gross > 1+1e-8).any(),
          '冻结目标超出多头总仓位约束')
    return dict(**nav, kind='candidate', target=target, selection_eligible=True,
                proof=dict(account_id=account['account_id'], manifest_ref=manifest_ref, nav_ref=nav_ref,
                           target_ref=target_ref, return_sha256=nav['returns_sha256'],
                           max_target_gross=float(gross.max()) if len(gross) else 0.0))


def account_context(identity):
    return {field: identity.get(field) for field in CONTEXT_FIELDS}


def contract_proof(row, plan, candidate, base, candidate_name, base_name, signed):
    left, right = candidate['identity'], base['identity']
    context = account_context(left)
    check(context == account_context(right) and context['initial_cash'] == row['initial_cash']
          and context['cost'] == 1 and context['delay'] == 1 and context['withdrawal'] is False,
          '候选与真实 Base 的本金、引擎、普通费率、延迟或提款约束不符')
    source_key = 'execution_sources' if left.get('execution_sources') and right.get('execution_sources') else 'sources'
    check(left.get(source_key) and left[source_key] == right.get(source_key), '候选与 Base 未证明使用相同交易来源')
    contract = plan['delivery_contract']
    check(row['base_role'] == contract['base_role'] == 'research_base', '真实 Base 角色与冻结计划不符')
    check(row['initial_cash'] == plan['initial_cash'] and
          any(job[0] == candidate_name and job[2:] == [1, 1, False] for job in plan['account_jobs']),
          '冻结计划未登记候选普通情景或初始本金不同')
    common_code = left.get('computation_files') or {}
    base_code = right.get('computation_files') or {}
    account_code = {k: v for k, v in common_code.items()
                    if k.startswith('markets/') or k in ('account_adapter', 'lanes/fsta.py', 'lanes/adapters.py')}
    check(account_code and all(v == base_code.get(k) for k, v in account_code.items()),
          '候选与真实 Base 的冻结账务或费率实现不同')
    window = {'start': row['start'], 'end': row['end']}
    check(all(identity.get('account_window', window) == window for identity in (left, right)),
          '冻结账户身份与窗口不符')
    # The mandate binds the exposure/size/capacity policy. Threshold changes in recorded
    # implementation contracts are also kept separate, including missing old evidence.
    mandate = contract['mandate_sha256']
    left_limits, right_limits = ((identity.get('implementation_check') or {}).get('constraints_sha256')
                                 for identity in (left, right))
    return dict(cohort=row['cohort'], window=window, context=context, candidate_role=candidate_name,
                base_role=row['base_role'], base_account_role=base_name, comparison_protocol=plan['comparison_protocol'],
                mandate_sha256=mandate, execution_sources_sha256=AER.digest(left[source_key]),
                fee_and_account_code_sha256=AER.digest(account_code), current_signed_service=signed,
                candidate_constraints_sha256=left_limits, base_constraints_sha256=right_limits,
                base_provider_sha256=AER.digest(contract['base_provider']))


def comparison(row, active):
    cid = row['comparison_id']
    pointer, reviews, trial_event = active
    result_ref, review_ref, plan_ref = (row.get(k) for k in ('result_ref', 'economic_review_ref', 'plan_ref'))
    stamp = pd.Timestamp(row['started_at']).tz_convert('Asia/Shanghai').date() if row.get('started_at') else None
    evidence = dict(comparison_id=cid, result_sha256=(result_ref or {}).get('sha256'), result_ref=result_ref,
                    economic_review_ref=review_ref, plan_ref=plan_ref, central_revision=row['revision'],
                    central_task=row['run_id'], cohort=row['cohort'], start=row['start'], end=row['end'],
                    task_started_at=row['started_at'], delivery_status=row['status'], trial_plan_event=trial_event,
                    window_ended_before_task_start=bool(stamp and pd.Timestamp(row['end']).date() < stamp))
    if row['status'] != 'completed' or not result_ref:
        evidence['limitation'] = '当前中央交付没有已完成普通账户'
        return evidence, None
    try:
        with reader().store.batch_connections():
            return evidence, read_pair(row, evidence, pointer, reviews)
    except (OSError, KeyError, RuntimeError, ValueError) as exc:
        evidence['limitation'] = f'{type(exc).__name__}: {exc}'
        return evidence, None


def read_pair(row, evidence, pointer, reviews):
    cid = row['comparison_id']
    result, review, plan = (document(evidence[k]) for k in ('result_ref', 'economic_review_ref', 'plan_ref'))
    check(result['status'] == 'completed' and result['delivery_comparison_id'] == review['comparison_id'] == cid,
          '结果或经济复盘未绑定当前已完成比较')
    check(plan['lane'] == row['lane'] and canonical_hash(plan) == result['plan_id'], '冻结计划摘要或 lane 不符')
    design = next((item for item in plan['experiments'] if item['item_id'] == row['item_id']), None)
    check(design is not None, '冻结计划未登记该候选定义')
    evidence['recorded_evidence_stage'] = design.get('evidence_stage')
    delta = design.get('historical_delta') or ''
    if '历史样本重复使用' in delta:
        evidence['documented_window_reuse'] = delta
    if pointer:
        result, current = AER.read_active_replacement(
            pointer, result_ref=evidence['result_ref'], comparison_id=cid, lane=row['lane'], task_id=row['run_id'],
            original_plan_ref=evidence['plan_ref'], original_review_ref=evidence['economic_review_ref'],
            original_review_refs=reviews, store=reader().store)
        receipt, books = current['manifest'], current['accounts']
        evidence['current_service'] = dict(run_id=receipt['run_id'], environment=receipt['environment'],
                                           artifact_ref=receipt['artifact_ref'], build_sha256=receipt['build_sha256'],
                                           verified_roles=len(books), verified_table_refs=sum(len(b['tables']) for b in books.values()))
    else:
        check(not result.get('service_supersession'), '替换回执缺中央服务指针')
        books = {**result['accounts'], **result['base_accounts']}
    name = row['candidate_role']
    check(name in ('candidate', 'candidate:normal'), '登记角色不是普通策略候选')
    base_name = 'base:'+name
    contract = contract_proof(row, plan, books[name], books[base_name], name, base_name, bool(pointer))
    files = defaultdict(dict)
    for ref in review['account_refs']:
        path = Path(ref['path'])
        files[path.parent.name][path.name] = ref
    if row.get('base_normal_id'):
        b = books[base_name]
        check(row['base_normal_id'] in (b['account_id'], b.get('original_account_id')), '真实 Base 账户与中央角色不符')
    candidate, base = (role_book(books[role], files[books[role]['account_id']], row['initial_cash'], bool(pointer))
                       for role in (name, base_name))
    dates = FIRE.date_strings(base['returns'].index)
    check(dates == plan['delivery_contract']['sessions'] and dates[0] == row['start'] and dates[-1] == row['end']
          and base['returns'].index.equals(candidate['returns'].index), '实际普通账与冻结会话未严格对齐')
    # Review cohorts are keyed by comparison counterparts. The strategy is the left
    # leg of the Base pair and its own independently frozen book was checked above.
    cohort = review['cohorts'][base_name]
    check((cohort['start'], cohort['end'], cohort['initial_cash'], cohort['sessions']) ==
          (row['start'], row['end'], row['initial_cash'], len(dates)), '复盘中的普通 Base 配对 cohort 不匹配')
    contract['calendar_sha256'] = AER.digest(dates)
    contract['base_nav_sha256'] = base['nav_sha256']
    contract['base_daily_return_sha256'] = base['returns_sha256']
    nonzero = base['target'].loc[base['target']['target_weight'].ne(0)]
    contract['base_weights_sha256'] = AER.digest([
        FIRE.date_strings(pd.DatetimeIndex(base['target']['formation_date'].unique())),
        FIRE.date_strings(pd.DatetimeIndex(nonzero['formation_date'])), nonzero['ts_code'].tolist(),
        FIRE.array_sha(nonzero['target_weight'])])
    evidence.update(candidate=candidate['proof'], base=base['proof'], metrics=candidate['metrics'],
                    base_metrics=base['metrics'], group_id=AER.digest(contract))
    gap = candidate['metrics']['total_return'] - base['metrics']['total_return']
    evidence.update(excess_total_return=gap, outcome='higher' if gap > 1e-10 else 'lower' if gap < -1e-10 else 'equal')
    return contract, candidate, base


def group_diagnostics(group_id, items):
    contract, _, base = items[0][1]
    baseline = base['returns']
    evidence = {e['comparison_id']: e for e, _ in items}
    books = {e['comparison_id']: result[1] for e, result in items}
    check(len(books) == len(items), '可比组含重复比较编号')
    clusters = FIRE.behavior_clusters(books, baseline.index)
    stats, reps, sensitivity, eligible = FIRE.group_statistics(books, clusters, baseline)
    if len(reps) == 1 and len(clusters) == 1:
        stats['expected_max_sharpe'] = 0.0
        stats['dsr_assumption'] = '单个观察行为，按 N=1 的零 Sharpe 门槛，仅为名义 PSR，实际预筛次数未知'
    for rep, members in clusters.items():
        for cid in members:
            e = evidence[cid]
            e['behavior_cluster'] = rep
            e['dsr'] = (AER.target_dsr((books[cid]['returns']-baseline).to_numpy(), stats['expected_max_sharpe'])
                        if cid in eligible else None)
    return dict(group_id=group_id, contract=contract, sessions=len(baseline), base=base['proof'],
                comparison_ids=sorted(books), candidate_count=len(books), behavior_count=len(clusters),
                behavior_clusters=clusters, representative_order=reps, fold_nonconstant_representatives=sensitivity,
                outcomes=dict(Counter(e['outcome'] for e in evidence.values())), statistics=stats)


def historical_selection(strategy, comparisons):
    item = strategy['item_id']
    tasks = {e['central_task'] for e in comparisons}
    if 'research-legacy-top10-emn-20261115' in tasks:
        window = ['2024-03-26', '2026-04-21']
        return dict(finding='historical_rank_reuse', old_window=window, old_sharpe_rank=3,
                    overlapping_comparisons=[e['comparison_id'] for e in comparisons
                                             if e['start'] <= window[1] and e['end'] >= window[0]],
                    reason='观察到旧库 Sharpe 排名后，将此机制选入因果重建，部分复测与旧排名窗重叠。',
                    references=['reports/legacy-top10-review-20261115/README.md:107',
                                'reports/legacy-top10-migration-20261115/README.md:14'])
    if item == 'FSTA08-04':
        window = ['2017-01-03', '2026-06-09']
        return dict(finding='documented_retrospective_selection', old_window=window,
                    overlapping_comparisons=[e['comparison_id'] for e in comparisons
                                             if e['start'] <= window[1] and e['end'] >= window[0]],
                    reason='看过旧窗相对等权 Base 的收益与实操限制后选入首批重构，当前八格复核与原窗重叠。',
                    references=['docs/research-framework/historical-strategy-reconstruction.md:155',
                                'reports/salvage-fsta08-20261129/README.md:5'])
    if item in ('FSTA09-01', 'FSTA09-02', 'FSTA09-05'):
        return dict(finding='documented_parent_result_reuse', old_window=['2017-01-03', '2026-06-09'],
                    reason='原计划用已知父策略的收益与风险选定改进方向，并沿用旧父策略窗口。'
                           '现有记录只支持父结果影响新选题，无法认定该新定义曾按自身收益筛选。',
                    references=[f'reports/research-0569e0df063a4635a2c1510dca665e11/candidates/{item}/plan.md'])
    if item == 'EMN25-FAMILY-C3D1C5':
        return dict(finding='documented_parent_result_reuse',
                    reason='旧等权组合沿用三条已观察父路径，后续以同一组合定义复核。原文未给出完整父路径筛选规则。',
                    references=['reports/all-lane-period-coverage-20261006/pilot-stock/c704/README-v2.md:15',
                                f'reports/all-lane-period-coverage-20261006/emn-i25/{item}/cash_start_2020/review.md:5'])
    reused_reports = {
        'research-65d7bac3381b43259d8c269d2ece8c95': 'reports/research-65d7bac3381b43259d8c269d2ece8c95/README.md:17',
        'research-3eb15588c5a74c969b83dd79908c5d3d': 'reports/research-3eb15588c5a74c969b83dd79908c5d3d/README.md:7',
        'research-a15990824c1c409788a4a6307d573541': 'reports/research-a15990824c1c409788a4a6307d573541/README.md:5',
        'research-0569e0df063a4635a2c1510dca665e11': 'reports/research-0569e0df063a4635a2c1510dca665e11/README.md:5',
        'research-fsta-signal-20261105': 'reports/research-fsta-signal-20261105/README.md:52',
        'research-fsta-workflow-20261106': 'reports/research-fsta-workflow-20261106/plan.md:7',
    }
    references = [reused_reports[task] for task in sorted(tasks & reused_reports.keys())]
    if references:
        return dict(finding='documented_window_reuse', reason='原研究复用已曝光的历史窗或其重叠部分。'
                    '该记录不足以认定按这个候选自身收益筛选。', references=references)
    if any(e.get('documented_window_reuse') for e in comparisons):
        return dict(finding='documented_window_reuse', reason='冻结定义明确记载此前的历史样本复用，仅为探索。',
                    references=['docs/campaigns/equity_market_neutral.md'])
    return None


def compile_row(strategy, evidence):
    available = [e for e in evidence if 'outcome' in e]
    counts = Counter(e['outcome'] for e in available)
    finding = historical_selection(strategy, evidence)
    reason = (f"已配对 {len(available)}/{len(evidence)} 个普通格，其中 {counts['higher']} 胜、"
              f"{counts['lower']} 负、{counts['equal']} 平。")
    if finding:
        reason += finding['reason']
    else:
        reason += '已查记录未提供按历史收益筛选此定义的直接证据，既往预筛未知。'
    reason += '已查登记未找到绑定此定义的独立前瞻确认。'
    if any('matrix_exclusion' in e for e in available):
        reason += '原记录的对照身份已核对，配对结果保留。'
    return dict(strategy_id=strategy['id'], item_id=strategy['item_id'], status='limited',
                selection_finding=finding['finding'] if finding else 'no_direct_evidence', reason=reason,
                historical_selection=finding, evidence=evidence)


def apply_report_metadata(result, scope):
    """Apply chronology and statistical labels to already verified account comparisons."""
    groups = {g['group_id']: g for g in result['groups']}
    strategies = {s['id']: s for s in scope['strategies']}
    rows = []
    for row in result['rows']:
        strategy = strategies[row['strategy_id']]
        for evidence in row['evidence']:
            if 'matrix_exclusion' in evidence:
                evidence['control_definition_name'] = strategy['name']
                if 'group_id' in evidence:
                    evidence['matched_contract_id'] = evidence.pop('group_id')
            group = groups.get(evidence.get('group_id'))
            if group and group['behavior_count'] == 1 and evidence.get('dsr') is not None:
                evidence['nominal_psr'] = evidence['dsr']
                evidence['dsr'] = None
        rows.append(compile_row(strategy, row['evidence']))
    result['rows'] = rows
    everything = [e for row in rows for e in row['evidence']]
    result['coverage'].update(
        strategies_with_pairs=sum(any('outcome' in e for e in r['evidence']) for r in rows),
        strategies_with_dsr=sum(any(e.get('dsr') is not None for e in r['evidence']) for r in rows),
        strategies_with_nominal_psr=sum(any(e.get('nominal_psr') is not None for e in r['evidence']) for r in rows),
        candidate_outcomes=dict(Counter(e['outcome'] for e in everything if e.get('group_id'))),
        comparator_outcomes=dict(Counter(e['outcome'] for e in everything if 'matrix_exclusion' in e)),
        selection_findings=dict(Counter(r['selection_finding'] for r in rows)))
    result['methodology']['risk'] = ('仓位及风险证据绑定原 mandate、实施约束摘要、风险与费率相关账务实现、'
                                  '真实 Base 权重和实际敞口。候选与原 Base 可有各自定义的股票池或信号权重；'
                                  '跨池、仓位及风险差异限制机制归因。')
    result['methodology']['limits'] = ('同组可用历史样本只用于选择诊断。单一可见行为只给出名义 PSR。'
                                     '仓库 SPA 为同步全居中比较，试验集中度、时点问题和未知历史预筛限制推断。')
    return result


def run(scope, workers):
    active, search = central(scope)
    pending = defaultdict(list)
    for row in scope['comparisons']:
        pending[row['cohort'], row['start'], row['end']].append(row)
    groups, by_strategy = [], defaultdict(list)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for period, comparisons in sorted(pending.items(), key=lambda p: (-len(p[1]), p[0])):
            families = defaultdict(list)
            errors = Counter()
            arguments = [(row, active[row['record_key'], row['comparison_id']]) for row in comparisons]
            for row, (evidence, pair) in zip(comparisons, pool.map(lambda args: comparison(*args), arguments)):
                by_strategy[row['candidate_id']].append(evidence)
                if pair is None:
                    errors[evidence['limitation']] += 1
                elif row['item_id'] in FSTA_CONTROL_ITEMS | EMN_CONTROL_ITEMS:
                    evidence['matrix_exclusion'] = '原历史定义为负对照、基准参照或安慰剂'
                else:
                    families[evidence['group_id']].append((evidence, pair))
            groups.extend(group_diagnostics(gid, pairs) for gid, pairs in sorted(families.items()))
            print(scope['lane'], period, len(comparisons), len(families), list(errors)[:5], flush=True)
            FIRE.targets.cache_clear()
            nav_book.cache_clear()
    rows = [dict(strategy_id=strategy['id'], evidence=by_strategy[strategy['id']]) for strategy in scope['strategies']]
    everything = [e for r in rows for e in r['evidence']]
    git = subprocess.run(['git', 'ls-files', '--', '*precommit*', '*prospective*'], cwd=REPO,
                         check=True, capture_output=True, encoding='utf-8')
    result = dict(schema='neutral-tactical-selection-audit-v1', lane=scope['lane'], source_revision=scope['source_revision'],
                groups=groups, rows=rows, coverage=dict(strategies=len(rows), comparisons=len(everything),
                    paired=sum(e.get('group_id') is not None for e in everything),
                    verified_current_service=sum('current_service' in e for e in everything),
                    comparator_only_pairs=sum('matrix_exclusion' in e for e in everything),
                    unavailable=dict(Counter(e['limitation'] for e in everything if 'limitation' in e)),
                    outcomes=dict(Counter(e['outcome'] for e in everything if 'outcome' in e))),
                prospective_search={**search, 'git_tracked_path_matches': git.stdout.splitlines(),
                                    'accepted_independent_outcomes': 0},
                methodology=dict(grouping='同 lane、原合同与候选角色、真实 Base 内容、资金、费率及账务实现、风险约束摘要、成交来源和实际会话。服务替换使用当前验签账表，分别成组。独立年度现金起账不拼接。',
                    observations='逐格保留候选与原研究 Base 的累计净收益、回撤、实际仓位及冻结目标。主统计只用普通候选，控制、基准、费用及延迟情景不入矩阵。',
                    deduplication='按每交易日最近冻结目标对齐标的，权重完全相同或相关性严格大于 0.98 采用完全连接聚类，按比较编号确定代表。N 是可见候选行为数，实际历史搜索数未知。',
                    statistics='逐日净收益减同格真实 Base。逐策略 DSR 用本组行为数和 Sharpe 跨列离散度，PBO 用八个连续等长块 CSCV，SPA 用仓库的 20 日同步居中区块 bootstrap，1000 次、种子 1964053。组统计只作历史诊断。',
                    chronology='任务启动晚于窗口末端只证实历史追溯，直接筛选需由原研究记录支持。无直接证据的先前探索和未披露预筛仍未知。'))
    return apply_report_metadata(result, scope)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lanes', nargs='*', metavar='LANE')
    parser.add_argument('--workers', type=int, default=8)
    args = parser.parse_args()
    if set(args.lanes).difference(LANES):
        parser.error('LANE must be one of '+', '.join(LANES))
    for lane in args.lanes or LANES:
        path = HERE/lane/'scope.json'
        raw = path.read_bytes()
        scope = json.loads(raw)
        check(scope['lane'] == lane, '范围 lane 错误')
        result = run(scope, args.workers)
        check(result['coverage']['comparisons'] == len(scope['comparisons']), '比较格移出审计范围')
        result['scope_sha256'] = sha256(raw).hexdigest()
        path.with_name('selection.json').write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)+'\n',
                                                   encoding='utf-8')
        print(lane, result['coverage'], flush=True)


if __name__ == '__main__':
    main()
