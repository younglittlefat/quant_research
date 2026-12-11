"""Read current trend accounts and run historical candidate-only selection diagnostics."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import threading

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.fft import irfft, next_fast_len, rfft
from quant_research_observatory.lookahead import comparison_digest

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[1]
ROOT = REPORTS.parent
LANE = 'trend_following'
SHADOW_KEY = 'trend_following/trend-switch-shadow-20261119/registration'
spec = importlib.util.spec_from_file_location(
    'fire_selection_helpers', REPORTS / 'fire-bias-audit-20261210' / 'selection_audit.py')
fire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fire)
aer = fire.AER
local = threading.local()

CONTRACT = ('engine', 'runtime', 'cost_policy', 'slippage_bps', 'initial_cash', 'cost', 'delay',
            'withdrawal', 'fire', 'execution_units', 'slot_limit', 'account_window', 'execution_session')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def reader():
    if not hasattr(local, 'reader'):
        local.reader = aer.ObservatoryData()
    return local.reader


@lru_cache(maxsize=512)
def archived_doc(stamp, path, size):
    return aer.doc(reader(), {'sha256': stamp, 'path': path, **({'bytes': size} if size else {})})


def document(ref):
    return archived_doc(ref['sha256'], ref['path'], ref.get('bytes'))


def parquet(ref):
    return pq.ParquetFile(BytesIO(aer.blob(reader(), ref)))


@lru_cache(maxsize=1024)
def nav_table(stamp, path, size, cash):
    ref = {'sha256': stamp, 'path': path, **({'bytes': size} if size else {})}
    table = parquet(ref)
    nav_col = 'nav_cny' if 'nav_cny' in table.schema.names else 'equity'
    cols = ['trade_date', nav_col, 'daily_return']
    cols.extend(c for c in ('withdrawal_cny', 'unmet_withdrawal_cny') if c in table.schema.names)
    nav = table.read(columns=cols).to_pandas()
    cal = pd.DatetimeIndex(nav.pop('trade_date')).normalize()
    require(not cal.empty and cal.is_unique and cal.is_monotonic_increasing, '净值日历缺失、乱序或重复')
    require(np.isfinite(nav).all().all() and (nav[nav_col] > 0).all(), '净值或收益包含非法值')
    require(all(nav[c].eq(0).all() for c in cols[3:]), '普通趋势账户有提款')
    equity = nav[nav_col]
    returns = nav['daily_return']
    require(np.allclose(equity/equity.shift(fill_value=cash)-1, returns, rtol=0, atol=1e-10),
            '逐日净收益与独立起账本息不一致')
    returns.index = cal
    return returns, float(equity.iloc[-1]/cash-1), fire.array_sha(equity), fire.array_sha(returns)


@lru_cache(maxsize=768)
def targets(stamp, path, size):
    ref = {'sha256': stamp, 'path': path, **({'bytes': size} if size else {})}
    table = parquet(ref)
    fields = table.schema.names
    day = next((k for k in ('formation_date', 'formation', 'trade_date') if k in fields), None)
    require(day, '目标表未登记形成日期')
    if {'ts_code', 'target_weight'} <= set(fields):
        frame = table.read(columns=[day, 'ts_code', 'target_weight']).to_pandas()
    else:
        frame = table.read().to_pandas().melt(id_vars=[day], var_name='ts_code', value_name='target_weight')
    frame = frame.rename(columns={day: 'formation_date'})
    frame['formation_date'] = pd.to_datetime(frame['formation_date']).dt.normalize()
    frame['target_weight'] = pd.to_numeric(frame['target_weight'], errors='raise').astype(float)
    require(frame['formation_date'].notna().all() and frame['ts_code'].notna().all()
            and np.isfinite(frame['target_weight']).all(), '目标表有非法值')
    # Collapse storage-only repeated rows, preserving genuine zero-exposure formation events.
    frame = frame.drop_duplicates().sort_values(['formation_date', 'ts_code'], ignore_index=True)
    require(not frame.duplicated(['formation_date', 'ts_code']).any(), '同形成日同标的目标冲突')
    frame['ts_code'] = frame['ts_code'].astype('category')
    nonzero = frame[frame['target_weight'].ne(0)]
    signature = aer.digest([fire.date_strings(pd.DatetimeIndex(frame['formation_date'].unique())),
                            fire.date_strings(pd.DatetimeIndex(nonzero['formation_date'])),
                            nonzero['ts_code'].tolist(), fire.array_sha(nonzero['target_weight'])])
    return frame, signature


def ref_args(ref):
    return ref['sha256'], ref['path'], ref.get('bytes')


def review_files(review):
    out = defaultdict(dict)
    for ref in review.get('account_refs', []):
        p = Path(ref['path'])
        name = p.stem if p.suffix == '.parquet' else p.name
        old = out[p.parent.name].setdefault(name, ref)
        require(old['sha256'] == ref['sha256'], '复盘同一账户表存在不同摘要')
    return out


def partial_result(result):
    roles = result.get('roles') or {}
    blocks = {role: item['reason'] for role, item in roles.items() if item.get('handling') == 'unknown_ID'}
    candidate = roles.get('candidate', {}).get('observation') or {}
    base = roles.get('base:candidate') or {}
    preparation = result.get('preparation_result_ref')
    if preparation:
        document(preparation)
    return dict(status='blocked', phase=result.get('phase'), funds_executed=result.get('funds_executed'),
                role_blocks=blocks, preparation_result_ref=preparation,
                candidate_partial_account_id=candidate.get('account_id'),
                candidate_partial_manifest_ref=candidate.get('manifest_ref'), base_retained_account_id=base.get('old_account_id'),
                base_retained_manifest_ref=base.get('old_manifest_ref'))


def describe(account, files, registered_id=None):
    aid = account.get('account_id') or registered_id
    require(aid, '缺中央账户身份')
    refs = files[aid]
    manifest_ref = account.get('manifest_ref') or refs.get('manifest.json')
    require(manifest_ref and manifest_ref['sha256'] == account.get('manifest_sha256', manifest_ref['sha256']),
            '账户 manifest 与中央摘要不符')
    require(not registered_id or registered_id in (aid, account.get('original_account_id')),
            '账表账户身份与中央登记不同')
    tables = account.get('tables')
    if tables:
        identity = account['identity']  # Signed replacement is already verified by the service reader.
        audit = account['audit']
    else:
        manifest = document(manifest_ref)
        identity, audit = manifest['identity'], manifest['audit']
        require(not account.get('identity') or account['identity'] == identity, '归档账户计算身份不符')
        tables = {}
        for name, entry in (manifest.get('tables') or manifest.get('files') or {}).items():
            key = name.removesuffix('.parquet')
            if key in refs and entry['sha256'] == refs[key]['sha256']:
                tables[key] = refs[key]
    require(audit['status'] == 'passed', '原账户审计未通过')
    require('daily_equity' in tables, '净值表未与原账户 manifest 绑定')
    return identity, dict(account_id=aid, manifest_ref=manifest_ref, nav_ref=tables['daily_equity'],
                          target_ref=tables.get('targets') or tables.get('frozen_targets'))


def pair_contract(left, right, row):
    ctx = {key: left.get(key) for key in CONTRACT}
    require(ctx == {key: right.get(key) for key in CONTRACT}, '资金、费用、执行、窗口或会话合同不同')
    require(ctx['initial_cash'] == row['initial_cash'] and ctx['cost'] == 1 and ctx['withdrawal'] is False
            and ctx['delay'] == 1, '初始资本或普通执行情景不符')
    if ctx['account_window']:
        require(ctx['account_window'] == {k: row[k] for k in ('start', 'end')}, '账户身份窗口不同')
    if ctx['execution_session']:
        require(not ctx['execution_session'].get('initial_positions'), '非独立空仓起账')
    if left.get('shared_market_ref') or right.get('shared_market_ref'):
        key = 'shared_market_ref'
    elif left.get('execution_sources') and right.get('execution_sources'):
        key = 'execution_sources'
        require(all(all(a.get('sources', {}).get(k) == v for k, v in a[key].items()) for a in (left, right)),
                '执行来源缺完整输入身份支持')
    else:
        key = 'sources'
    if key == 'sources' and not left.get(key) and not right.get(key) and left.get('runtime') and row.get('plan_ref'):
        plan = document(row['plan_ref'])
        market = plan.get('market_ref') or {}
        require(market.get('sha256') == left['runtime'] == right.get('runtime') and market.get('path'),
                '早期形成服务的账户 runtime 未绑定同一冻结市场引用')
        document(market)
        return ctx, {'frozen_plan_market_ref': market['sha256']}
    require(left.get(key) and left[key] == right.get(key), '候选与真实 Base 的冻结执行输入不同或缺失')
    return ctx, {key: left[key]['sha256'] if key == 'shared_market_ref' else aer.digest(left[key])}


def load_book(proof, cash, window):
    values, total, nav_sha, return_sha = nav_table(*ref_args(proof['nav_ref']), cash)
    require((values.index[0].strftime('%Y-%m-%d'), values.index[-1].strftime('%Y-%m-%d')) == window,
            '净值实际日期与当前格窗口不同')
    frame, target_sha = targets(*ref_args(proof['target_ref'])) if proof['target_ref'] else (None, None)
    return dict(returns=values, total=total, target=frame, target_signature=target_sha,
                proof={**proof, 'daily_return_sha256': return_sha, 'nav_values_sha256': nav_sha})


def load(row):
    cid = row['comparison_id']
    evidence = dict(comparison_id=cid, result_sha256=(row.get('result_ref') or {}).get('sha256'),
                    result_ref=row.get('result_ref'), economic_review_ref=row.get('economic_review_ref'),
                    plan_ref=row.get('plan_ref'), central_revision=row['revision'], central_task=row['record_key'],
                    window=[row['start'], row['end']], cohort=row['cohort'], pairs=[], errors={})
    output = []
    try:
        require(row['status'] == 'completed' and row.get('result_ref'), f"中央交付状态 {row['status']}")
        res = document(row['result_ref'])
        if res.get('status') == 'blocked':
            evidence['blocked_current_result'] = partial_result(res)
        require(res.get('status') != 'blocked', res.get('reason') or '当前交付结果已撤销或受阻')
        require(res.get('delivery_comparison_id', cid) == cid, '结果未绑定该中央比较')
        if res.get('purpose') == 'engineering_fixture':
            evidence.update(exclusion='engineering_fixture', limits=res.get('limits'))
            return evidence, output
        review = document(row['economic_review_ref']) if row.get('economic_review_ref') else {}
        require(review.get('comparison_id') == cid and review.get('complete') is True,
                '缺同一比较的完整经济复盘')
        require(review.get('candidate_id') in (row['candidate_id'], row.get('economic_candidate_id')),
                '经济复盘候选身份不符')
        evidence['design_stage'] = (res.get('design') or {}).get('evidence_stage')
        claimed = res.get('signed_service') or {}
        evidence['service'] = {k: res.get(k, claimed.get(k)) for k in ('run_id', 'environment', 'artifact_ref', 'build_sha256')}
        files = review_files(review)
        pointer = row.get('current_service_result')
        if pointer:
            with reader().store.batch_connections():
                _, verified = aer.read_active_replacement(
                    pointer, result_ref=row['result_ref'], comparison_id=cid, lane=LANE, task_id=row['run_id'],
                    original_plan_ref=row['plan_ref'], original_review_refs=row['current_service_review_refs'],
                    store=reader().store)
            books = verified['accounts']
            review = verified['manifest']['evaluation']
            evidence['service'].update(run_id=res['service_run_id'], active_replacement_verified=True,
                                       verified_roles=len(books), verified_table_refs=sum(len(x['tables']) for x in books.values()))
        else:
            require(not res.get('service_supersession'), '缺中央服务替换指针')
            books = {**res.get('accounts', {}), **res.get('base_accounts', {})}
        role = row.get('candidate_role') or 'candidate'
        if role not in books and role+':normal' in books:
            role += ':normal'
        require(role in books or (not books and row.get('candidate_normal_id')), '缺明确候选普通账户')
        identity, proof = describe(books.get(role, {}), files, row.get('candidate_normal_id'))
        window = row['start'], row['end']
        candidate = load_book(proof, row['initial_cash'], window)
        declared = row.get('base_role')
        require(declared, '中央缺真实 Base 角色')
        comparisons, spans = review['comparisons'], review['cohorts']
        names = declared if isinstance(declared, list) else [declared]
        controls = sorted(k for k in comparisons if (k.endswith(':normal') or k in books)
                          and not k.startswith('base:') and k.removesuffix(':normal') not in names
                          and not k.endswith(('_cost', '_delay', ':cost', ':delay')))
        evidence['other_normal_roles'] = controls
        for name in names:
            try:
                possible = ([name+':normal', name] if isinstance(declared, list)
                            else ['base:'+role, name+':normal', name])
                key = next((x for x in possible if x in comparisons and (x in books or not books)), None)
                require(key, '复盘或当前账缺登记的真实 Base')
                base_identity, base_proof = describe(books.get(key, {}), files, row.get('base_normal_id'))
                ctx, source = pair_contract(identity, base_identity, row)
                base = load_book(base_proof, row['initial_cash'], window)
                require(candidate['returns'].index.equals(base['returns'].index), '候选与真实 Base 实际交易日不同')
                span = spans[key]
                require(all(span[k] == row[k] for k in ('start', 'end', 'initial_cash')), '复盘窗口或资本不符')
                official = comparisons[key]
                for book, side in ((candidate, 'candidate'), (base, 'control')):
                    total = official[side].get('total_return')
                    if total is not None:
                        require(abs(book['total']-total) <= 1e-8, f'{side} 累计净收益与复盘不符')
                # Identical economic Base and account contract across observations. Source identity is proved within each pair.
                cal = candidate['returns'].index
                group = aer.digest([row['cohort'], name, ctx, fire.date_strings(cal), base['target_signature'],
                                    base['proof']['nav_values_sha256'], base['proof']['daily_return_sha256']])
                delta = candidate['total'] - base['total']
                item = dict(group_id=group, declared_base_role=name, actual_base_role=key, candidate_role=role,
                            candidate=candidate['proof'], base=base['proof'], execution_source=source,
                            candidate_total_return=candidate['total'], base_total_return=base['total'],
                            excess_total_return=delta, outcome='higher' if delta>1e-10 else 'lower' if delta< -1e-10 else 'equal')
                evidence['pairs'].append(item)
                output.append((group, item, ctx, candidate, base))
            except (ValueError, KeyError, RuntimeError, OSError, TypeError) as error:
                evidence['errors'][name] = f'{type(error).__name__}: {error}'
    except Exception as error:
        evidence['errors']['comparison'] = f'{type(error).__name__}: {error}'
    return evidence, output


def group_result(group_id, members):
    first = members[0]
    base = first[4]
    baseline = base['returns']
    books = {cid: {**candidate, 'kind': 'candidate'} for cid, _, _, candidate, _ in members}
    weights_available = all(book['target'] is not None for book in books.values())
    if weights_available:
        clusters = fire.behavior_clusters(books, baseline.index)
    else:
        by_hash = defaultdict(list)
        for cid, book in sorted(books.items()):
            by_hash[book['proof']['daily_return_sha256']].append(cid)
        clusters = {group[0]: group for group in by_hash.values()}
    eligible = {cid for cid, book in books.items() if (book['returns']-baseline).std(ddof=1)>1e-15}
    representatives = [cid for cluster in clusters.values() if (cid := next((k for k in cluster if k in eligible), None))]

    def statistics(ids, count):
        if len(ids) < 2:
            return dict(pbo=None, spa_pvalue=None, expected_max_sharpe=None, observed_columns=len(ids),
                        effective_n=count, reason='少于两个非恒定候选列')
        matrix = pd.DataFrame({cid: books[cid]['returns'] for cid in ids})
        c5 = aer.diag._c5_family(matrix, ids[:1], count, baseline, None, 8, 20, 1000, 1964053)[ids[0]]
        if c5['pbo'] is None:
            c5['pbo_sensitivity_fold_nonconstant'] = aer.stable_pbo_sensitivity(matrix, baseline)
        return {k: v for k, v in c5.items() if k not in ('behavior_clusters', 'dsr')}

    main = statistics(representatives, len(clusters))
    raw = statistics(sorted(eligible), len(books)) if len(clusters) < len(books) else None
    by_member = {cid: rep for rep, values in clusters.items() for cid in values}
    for cid, pair, _, book, _ in members:
        values = (book['returns']-baseline).to_numpy()
        pair['behavior_cluster'] = by_member[cid]
        pair['dsr'] = aer.target_dsr(values, main['expected_max_sharpe']) if cid in eligible else None
        if raw:
            pair['dsr_unclustered_sensitivity'] = aer.target_dsr(values, raw['expected_max_sharpe']) if cid in eligible else None
    return dict(group_id=group_id, window=[str(baseline.index[0].date()), str(baseline.index[-1].date())],
                sessions=len(baseline), cohort=first[1]['cohort'], base_role=first[1]['declared_base_role'],
                contract=first[2], base=base['proof'], candidates=len(books),
                distinct_strategies=len({m[1]['strategy_id'] for m in members}),
                outcomes=dict(Counter(m[1]['outcome'] for m in members)),
                controls_used_in_statistics=0, cluster_method='U16_target_correlation_gt_0.98' if weights_available
                else 'exact_daily_return_only_targets_unavailable', clusters=clusters, representatives=representatives,
                actual_independent_search_count=None, zero_excess_variance=sorted(set(books)-eligible),
                c5=main, unclustered_sensitivity=raw)


def archive_excerpt(path, line, finding, **metadata):
    raw = (ROOT / path).read_bytes()
    require(1 <= line <= len(raw.splitlines()), f'原文行号越界 {path}:{line}')
    return dict(path=path, line=line, source_sha256=aer.sha256(raw).hexdigest(), finding=finding, **metadata)


def history(item, evidence):
    labels = set(item['aliases']) | {item['item_id']}
    patch_window = ['2020-01-02', '2026-12-02']
    r85 = 'reports/research-e0429658582c442f9a080bf1d5ff460f/plan.md'
    r87 = 'reports/research-018f6b51177e44c1aa21751434244644/plan.md'
    r88 = 'reports/research-af3f761c0f4346edb98aad5b39f22a04/plan.md'
    original_i24 = ('D:/git/backtesting/requirement_docs/06_web_ui/01_research_platform/'
                    '03_strategy_family_experiments/20260729_0928_web_req_research_platform_trend_iter24_'
                    'constituent_fundamental_denominator_repricing_full_capital_replacement.md')
    if 'I24-A03' in labels:
        window = ['2020-08-14', '2025-12-01']
        return 'historical_rank_reuse', [
            archive_excerpt(original_i24, 270, '旧 Iter24 原表 Sharpe 0.9858，全轮最高，原判断关闭', old_window=window),
            archive_excerpt('reports/legacy-top10-review-20261115/README.md', 60,
                            '可恢复旧库样本 Sharpe 第二名，被列为优先复核', old_window=window, rank=2, sharpe=.986),
            archive_excerpt('reports/legacy-top10-migration-20261115/trend-review.md', 21,
                            '原排名窗完整落入已曝光的八周期重建连续窗')]
    old_ranked = {'I24-C01': (61, 3), 'I23-A03': (62, 4), 'I12-B05': (63, 5),
                  'I24-A01': (64, 6), 'I11-A04': (65, 7), 'I11-A01': (66, 8),
                  'I11-A03': (67, 9), 'I24-A04': (68, 10)}
    for label in sorted(labels):
        if label in old_ranked:
            line, rank = old_ranked[label]
            records = [archive_excerpt('reports/legacy-top10-review-20261115/README.md', line,
                '旧排行可核；已查记录未证明当前中央格由该榜决定', rank=rank,
                old_window=['2020-08-14', '2025-12-01'])]
            if label == 'I23-A03':
                records.append(archive_excerpt('D:/git/backtesting/requirement_docs/06_web_ui/01_research_platform/'
                    '03_strategy_family_experiments/20260728_2205_web_req_research_platform_trend_iter23_'
                    'capital_supply_clearing_full_capital_replacement.md', 400,
                    '旧原文 PBO 0.7421、四个坏窗中仅改善两个、破坏正窗口，原配方关闭；该 PBO 使用旧一轮口径'))
            return 'historical_ranking_observed', records
    if labels.intersection(('T42-09', 'T42-15')):
        return 'documented_retrospective_selection', [archive_excerpt(
            'reports/selected-history-backfill-20261112/README.md', 14,
            '选定旧历史定义补格前已经有 2022—2026 五个年度结果；材料未载按收益排名入选',
            old_window=['2022-01-04', '2026-09-30']), archive_excerpt(
            'reports/selected-history-backfill-20261112/README.md', 92,
            '两项连续补格均低于真实 Base，原 15 项 Holm 结论及关闭状态保留')]
    direct = {'TS85-09': (r85, '读完 R84 已签日账归因后增列第 9 项，仅保护两个工业期货，豁免有色股票阶段', 'R84'),
              'TS87-06': (r87, '读完 R86 连续峰谷逐标的账后增列第 6 项，针对能化深回撤提出工业急涨减半', 'R86'),
              'TS88-09': (r88, '读完 R87 年度结果后增列第 9 项，仅将两只工业期货目标乘 0.95', 'R87')}
    for label in sorted(labels):
        if label in direct:
            plan, reason, prior = direct[label]
            return 'documented_retrospective_selection', [archive_excerpt(plan, 9, reason,
                prior_round=prior, old_window=patch_window)]
    if labels.intersection(('TS85-06', 'TS85-07', 'TS85-08', 'TS88-06', 'TS88-07', 'TS88-08')):
        is_r85 = any(label.startswith('TS85-') for label in labels)
        return 'documented_retrospective_design', [archive_excerpt(r85 if is_r85 else r88, 9,
            '该候选由前轮已签连续账启发并在本轮收益前冻结；原计划没有证据表明它按本轮收益入选',
            old_window=patch_window)]
    if 'TS82-05' in labels:
        return 'documented_historical_parent_reuse', [archive_excerpt(
            'reports/research-8f0f8f5e1f724c80af0203d95304ebfb/plan.md', 49,
            '复用已知连续年化 22.63% 的 R80 价格对照作父仓，固定 159980 → 512400 配对；难以排除事后靶向，原计划没有注明按配对排行选码',
            old_window=patch_window)]
    if 'TS86-02' in labels:
        return 'documented_historical_parent_reuse', [archive_excerpt(
            'reports/research-80d52156f0aa4e979a87fd06c469407a/plan.md', 25,
            '明确继承 TS85-09 已曝光历史父仓，只在深度亏损半数会话排搭档；现有原文不足以证明阈值事后调优',
            old_window=patch_window)]
    if 'T43-CROSSASSET' in labels:
        return 'documented_retrospective_selection', [archive_excerpt(
            'reports/live-shortlist-20261130/README.md', 71, '公布看过历史同窗收益与回撤后的 T43 开盘版点名依据',
            old_window=['2020-01-02', '2026-09-30']), archive_excerpt(
            'docs/research-framework/live-strategy-nomination.md', 32, '随后用户点名同策略开盘版独立实盘；上线本身不构成预承诺的前瞻选型验证')]
    documented = {
        'TS74-04': ('reports/research-ebee5285aed24c7b80ae26e598a08ee5/plan.md', 31),
        'TS75-02': ('reports/research-28e6867cab3943bd90f7933b24915169/plan.md', 17),
        'TS75-04': ('reports/research-28e6867cab3943bd90f7933b24915169/plan.md', 27),
    }
    for label in sorted(labels):
        if label in documented:
            path, line = documented[label]
            return 'no_direct_evidence', [archive_excerpt(path, line,
                '查到原计划定义；现有谱系复核记录后续继承，原计划未显示本项根据当轮结果入选', old_window=patch_window)]
        if label.startswith(('TS86-', 'TS87-', 'TS88-')):
            path = {'TS86': 'reports/research-80d52156f0aa4e979a87fd06c469407a/plan.md',
                    'TS87': r87, 'TS88': r88}[label[:4]]
            return 'no_direct_evidence', [archive_excerpt(path, 9,
                '原轮计划确认共用已曝光历史，现有记录未指向本项的定向事后增列或按收益入选', old_window=patch_window)]
    return 'no_direct_evidence', []


def central_prospective():
    db = reader().store
    with db.connection() as con, con.cursor() as cur:
        cur.execute('SET TRANSACTION READ ONLY')
        cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        cur.execute(f"""SELECT kind,record_key,revision,body FROM {db.prefix}head
                        JOIN {db.prefix}record USING (kind,record_key,revision)
                        WHERE (kind REGEXP 'prospect|commitment|shadow' OR record_key REGEXP 'prospect|precommit|shadow|holdout')
                          AND (record_key LIKE %s OR kind REGEXP 'prospect|commitment')
                        ORDER BY kind,record_key""", (LANE+'/%',))
        heads = []
        for kind, key, rev, raw in cur.fetchall():
            entry = dict(kind=kind, record_key=key, revision=rev)
            if key == SHADOW_KEY:
                value = json.loads(raw)
                entry.update({k: value[k] for k in ('scope', 'stage', 'candidates', 'base', 'registered_at',
                                                    'first_execution', 'last_execution', 'forward_sessions')})
                proof = next(x for x in value['proof'] if x['name'] == 'study.json')
                study = document(proof)
                entry['study_ref'] = proof
                entry['historical_parity_refs'] = {key: study[key] for key in ('low_target_reference', 'trend58_target_reference')}
                root = reader().original_path(proof).parent
                entry['observation_files'] = sorted(p.name for p in root.glob('*-open.json'))
                entry['failure_files'] = sorted(p.name for p in root.glob('*-failure.json'))
                entry['final_observation_exists'] = (root/'final-observation.json').is_file()
            heads.append(entry)
    return heads


def attach_history(rows, strategies, prospective):
    for row, item in zip(rows, strategies, strict=True):
        require(row['strategy_id'] == item['id'], '重绑定策略 ID 或顺序不同')
        finding, records = history(item, row['evidence'])
        for record in records:
            old = record.get('old_window')
            if old:
                record['intersections'] = [dict(comparison_id=e['comparison_id'],
                    window=[max(old[0], e['window'][0]), min(old[1], e['window'][1])]) for e in row['evidence']
                    if max(old[0], e['window'][0]) <= min(old[1], e['window'][1])]
        row.update(selection_finding=finding, historical_evidence=records, status='limited',
                   prior_lookahead_status=(item.get('lookahead') or {}).get('status'))
        reasons = [r['finding'] for r in records]
        if not reasons:
            reasons = ['在已查原文和中央交付中尚无该项事后入选的直接证据']
        if row['comparisons_paired'] < len(row['evidence']):
            reasons.append(f"{len(row['evidence'])-row['comparisons_paired']} 格无核实的可比普通账户，细节见 evidence")
        if any(e.get('blocked_current_result', {}).get('role_blocks') for e in row['evidence']):
            reasons.append('当前部分回执保留修订候选及原 Base 账户引用；身份对照缺上市前输入，原全合同仍受阻')
        reasons.append('历史交叉验证、早段或独立现金起账均不能证明独立前瞻，未取得足够前瞻证据')
        if item['item_id'] in ('TREND58-VOLUME-MAGNITUDE', 'TREND60-LOW-CORRELATION'):
            shadow = next((e for e in prospective if e['record_key'] == SHADOW_KEY), None)
            if shadow:
                row['prospective_evidence'] = shadow
                row['status'] = 'prospective_pending'
                reasons.append('有按未来日历预登记的真实操作影子；20 会话尚未结案，且该登记只验证可执行性')
        row['reason'] = '。'.join(reasons)+'。'


def audit(scope):
    groups, comparisons = defaultdict(list), defaultdict(list)
    evidence_all = []
    with ThreadPoolExecutor(max_workers=8) as workers:
        for j, (row, result) in enumerate(zip(scope['comparisons'], workers.map(load, scope['comparisons']), strict=True), 1):
            evidence, pairs = result
            evidence_all.append(evidence)
            sid = row['candidate_id']
            comparisons[sid].append(evidence)
            for gid, pair, ctx, candidate, base in pairs:
                pair.update(strategy_id=sid, cohort=row['cohort'])
                groups[gid].append((row['comparison_id'], pair, ctx, candidate, base))
            if j % 200 == 0:
                print(f'{j}/{len(scope["comparisons"])} comparisons, {len(groups)} groups', flush=True)
    group_rows = [group_result(gid, members) for gid, members in sorted(groups.items())]
    rows = [dict(strategy_id=s['id'], item_id=s['item_id'], status='limited',
                 comparisons_paired=sum(bool(e['pairs']) for e in comparisons[s['id']]), evidence=comparisons[s['id']])
            for s in scope['strategies']]
    expected = {(r['comparison_id'], r['result_ref']['sha256']) for r in scope['comparisons']}
    actual = [(e['comparison_id'], e['result_sha256']) for row in rows for e in row['evidence']]
    require(len(expected) == len(actual) and expected == set(actual), '结果未覆盖全部中央比较')
    prospective = central_prospective()
    attach_history(rows, scope['strategies'], prospective)
    return dict(source_revision=scope['source_revision'], lane=LANE, rows=rows, groups=group_rows,
                central_prospective_census=prospective,
                coverage=dict(strategies=len(rows), comparisons=len(expected), groups=len(groups),
                              comparisons_paired=sum(bool(e['pairs']) for e in evidence_all),
                              comparisons_with_errors=sum(bool(e['errors']) for e in evidence_all),
                              active_replacements_verified=sum(e.get('service', {}).get('active_replacement_verified', False) for e in evidence_all),
                              excluded=dict(Counter(e['exclusion'] for e in evidence_all if 'exclusion' in e))),
                method=dict(pbo='CSCV 8 块 70 折，按逐日净超额 Sharpe；允许弃尾，显式报告非恒定列限制',
                            spa='仓库 C5 居中、学生化、同序块自助法；块长 20，会话按候选联合抽样，1000 次，seed 1964053。',
                            dsr='日频净超额，记录偏度、峰度修正的概率；搜索次数以可见候选行为簇为代理。',
                            caveats=['先配中央原 Base；多 Base 是各自合同内的平行对比，并非额外搜索',
                                     '主要统计只有候选，以同窗、资金和账户执行合同及相同真实 Base 账路径分组',
                                     'CSC​V 的训练及留出共享历史，年度空仓账户仍可能与选型和连续账户重叠',
                                     '未登记预筛、丢弃试验、非独立候选、样本重叠与执行偏差限制解释；统计不做单独淘汰依据']))


def hansen_spa(values, block_length=20, draws=1000, seed=1964053):
    """Consistent recentering with a common stationary bootstrap and long-run variance."""
    length, _ = values.shape
    means = values.mean(axis=0)
    centered = values-means
    width = next_fast_len(2*length-1)
    ft = rfft(centered, n=width, axis=0)
    cov = irfft(ft.conj()*ft, n=width, axis=0)[:length]/length
    lags = np.arange(1, length)
    chance_to_continue = 1-1/min(block_length, length//2)
    weights = ((1-lags/length)*chance_to_continue**lags
               + (lags/length)*chance_to_continue**(length-lags))
    variance = cov[0]+2*weights@cov[1:]
    require((variance > 0).all(), 'SPA 长期方差不可用')
    standard_error = np.sqrt(variance/length)
    observed = max(0., float((means/standard_error).max()))
    null_mean = np.where(means < -standard_error*np.sqrt(2*np.log(np.log(length))), means, 0.)
    generator = np.random.default_rng(seed)
    exceed = 0
    for offset in range(0, draws, 50):
        size = min(50, draws-offset)
        fresh = generator.integers(length, size=(size, length))
        restart = generator.random((size, length)) >= chance_to_continue
        restart[:, 0] = True
        steps = np.arange(length)
        anchors = np.maximum.accumulate(np.where(restart, steps, 0), axis=1)
        indices = (np.take_along_axis(fresh, anchors, axis=1)+steps-anchors) % length
        counts = np.stack([np.bincount(row, minlength=length) for row in indices])
        simulated = (counts@centered/length+null_mean)/standard_error
        exceed += int(np.count_nonzero(np.maximum(0., simulated.max(axis=1)) >= observed))
    return (exceed+1)/(draws+1)


def add_hansen(result):
    by_group = defaultdict(dict)
    for row in result['rows']:
        for e in row['evidence']:
            for pair in e['pairs']:
                by_group[pair['group_id']][e['comparison_id']] = pair

    def calculate(group):
        main = group['c5']
        if main.get('spa_pvalue') is None:
            return
        members = by_group[group['group_id']]
        cash = group['contract']['initial_cash']
        baseline = nav_table(*ref_args(group['base']['nav_ref']), cash)[0]
        checks = [(main, group['representatives'])]
        if group['unclustered_sensitivity'] and group['unclustered_sensitivity'].get('spa_pvalue') is not None:
            checks.append((group['unclustered_sensitivity'], sorted(set(members)-set(group['zero_excess_variance']))))
        for stats, ids in checks:
            stats.setdefault('centered_c5_spa_pvalue', stats['spa_pvalue'])
            try:
                vals = []
                for cid in ids:
                    individual = nav_table(*ref_args(members[cid]['candidate']['nav_ref']), cash)[0]
                    require(individual.index.equals(baseline.index), 'SPA 账户日历不同')
                    vals.append((individual-baseline).to_numpy())
                stats['spa_pvalue'] = hansen_spa(np.column_stack(vals))
            except (ValueError, KeyError, RuntimeError, OSError) as error:
                stats['spa_pvalue'] = None
                stats['spa_error'] = str(error)

    with ThreadPoolExecutor(max_workers=8) as workers:
        for _ in workers.map(calculate, result['groups']):
            pass
    result['method']['spa'] = ('Hansen consistent SPA，长期方差学生化及候选联合 stationary bootstrap；'
                               '平均块长 20，会话重采样 1000 次，seed 1964053。仓库旧居中版本单列为敏感性。')
    result['method']['references'] = {
        'spa': 'https://doi.org/10.1198/073500105000000063',
        'pbo': 'https://papers.ssrn.com/sol3/Papers.cfm?abstract_id=2326253',
        'dsr': 'https://doi.org/10.2139/ssrn.2460551',
    }


def comparison_bindings(scope):
    return {r['comparison_id']: (r['candidate_id'], r['result_ref'], r['economic_review_ref'], r.get('plan_ref'),
                                  r['record_key'], r['revision'], [r['start'], r['end']], r['cohort'])
            for r in scope['comparisons']}


def refresh_missing_pairs(result, scope):
    """Read back unresolved cells without discarding their initial error evidence."""
    scope_rows = {r['comparison_id']: r for r in scope['comparisons']}
    affected = defaultdict(dict)
    pending = [(r, i, e) for r in result['rows'] for i, e in enumerate(r['evidence']) if e['errors']]
    with ThreadPoolExecutor(max_workers=8) as workers:
        replies = workers.map(load, (scope_rows[e['comparison_id']] for _, _, e in pending))
        for (row, index, old), (updated, pairs) in zip(pending, replies, strict=True):
            if not pairs:
                if updated.get('blocked_current_result'):
                    old['blocked_current_result'] = updated['blocked_current_result']
                if updated['errors'] != old['errors']:
                    old['retry_errors'] = updated['errors']
                continue
            old_groups = {p['group_id'] for p in old['pairs']}
            new_groups = {gid for gid, _, _, _, _ in pairs}
            require(old_groups <= new_groups, '恢复的读回丢失上一轮可比账户')
            updated['initial_readback_limits'] = old['errors']
            row['evidence'][index] = updated
            for gid, pair, ctx, candidate, base in pairs:
                pair.update(strategy_id=row['strategy_id'], cohort=updated['cohort'])
                affected[gid][updated['comparison_id']] = (updated['comparison_id'], pair, ctx, candidate, base)
    existing = {g['group_id']: g for g in result['groups']}
    for row in result['rows']:
        row['comparisons_paired'] = sum(bool(e['pairs']) for e in row['evidence'])
        for e in row['evidence']:
            for pair in e['pairs']:
                gid, cid = pair['group_id'], e['comparison_id']
                if gid in affected and cid not in affected[gid]:
                    ctx = existing[gid]['contract']
                    cash, window = ctx['initial_cash'], tuple(e['window'])
                    affected[gid][cid] = (cid, pair, ctx, load_book(pair['candidate'], cash, window),
                                          load_book(pair['base'], cash, window))
    existing.update({gid: group_result(gid, list(members.values())) for gid, members in affected.items()})
    result['groups'] = [existing[gid] for gid in sorted(existing)]
    all_cells = [e for row in result['rows'] for e in row['evidence']]
    result['coverage'].update(groups=len(existing), comparisons_paired=sum(bool(e['pairs']) for e in all_cells),
                              comparisons_with_errors=sum(bool(e['errors']) for e in all_cells))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history-only', action='store_true', help='Refresh documentary findings on the same frozen accounts')
    parser.add_argument('--finish-existing', action='store_true', help='Verify an existing selection readback and add Hansen SPA')
    args = parser.parse_args()
    scope_bytes = (HERE/'scope.json').read_bytes()
    scope = json.loads(scope_bytes)
    require(scope['lane'] == LANE and len(scope['strategies']) == 759, '范围不是 759 个趋势策略')
    scope_sha = aer.sha256(scope_bytes).hexdigest()
    path = HERE/'selection.json'
    if args.history_only or args.finish_existing:
        result = json.loads(path.read_bytes())
        expected = comparison_bindings(scope)
        actual = {e['comparison_id']: (r['strategy_id'], e['result_ref'], e['economic_review_ref'], e['plan_ref'],
                                       e['central_task'], e['central_revision'], e['window'], e['cohort'])
                  for r in result['rows'] for e in r['evidence']}
        require(actual == expected and result['source_revision'] == scope['source_revision'],
                '既有读回的候选、账户、复盘、日期、中央版本与正式 scope 不同')
        if args.finish_existing:
            refresh_missing_pairs(result, scope)
        prospective = central_prospective()
        result['central_prospective_census'] = prospective
        by_id = {r['strategy_id']: r for r in result['rows']}
        require(len(by_id) == len(result['rows']) == len(scope['strategies']), '策略范围数量不同')
        result['rows'] = [by_id[item['id']] for item in scope['strategies']]
        attach_history(result['rows'], scope['strategies'], prospective)
    else:
        result = audit(scope)
    if not args.history_only and 'references' not in result['method']:
        add_hansen(result)
    result['scope_sha256'] = scope_sha
    result['comparison_digest'] = comparison_digest(scope['comparisons'])
    result['coverage']['selection_findings'] = dict(Counter(r['selection_finding'] for r in result['rows']))
    result['coverage']['selection_statuses'] = dict(Counter(r['status'] for r in result['rows']))
    result['coverage']['comparisons_with_dsr'] = sum(any(p['dsr'] is not None for p in e['pairs'])
                                                     for r in result['rows'] for e in r['evidence'])
    result['coverage']['strategies_with_dsr'] = sum(any(p['dsr'] is not None for e in r['evidence'] for p in e['pairs'])
                                                    for r in result['rows'])
    path.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':'))+'\n', encoding='utf-8')
    print(result['coverage'], flush=True)


if __name__ == '__main__':
    main()
