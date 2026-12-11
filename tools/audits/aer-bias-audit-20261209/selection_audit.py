"""Read registered AER evidence and reproduce the selection diagnostics without account execution."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

from quant_research.core import lookahead_diagnostics as diag
from quant_research_backtest_service.historical_replacement import read_active_replacement
from quant_research_observatory.data import ObservatoryData


HERE = Path(__file__).resolve().parent
LANE = 'adaptive_etf_rotation'


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def blob(reader, ref):
    stamp = ref['sha256']
    paths = (reader.original_path(ref), reader.store.object_path(stamp))
    for path in dict.fromkeys(paths):
        if path.is_file():
            raw = path.read_bytes()
            if sha256(raw).hexdigest() == stamp and ref.get('bytes', len(raw)) == len(raw):
                return raw
    raw = reader.store.resolve(stamp).read_bytes()
    if sha256(raw).hexdigest() != stamp or ref.get('bytes', len(raw)) != len(raw):
        raise ValueError(f'冻结引用校验失败 {stamp}')
    return raw


def doc(reader, ref):
    return json.loads(blob(reader, ref))


def central(scope):
    reader = ObservatoryData()
    with reader.store.connection() as con, con.cursor() as cur:
        cur.execute('SET TRANSACTION READ ONLY')
        cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        cur.execute("""SELECT h.record_key, h.revision,
                       JSON_EXTRACT(r.body,'$.service_supersessions'),
                       JSON_EXTRACT(r.body,'$.started_at'), JSON_EXTRACT(r.body,'$.status')
                       FROM qr_head h JOIN qr_record r USING (kind,record_key,revision)
                       WHERE h.kind='research_session' AND h.record_key LIKE %s""", (LANE+'/%',))
        heads = {key: dict(revision=rev, pointers=json.loads(p or '{}'),
                          started_at=json.loads(t or 'null'), status=json.loads(st or 'null'),
                          replacement_reviews=defaultdict(list))
                 for key, rev, p, t, st in cur.fetchall()}
        for key, head in heads.items():
            if not head['pointers']:
                continue
            cur.execute("""SELECT JSON_EXTRACT(body,'$.deliveries') FROM qr_record
                           WHERE kind='research_session' AND record_key=%s AND revision=%s""",
                        (key, head['revision']))
            for delivery in json.loads(cur.fetchone()[0]):
                cid = delivery.get('comparison_id')
                if cid not in head['pointers'] or delivery.get('status') != 'completed':
                    continue
                if delivery.get('result_ref') != head['pointers'][cid].get('result_ref'):
                    raise ValueError(f'当前服务指针与同一格交付不一致 {cid}')
                if delivery.get('economic_review_ref'):
                    head['replacement_reviews'][cid].append(delivery['economic_review_ref'])
        cur.execute("""SELECT seq,sha256,body FROM qr_event WHERE stream_key=%s AND
                       JSON_UNQUOTE(JSON_EXTRACT(body,'$.operation')) IN
                       ('plan','claim','diagnostic_finish','reflect','failure','reserve_round','revise')
                       ORDER BY seq""", ('lane:'+LANE,))
        events = [(seq, sha, json.loads(body)) for seq, sha, body in cur.fetchall()]
        cur.execute("""SELECT kind,record_key,revision FROM qr_head
                       WHERE (record_key LIKE '%%prospect%%' OR record_key LIKE '%%precommit%%')
                       AND (record_key LIKE %s OR kind LIKE '%%commit%%')""", (LANE+'/%',))
        prospects = cur.fetchall()
    for r in scope['comparisons']:
        if r['record_key'] not in heads:
            raise ValueError(f"中央缺任务 {r['record_key']}")
    plans, reviews = {}, {}
    for seq, stamp, row in events:
        operation, payload = row['operation'], row['payload']
        entry = dict(event_seq=seq, event_sha256=stamp, at=row['at'])
        trial = payload.get('trial_id')
        if operation == 'plan' and trial:
            experiment = payload.get('experiment') or {}
            plans.setdefault(trial, {**entry, 'evidence_stage': experiment.get('evidence_stage'),
                                     'round_key': payload.get('round_key')})
        if operation == 'reflect' and trial:
            reviews.setdefault(trial, entry)
    return heads, plans, reviews, prospects, Counter(e[2]['operation'] for e in events)


@lru_cache(maxsize=512)
def read_tables(nav_path, nav_sha, nav_bytes, targets_path, targets_sha, targets_bytes):
    reader = ObservatoryData()
    nav, targets = [pd.read_parquet(BytesIO(blob(reader, dict(path=path, sha256=stamp, **size))))
                    for path, stamp, size in ((nav_path, nav_sha, {'bytes': nav_bytes} if nav_bytes else {}),
                                              (targets_path, targets_sha, {'bytes': targets_bytes} if targets_bytes else {}))]
    nav = nav.set_index(pd.DatetimeIndex(nav['trade_date']).normalize())
    weights = targets.set_index(pd.DatetimeIndex(targets.pop('formation_date')).normalize())
    if not nav.index.is_unique or not nav.index.is_monotonic_increasing:
        raise ValueError('净值日历重复或乱序')
    if not weights.index.is_unique or not weights.index.is_monotonic_increasing:
        raise ValueError('目标权重日历重复或乱序')
    return nav, weights


def role_book(reader, book, files):
    manifest_ref = book.get('manifest_ref') or files.get('manifest.json')
    if not manifest_ref or manifest_ref['sha256'] != book.get('manifest_sha256'):
        raise ValueError('账表 manifest 未绑定候选账户')
    manifest = doc(reader, manifest_ref) if not book.get('tables') else None
    if manifest and manifest.get('identity') != book.get('identity'):
        raise ValueError('账表 manifest 计算身份不同')
    table_refs = book.get('tables') or {Path(name).stem: r for name, r in files.items() if name.endswith('.parquet')}
    if manifest:
        manifest_tables = manifest.get('tables') or manifest.get('files') or {}
        for name in ('daily_equity', 'frozen_targets'):
            record = manifest_tables.get(name) or manifest_tables.get(name+'.parquet')
            if not record or record['sha256'] != table_refs[name]['sha256']:
                raise ValueError(f'经济复盘与 manifest 的 {name} 摘要不同')
    nav_ref, target_ref = (table_refs[k] for k in ('daily_equity', 'frozen_targets'))
    nav, weights = read_tables(*(v for r in (nav_ref, target_ref) for v in (r['path'], r['sha256'], r.get('bytes'))))
    return dict(nav=nav, weights=weights, nav_ref=nav_ref, target_ref=target_ref, manifest_ref=manifest_ref,
                account_id=book['account_id'], target_id=book['identity'].get('targets'))


def normal_roles(books, base, role):
    identity = books[role]['identity']
    for name, book in books.items():
        if (name != role and (':cost' in name or ':delay' in name or name.endswith(('_cost', '_delay')))):
            continue
        if name.startswith('base:') or name == base or name in ('deployed', 'deployed:normal'):
            continue
        if all(book.get('identity', {}).get(k) == identity.get(k)
               for k in ('cost', 'delay', 'withdrawal')):
            yield name


def context(identity):
    return {k: identity.get(k) for k in ('initial_cash', 'cost', 'delay', 'withdrawal', 'engine', 'slot_limit')}


def weight_signature(frame):
    active = frame.loc[:, frame.ne(0).any()].sort_index(axis=1)
    return digest([list(active.columns), active.index.strftime('%Y-%m-%d').tolist(),
                   sha256(active.to_numpy(dtype='<f8').tobytes()).hexdigest()])


def load(row, heads, reader=None):
    reader = reader or ObservatoryData()
    head = heads[row['record_key']]
    pointer = head['pointers'].get(row['comparison_id'])
    result = doc(reader, row['result_ref'])
    review = doc(reader, row['economic_review_ref']) if row.get('economic_review_ref') else {}
    if review and review.get('comparison_id') != row['comparison_id']:
        raise ValueError('复盘比较编号不同')
    if result.get('delivery_comparison_id', row['comparison_id']) != row['comparison_id']:
        raise ValueError('结果比较编号不同')
    group_evidence = {'result_ref': row['result_ref'], 'economic_review_ref': row.get('economic_review_ref')}
    plan_ref = row.get('plan_ref') or result.get('plan_ref')
    group_evidence['plan_ref'] = plan_ref
    signed = bool(pointer)
    if pointer:
        result, current = read_active_replacement(
            pointer, result_ref=row['result_ref'], comparison_id=row['comparison_id'], lane=LANE, task_id=row['run_id'],
            original_plan_ref=row['plan_ref'], original_review_ref=row.get('economic_review_ref'),
            original_review_refs=head['replacement_reviews'][row['comparison_id']], store=reader.store)
        books = current['accounts']
        receipt = current['manifest']
        group_evidence.update(service_run_id=receipt['run_id'], environment=receipt['environment'],
                              artifact_ref=receipt['artifact_ref'], attested_at=receipt.get('attested_at'))
    else:
        if result.get('service_supersession'):
            raise ValueError('当前替换结果缺中央指针')
        books = {**(result.get('accounts') or result.get('account_refs') or {}), **result.get('base_accounts', {})}
    candidate = row['candidate_role'] or 'candidate'
    candidate = next((name for name in (candidate, candidate+':normal') if name in books), None)
    if not candidate:
        raise ValueError('结果没有已计算普通候选账户')
    base = 'base:'+candidate
    base_kind = 'registered_deployed_base'
    if base not in books and row.get('trial_id') and row['base_role'] == 'deployed':
        base, base_kind = 'deployed:normal', 'historical_trial_deployed_role'
    if row['base_role'] != 'deployed' or base not in books:
        raise ValueError('原合同未绑定部署 Base')
    files_by_account = defaultdict(dict)
    for ref in review.get('account_refs', []):
        path = Path(ref['path'])
        files_by_account[path.parent.name][path.name] = ref
    base_book = role_book(reader, books[base], files_by_account[books[base]['account_id']])
    base_identity = books[base]['identity']
    calendar = base_book['nav'].index
    if (calendar[0].strftime('%Y-%m-%d'), calendar[-1].strftime('%Y-%m-%d')) != (row['start'], row['end']):
        raise ValueError('Base 净值首尾与中央窗口不一致')
    baseline = base_book['nav']['daily_return'].astype(float)
    if not np.isfinite(baseline).all():
        raise ValueError('Base 净收益存在非有限值')
    base_context = context(base_identity)
    base_signature = digest([base_kind, row['cohort'], base_context,
                             calendar.strftime('%Y-%m-%d').tolist(), weight_signature(base_book['weights']),
                             sha256(baseline.to_numpy(dtype='<f8').tobytes()).hexdigest()])
    roles, failures = {}, {}
    for name in normal_roles(books, base, candidate):
        account = books[name]
        ident = account['identity']
        try:
            if context(ident) != base_context or account['audit'].get('status') != 'passed':
                raise ValueError('普通账户执行上下文不同或原账户复核未通过')
            source_key = 'execution_sources' if ident.get('execution_sources') and base_identity.get('execution_sources') else 'sources'
            if not ident.get(source_key) or ident.get(source_key) != base_identity.get(source_key):
                raise ValueError('普通角色与 Base 未证明共用交易来源')
            book = role_book(reader, account, files_by_account[account['account_id']])
            if not book['nav'].index.equals(calendar) or not np.isfinite(book['nav']['daily_return']).all():
                raise ValueError('普通角色的逐日净值未严格对齐')
            asset_pnl = (((review.get('account_summary') or {}).get('roles') or {}).get(name) or {})
            asset_pnl = asset_pnl.get('periods', {}).get('full_cohort', {}).get('asset_pnl_cny', {})
            book.update(asset_pnl=asset_pnl, signed=signed, register_role=name)
            roles[name] = book
        except Exception as exc:
            failures[name] = str(exc)
    return dict(row=row, roles=roles, failures=failures, candidate=candidate, base_book=base_book,
                base_kind=base_kind, base_context=base_context, signature=base_signature,
                signed=signed, **group_evidence)


def safe_load(row, heads):
    try:
        if not row.get('result_ref') or row['status'] != 'completed':
            raise ValueError('中央没有完成的当前结果')
        reader = ObservatoryData()
        with reader.store.batch_connections():
            return load(row, heads, reader), None
    except Exception as exc:
        return None, f'{type(exc).__name__}: {exc}'


def representatives(books):
    """Complete-link U16 as in the core, with a vectorized correlation matrix."""
    assets = sorted({name for book in books.values() for name in book['weights'].columns})
    names = sorted(books)
    vectors = np.stack([books[name]['weights'].reindex(columns=assets, fill_value=0).to_numpy().ravel()
                        for name in names]).astype(float, copy=False)
    if not np.isfinite(vectors).all():
        raise ValueError('冻结目标有非有限数值')
    hashes = [sha256(vector.astype('<f8', copy=False).tobytes()).digest() for vector in vectors]
    vectors -= vectors.mean(axis=1, keepdims=True)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    np.divide(vectors, norms, out=vectors, where=norms > 0)
    close = vectors @ vectors.T > .98
    clusters = {}
    for i, name in enumerate(names):
        peer = next((key for key, values in clusters.items()
                     if all(close[i, j] or hashes[i] == hashes[j] for j in values)), name)
        clusters.setdefault(peer, []).append(i)
    return {key: [names[i] for i in values] for key, values in clusters.items()}


def role_proof(book):
    return {k: book[k] for k in ('account_id', 'target_id', 'nav_ref', 'target_ref', 'manifest_ref')}


def concentration(book, base, cash):
    nav = book['nav']['nav_cny'].astype(float)
    baseline = base['nav']['nav_cny'].astype(float)
    increments = nav.diff().fillna(nav.iloc[0]-cash)
    relative = (nav-baseline).diff().fillna(nav.iloc[0]-baseline.iloc[0])
    yearly = increments.groupby(increments.index.year).sum().to_dict()
    yearly_excess = relative.groupby(relative.index.year).sum().to_dict()
    asset_pnl = book['asset_pnl']
    flags = diag.c2_concentration(asset_pnl, yearly if len(yearly)>1 else {})
    return {**flags, 'asset_pnl_source': 'economic_review_full_cohort' if asset_pnl else None,
            'largest_positive_asset': max(asset_pnl, key=asset_pnl.get) if asset_pnl and max(asset_pnl.values()) > 0 else None,
            'year_pnl_cny': yearly, 'year_excess_pnl_cny': yearly_excess,
            'top_positive_excess_year_share': diag.c2_concentration({}, yearly_excess)['top_year_share'] if len(yearly)>1 else None}


def target_dsr(values, cutoff):
    scale = values.std(ddof=1)
    if cutoff is None or scale <= 1e-15:
        return None
    sr = values.mean()/scale
    variance = 1 - skew(values)*sr + (kurtosis(values, fisher=False)-1)*sr**2/4
    return float(norm.cdf((sr-cutoff)*np.sqrt((len(values)-1)/variance))) if variance > 0 else None


def stable_pbo_sensitivity(frame, baseline):
    values = frame.subtract(baseline, axis=0).to_numpy(dtype=float)
    block_size = len(values)//8
    if block_size < 2:
        return None
    blocks = values[:block_size*8].reshape(8, block_size, -1)
    stable = np.ones(values.shape[1], dtype=bool)
    for split in combinations(range(8), 4):
        half = blocks[list(split)].reshape(-1, values.shape[1])
        stable &= half.std(axis=0, ddof=1) > 1e-15
    pbo, folds, dropped = diag._pbo(values[:, stable], 8)
    return dict(pbo=pbo, retained_columns=int(stable.sum()), excluded_columns=int((~stable).sum()),
                cscv_folds=folds, trailing_sessions=dropped)


def diagnostics(items, group_id, *, signed_only=False):
    base = items[0]['base_book']
    calendar = base['weights'].index
    books, pairs, excluded = {}, {}, {}
    for item in items:
        if signed_only and not item['signed']:
            continue
        for role, book in item['roles'].items():
            key = item['row']['comparison_id']+'/'+role
            if not book['weights'].index.equals(calendar):
                excluded[key] = '冻结形成日历不同'
                continue
            books[key] = book
            pairs[key] = item, role
    if not books:
        return None, {}
    clusters = representatives(books)
    baseline = base['nav']['daily_return'].astype(float)
    eligible = lambda key: (books[key]['nav']['daily_return'] - baseline).std(ddof=1) > 1e-15
    reps = [next((k for k in group if eligible(k)), None) for group in clusters.values()]
    reps = [k for k in reps if k]
    frame = pd.DataFrame({k: books[k]['nav']['daily_return'] for k in reps})
    c5 = {}
    if len(reps) > 1:
        out = diag._c5_family(frame, reps, len(clusters), baseline, None, 8, 20, 1000, 1964053)
        c5 = {k: v for k, v in out[reps[0]].items() if k not in ('dsr', 'behavior_clusters')}
        if c5.get('pbo') is None:
            c5['pbo_sensitivity_fold_nonconstant'] = stable_pbo_sensitivity(frame, baseline)
    cutoff = c5.get('expected_max_sharpe')
    candidate_data, leaders = {}, []
    group_membership = {member: representative for representative, members in clusters.items() for member in members}
    for key, (item, role) in pairs.items():
        if role != item['candidate']:
            continue
        book = books[key]
        nav = book['nav']['nav_cny']
        base_nav = item['base_book']['nav']['nav_cny']
        item_cash = item['base_context']['initial_cash']
        excess = float((nav.iloc[-1]-base_nav.iloc[-1])/item_cash)
        c2 = concentration(book, item['base_book'], item_cash)
        values = (book['nav']['daily_return'] - baseline).to_numpy()
        candidate_data[item['row']['comparison_id']] = dict(
            group_id=group_id, excess_total_return=excess, role=role, signed=item['signed'],
            dsr=target_dsr(values, cutoff), cluster=group_membership[key], c2=c2,
            candidate=role_proof(book), base=role_proof(item['base_book']))
        leaders.append((excess, item['row']['candidate_id']))
    first = items[0]
    group = dict(group_id=group_id, cohort=first['row']['cohort'], window=[first['row']['start'], first['row']['end']],
                 base_kind=first['base_kind'], base_context=first['base_context'], base=role_proof(base),
                 base_path_fingerprint=first['signature'], sessions=len(baseline), signed_only=signed_only,
                 total_comparisons=len(items), role_observations=len(books),
                 signed_observations=sum(book['signed'] for book in books.values()),
                 candidates=len(leaders), controls=len(books)-len(leaders),
                 candidate_above_base=sum(x>0 for x, _ in leaders), candidate_equal_base=sum(x==0 for x, _ in leaders),
                 candidate_below_base=sum(x<0 for x, _ in leaders),
                 effective_n_lower_bound=len(clusters), nonconstant_columns=len(reps),
                 constant_clusters_excluded_from_c5=len(clusters)-len(reps), c5=c5,
                 clusters=clusters, excluded_roles=excluded,
                 top_candidate=max(leaders, default=None), bottom_candidate=min(leaders, default=None),
                 role_evidence={name: role_proof(book) for name, book in books.items()},
                 representative_roles=reps)
    return group, candidate_data


def compile_rows(scope, results, error_map, plans, reviews):
    rows = []
    by_strategy = defaultdict(list)
    comparison_by_trial = {r['trial_id']: r for r in scope['comparisons'] if r.get('trial_id')}
    for r in scope['comparisons']:
        by_strategy[r['candidate_id']].append(r)
    for strategy in scope['strategies']:
        sid = strategy['id']
        comps = by_strategy[sid]
        comps = sorted(comps, key=lambda r: (r['cohort'] != 'continuous', not bool(r.get('trial_id')),
                                             r['start'], r['comparison_id']))
        exposure = []
        for r in comps:
            trial = r.get('trial_id')
            if trial not in plans:
                continue
            p = plans[trial]
            prior = [(name, evidence) for name, evidence in reviews.items() if name != trial
                     and evidence['at'] < p['at'] and name in comparison_by_trial
                     and comparison_by_trial[name]['start'] <= r['end'] and comparison_by_trial[name]['end'] >= r['start']]
            exposure.append({**p, 'trial_id': trial, 'first_central_review': reviews.get(trial),
                             'prior_overlapping_projected_trial_reviews': len(prior),
                             'latest_prior_overlapping_review': max(prior, key=lambda pair: pair[1]['at']) if prior else None})
        audited = [{**results[r['comparison_id']], 'comparison_id': r['comparison_id'], 'cohort': r['cohort']}
                   for r in comps if r['comparison_id'] in results]
        checked = [d for d in audited if d['dsr'] is not None]
        main = next((d for d in checked if d['cohort']=='continuous'), checked[0] if checked else None)
        observed = next((d for d in audited if d['cohort']=='continuous'), audited[0] if audited else None)
        if main:
            reason = (f"有同窗同 Base 搜索矩阵，代表格 DSR={main['dsr']:.4f}，"
                      f"相对 Base 累计净收益差 {main['excess_total_return']*100:+.2f} 个百分点。"
                      "窗口已暴露，未取得独立未来确认。")
            risk = 'reused_history_with_c5'
        elif observed:
            reason = '已核对同窗普通账和真实 Base，行为组内非恒定列不足或形成日历不齐。历史结果仍待独立未来确认。'
            risk = 'paired_history_c5_incomplete'
        else:
            reason = '中央保留当前定义和比较登记，此次未取得可纳入同窗同 Base 矩阵的普通账。原有失败和缺口见逐格证据。'
            risk = 'missing_comparable_matrix'
        if exposure:
            count = max(e['prior_overlapping_projected_trial_reviews'] for e in exposure)
            if count:
                reason += f' 中央记录显示冻结前已有 {count} 条重叠窗口试验复盘可见。'
        rows.append(dict(strategy_id=sid, status='limited', risk=risk, reason=reason,
                         evidence=dict(item_id=strategy['item_id'], aliases=strategy.get('aliases', []),
                                       central_tasks=strategy.get('task_ids', []), exposure=exposure,
                                       prospective='no_independently_confirmed_commitment_found',
                                       primary_diagnostic=main or observed, diagnostics=audited,
                                       blocked_or_unread=[{'comparison_id': r['comparison_id'], 'cohort': r['cohort'],
                                                           'reason': error_map[r['comparison_id']]}
                                                          for r in comps if r['comparison_id'] in error_map]),
                         result_refs=[{k:r.get(k) for k in ('comparison_id','cohort','result_ref','economic_review_ref')}
                                      for r in comps if r.get('result_ref')]))
    return rows


def add_history_context(value):
    """Attach verified document context that the result books alone cannot encode."""
    if 'history_context' in value:
        return value
    fixed_review = 'reports/research-base-replacement-aer-20261117/README.md'
    aer255_review = 'reports/research-aer-core-offense-20261118/README.md'
    top10_review = 'reports/legacy-top10-review-20261115/README.md'
    rows = value['rows']
    value['history_context'] = dict(
        related_control_lineage=[{
            'original_items': ['AER253-04', 'AER254-03'],
            'original_roles': ['fixed', 'ten'],
            'later_roles': ['control:original_fixed:normal', 'control:original_ten:normal'],
            'later_items': [f'AER255-0{i}' for i in range(1,6)],
            'finding': '旧 fixed、TEN 因历史表现被选作替代方向的专项只读复核，随后仍以原控制身份保留。AER255 独立核心另有就绪时钟。没有发现把这两条原控制作为新正式候选登记的证据；不同窗口和时钟不能按名字合并。',
            'documents': [fixed_review, aer255_review, 'reports/research-aer-core-offense-20261118/prestudy.md'],
        }],
        demonstrated_retrospective_selection=[{
            'item': 'I77-D01', 'prior_rank': 1, 'legacy_window': ['2017-08-24','2026-05-08'],
            'selection_basis': '旧库 Top10 依据旧收益排序，I77-D01 原排名第一。后续按新执行身份重建，连续窗与排序期重叠。',
            'documents': [top10_review, 'reports/legacy-top10-migration-20261115/aer-review.md'],
        }],
        aer255_definition={'git_commit': 'a15b57254f1f0b58dc89ed8401b73d3f1cf5dc3c',
                           'git_commit_at': '2026-11-18T01:48:53+08:00',
                           'last_account_session': '2026-11-17',
                           'frozen_batch_sha256': ['fa97b87270dd0c007468bb4201a1f1f2cba6c94a4e2ff5319181b9f13af29933',
                                                   'f55a8b9ba5fca424968477684ffc5ad72c2d87439559f691f2b6ca41b6d6e89d'],
                           'documents': [aer255_review, 'reports/research-aer-core-offense-20261118/requirements.md']},
        prospective_scope='未找到绑定同一冻结定义、在未来窗口起日前公开登记并已实现独立账户的证据。限于已查中央记录、冻结计划、复盘和报告。')
    context = value['history_context']
    for row in rows:
        evidence = row['evidence']
        aliases = set(evidence['aliases']) | {evidence['item_id']}
        if 'I77-D01' in aliases:
            evidence['retrospective_selection'] = context['demonstrated_retrospective_selection'][0]
            row['risk'] = 'known_historical_winner_selection'
            row['reason'] += ' 原定义从旧库收益前十中按第一名选入复测，重建的连续窗口与旧排序窗口重叠。'
        if aliases.intersection(context['related_control_lineage'][0]['original_items']):
            evidence['control_lineage'] = context['related_control_lineage'][0]
            row['reason'] += ' 原 fixed、TEN 后续被单独复核并作为原名控制保留。'
        if aliases.intersection(context['related_control_lineage'][0]['later_items']):
            evidence['control_lineage'] = context['related_control_lineage'][0]
            evidence['definition_chronology'] = context['aer255_definition']
            row['reason'] += ' 账户截至 2026-11-17，定义提交于 11 月 18 日。'
        for detail in evidence['diagnostics']:
            c2 = detail['c2']
            if len(c2['year_pnl_cny']) < 2:
                c2.update(top_year_share=None, year_hhi=None, top_positive_excess_year_share=None)
                c2['high_concentration'] = (c2['top_asset_share'] or 0) >= .35
                c2['status'] = 'flagged' if c2['high_concentration'] else 'observed' if c2['asset_pnl_source'] else 'unverified'
        primary = evidence['primary_diagnostic']
        if primary and primary['c2']['high_concentration']:
            c2 = primary['c2']
            if c2['top_year_share'] is not None and c2['top_year_share'] >= .5:
                row['reason'] += f" 正贡献年份中，单一年度占 {c2['top_year_share']:.1%}。"
            elif c2['top_asset_share'] is not None and c2['top_asset_share']>=.35:
                row['reason'] += f" 正贡献标的中，{c2['largest_positive_asset']} 占 {c2['top_asset_share']:.1%}。"
    value['coverage']['strategy_with_frozen_development_event'] = sum(bool(r['evidence']['exposure']) for r in rows)
    value['coverage']['strategy_with_prior_overlapping_central_reviews'] = sum(
        any(e['prior_overlapping_projected_trial_reviews'] for e in r['evidence']['exposure']) for r in rows)
    return value


def run(scope, *, primary_only=False):
    heads, plans, reviews, prospects, events = central(scope)
    by_period = defaultdict(list)
    for row in scope['comparisons']:
        if not primary_only or not row['cohort'].startswith('cash_start_'):
            by_period[row['cohort'], row['start'], row['end']].append(row)
    groups, results, errors, provenance = [], {}, {}, {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for period, comparisons in sorted(by_period.items(), key=lambda item: item[0][0].startswith('cash_start_')):
            loaded = defaultdict(list)
            for row, (data, error) in zip(comparisons, pool.map(lambda r: safe_load(r, heads), comparisons)):
                cid = row['comparison_id']
                if error:
                    errors[cid] = error
                    continue
                if data['candidate'] not in data['roles']:
                    errors[cid] = data['failures'].get(data['candidate'], '普通策略账户缺失')
                provenance[cid] = {k: data[k] for k in ('result_ref', 'economic_review_ref', 'plan_ref', 'signed', 'failures')}
                provenance[cid].update({k: data[k] for k in ('service_run_id','environment','artifact_ref','attested_at') if k in data})
                loaded[data['signature']].append(data)
            for sig, items in sorted(loaded.items()):
                group, found = diagnostics(items, sig)
                if group:
                    groups.append(group)
                    results.update(found)
                signed_items = [v for v in items if v['signed']]
                if signed_items:
                    if len(signed_items) == len(items):
                        if group:
                            group['signed_only'] = True
                        continue
                    signed_group, signed_rows = diagnostics(signed_items, sig+'-signed', signed_only=True)
                    if signed_group:
                        groups.append(signed_group)
                        for cid, detail in signed_rows.items():
                            if cid in results:
                                results[cid]['signed_only_diagnostic'] = {'group_id': detail['group_id'], 'dsr': detail['dsr']}
            print(period, len(comparisons), sum(len(v) for v in loaded.values()), len(loaded), flush=True)
            read_tables.cache_clear()
    rows = compile_rows(scope, results, errors, plans, reviews)
    return dict(schema='aer-selection-audit-v1', lane=LANE, scope_source_revision=scope['source_revision'],
                coverage=dict(strategies=len(rows), scope_comparisons=len(scope['comparisons']),
                              assessed_comparisons=sum(map(len, by_period.values())), candidate_matrix_comparisons=len(results),
                              strategy_with_c5=sum(any(d['dsr'] is not None for d in r['evidence']['diagnostics']) for r in rows),
                              central_heads=len(heads), central_history_events=events, central_plan_trials=len(plans),
                              central_reflected_trials=len(reviews), central_prospective_records=prospects,
                              unavailable_comparisons=len(errors)),
                methodology=dict(benchmark='同起止、同净值历、同权重指纹、同普通执行口径的合同部署 Base；旧开发帐仅按原 deployed 角色单列。',
                                 signed='中央替换格走 read_active_replacement 全回执验签；旧合同账核中央结果、复盘及 manifest 摘要。',
                                 c5='逐日净收益减同历 Base；U16 权重完全链接聚类严格 >0.98。N 为可验行为簇下界。CSCV 8 连续块，SPA 使用仓库 20 日同步区块居中 bootstrap，1000 次。组级 PBO/SPA 仅用于评价本组；DSR 使用本策略逐日超额与组基准。',
                                 denominator='登记失败保留；缺少可比目标或净值、未登记预筛和历史业绩未知选择不能从现有分母推定。对照、反向对照共计搜索行为；同定义年度、费率情景和重试不叠加到连续账户 N。',
                                 chronology='冻结时点仅采中央 plan 事件，早于该时点的同窗或重叠试验复盘是历史可见下界；任务开始时间与后来验签时间另列，均不替代冻结。',
                                 limits='相同执行字段和同一 Base 路径为可比前提；真实数据版本、选型预试和定义发布时间仍有残余不可观测。各年独立账户仅各自诊断，不能拼接。'),
                heads={key: {k: v for k, v in value.items() if k not in ('pointers','replacement_reviews')}
                       for key, value in heads.items()},
                groups=groups, comparison_provenance=provenance, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--primary-only', action='store_true', help='先核连续及历史自定义周期')
    parser.add_argument('--scope', default=HERE/'scope.json', type=Path)
    parser.add_argument('--output', default=HERE/'selection.json', type=Path)
    parser.add_argument('--readback', type=Path, help='以此前的同一脚本读账 JSON 补齐历史说明')
    args = parser.parse_args()
    scope = json.loads(args.scope.read_bytes())
    value = json.loads(args.readback.read_bytes()) if args.readback else run(scope, primary_only=args.primary_only)
    if value['scope_source_revision'] != scope['source_revision']:
        raise ValueError('读账与网站范围版本不一致')
    value = add_history_context(value)
    args.output.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
