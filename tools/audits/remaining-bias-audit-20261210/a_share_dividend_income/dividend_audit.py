"""Audit the central A-share dividend deliveries and their signed historical accounts."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.core import lookahead_diagnostics as diag
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.dividend_first_round import SCENARIOS, matrix
from quant_research_backtest_service.protocol import receipt_authority, verify_attestation_manifest
from quant_research_observatory.data import ObservatoryData
from quant_research_signal_runtime.dividend_search_review import (
    frozen_active_comparison,
    registered_study_plan,
)


HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[1]
ROOT = REPORTS.parent
LANE = 'a_share_dividend_income'
OLD_ARCHIVE = Path('//FNOS/backtesting_archive')
OLD_DIR = REPORTS / 'spiral-full-reaudit-20261208'
PUBLICATION = pd.Timestamp('2021-07-30')
BLOCKS, BLOCK_LENGTH, RESAMPLES, SEED = 8, 20, 1000, 1964053


def load_helpers(name, path):
    spec = spec_from_file_location(name, REPORTS / path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FIRE = load_helpers('dividend_fire_helpers', 'fire-bias-audit-20261210/selection_audit.py')
AER = FIRE.AER


def read(path):
    return json.loads(path.read_bytes())


def checked(raw, ref):
    if len(raw) != ref['bytes'] or sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError(f"归档字节与引用不符 {ref['sha256']}")
    return raw


def archive_bytes(store, ref):
    path = store.object_path(ref['sha256'])
    if not path.is_file():
        path = store.resolve(ref['sha256'])
    return checked(path.read_bytes(), ref)


def current(scope, reader):
    prefix = reader.store.prefix
    with reader.store.connection() as con, con.cursor() as cur:
        cur.execute('SET TRANSACTION READ ONLY')
        cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        cur.execute(f"""SELECT h.record_key,h.revision,JSON_EXTRACT(r.body,'$.deliveries'),
                       JSON_EXTRACT(r.body,'$.service_supersessions')
                       FROM {prefix}head h JOIN {prefix}record r USING(kind,record_key,revision)
                       WHERE h.kind='research_session' AND h.record_key LIKE %s""", (LANE+'/%',))
        heads = {key: (rev, {x['item_id']: x for x in json.loads(raw or '[]') if x.get('item_id')},
                       json.loads(ptr or '{}')) for key, rev, raw, ptr in cur.fetchall()}
        cur.execute(f"""SELECT kind,record_key,revision FROM {prefix}head
                        WHERE (record_key LIKE %s OR kind IN ('prospective','commitment'))
                          AND (LOWER(record_key) REGEXP 'prospect|precommit|shadow|forward|live'
                            OR LOWER(kind) REGEXP 'prospect|commitment|shadow') ORDER BY kind,record_key""",
                    (LANE+'/%',))
        prospective_heads = cur.fetchall()
    for row in scope['comparisons']:
        rev, items, pointers = heads[row['record_key']]
        item = items[row['dividend_delivery_item_id']]
        if row['revision'] != rev or row['result_ref'] != item.get('result_ref'):
            raise ValueError(f"范围与当前中央交付不符 {row['comparison_id']}")
        pointer = pointers.get(item.get('comparison_id') or row['comparison_id'])
        if pointer and pointer.get('result_ref') != item['result_ref']:
            raise ValueError(f"当前服务指针与中央交付不符 {row['comparison_id']}")
    return {key: val[0] for key, val in heads.items()}, prospective_heads


def old_sources(reader):
    raw = (OLD_DIR / 'errata.json').read_bytes()
    current_proof = read(OLD_DIR / 'summary.json')
    provenance = current_proof['errata_registration']
    ref = {'sha256': provenance['object']['sha256'], 'bytes': provenance['object']['byte_size']}
    registered, rev = reader.store.get(provenance['kind'], provenance['key'])
    entries = json.loads(checked(raw, ref))['entries']
    if (rev != provenance['revision'] or registered['manifest'] != provenance['object']
            or len(entries) != registered['entries']
            or archive_bytes(reader.store, ref) != raw):
        raise ValueError('原勘误的 Git、中央记录或 CAS 不一致')
    return ({(x['item'], x['result_ref']['sha256']): x for x in entries if x.get('item') and x.get('result_ref')},
            current_proof['dividend']['rows'], provenance)


def identify(reader, row):
    original = AER.doc(reader, row['result_ref'])
    if (original['candidate'] != row['candidate_role']
            or original['study_id'] != row['dividend_study_id']
            or original['frozen_definition']['sha256'] != row['plan_hash']
            or original['service_run_id'] != row['dividend_service_run_id']):
        raise ValueError(f"候选、计划或回执身份与中央交付不符 {row['comparison_id']}")
    return original


def signed_batch(reader, original):
    path = Path(original['engineering_archive'])
    if path.is_relative_to(OLD_ARCHIVE):
        path = reader.store.archive_root / path.relative_to(OLD_ARCHIVE)
    store = CentralStore(prefix=original['engineering_prefix'], archive_root=path)
    stamp = original['operator_release_sha256']
    release_raw = store.resolve(stamp).read_bytes()
    if sha256(release_raw).hexdigest() != stamp:
        raise ValueError('签发 release 归档摘要不符')
    with ZipFile(BytesIO(release_raw)) as bundle:
        release = json.loads(bundle.read('release-manifest.json'))
        plan, execution = registered_study_plan(
            bundle, original['service_trial_id'], original['frozen_definition']['sha256'])
    definition = json.loads(archive_bytes(store, execution['definition_ref']))
    freeze = archive_bytes(store, execution['freeze_ref'])
    roles = [*definition['candidates'], 'base', *definition['controls']]
    if (definition['freeze_sha256'] != execution['freeze_ref']['sha256']
            or definition['study_id'] != plan['task_id'] or plan['accounts'] != matrix(roles)):
        raise ValueError('签发计划与冻结角色矩阵不符')
    replacement = plan['runner'] == 'historical'
    manifest = verify_attestation_manifest(
        AER.doc(reader, original['signed_envelope']), receipt_authority(release, store),
        environment=original['environment'], trial_id=plan['trial_id'], task_id=plan['task_id'], lane=LANE,
        definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'],
        expected_accounts=plan['accounts'], build_sha256=release['build_sha256'], run_id=original['service_run_id'],
        plan_sha256=canonical_hash(plan), audit_version='cash_orders_v1' if replacement else 'dividend_search_account_v1')
    artifact = manifest['artifact_ref']
    if artifact != original['ledger_evidence']:
        raise ValueError('签名账本清单与中央结果引用不符')
    files = json.loads(archive_bytes(store, artifact))['files']
    ref_decl = frozen_active_comparison(freeze, definition)
    active = original.get('active_reference')
    if bool(ref_decl) != bool(active) or (ref_decl and any(active.get(k) != v for k, v in ref_decl.items())):
        raise ValueError('历史主动参照与冻结声明不符')
    review = AER.doc(reader, original['verified_report'])
    if review['run_id'] != manifest['run_id'] or review['artifact_ref'] != artifact:
        raise ValueError('独立复盘与当前签发账本不符')
    proof = dict(service_run_id=manifest['run_id'], environment=manifest['environment'],
                 build_sha256=manifest['build_sha256'], artifact_ref=artifact,
                 definition_sha256=execution['definition_ref']['sha256'], freeze_ref=execution['freeze_ref'],
                 input_zip_sha256=execution['input_zip_sha256'], packet_sha256=execution['packet_sha256'],
                 attested_at=manifest.get('attested_at'), service_runner=plan['runner'])
    return dict(store=store, files=files, definition=definition, active=active, review=review, proof=proof,
                fee_clock=(plan['runner'], execution.get('opening_clock', 'legacy_v1' if not replacement else 'unknown')),
                accounts={(x['role'], x['cohort']): x for x in manifest['accounts'] if x['scenario'] == 'normal'},
                evaluation={(x['role'], x['cohort']): x for x in manifest['evaluation']['accounts']
                            if x['scenario'] == 'normal'})


def table(batch, role, cohort, name, columns=None):
    account = batch['accounts'][role, cohort]
    ref, = (r for r in account['evidence'] if r['path'].rsplit('/', 1)[-1] == name+'.parquet')
    path = ref['path']
    entry = batch['files'][path]
    if ref['sha256'] != entry['sha256'] or ref['bytes'] != entry['byte_size']:
        raise ValueError(f'签名账表与归档文件清单不一致 {path}')
    return pd.read_parquet(BytesIO(archive_bytes(batch['store'], ref)), columns=columns), ref


def nav_book(batch, role, row):
    cohort = row['dividend_cohort_key']
    evaluation = batch['evaluation'][role, cohort]
    review = batch['review']['accounts'][role]['normal'][cohort]
    if evaluation['status'] != 'verified' or review['status'] != 'verified':
        raise ValueError(review.get('reason') or evaluation.get('reason') or '当前账户未核验')
    capital = SCENARIOS['normal'][2]
    if capital != row['initial_cash'] or any(book['initial_cash'] != capital for book in (evaluation['metrics'], review)):
        raise ValueError('签名初始资本、复盘与比较格不一致')
    nav, nav_ref = table(batch, role, cohort, 'daily_equity',
                         ['trade_date', 'nav_cny', 'daily_return', 'withdrawal_cny'])
    cash, cash_ref = table(batch, role, cohort, 'accounting', ['trade_date', 'reported_nav', 'external_cashflow'])
    days = pd.DatetimeIndex(nav.pop('trade_date'))
    dates = days.strftime('%Y-%m-%d')
    if (not days.is_unique or not days.is_monotonic_increasing
            or not days.equals(pd.DatetimeIndex(cash.pop('trade_date')))
            or (dates[0], dates[-1]) != (review['start'], review['end'])
            or len(days) != review['sessions']):
        raise ValueError('签名净值、现金会话或逐格实际窗口不同')
    if (not np.isfinite(nav).all().all() or not np.isfinite(cash).all().all() or (nav.nav_cny <= 0).any()
            or nav.withdrawal_cny.ne(0).any() or cash.external_cashflow.ne(0).any()
            or not np.array_equal(nav.nav_cny, cash.reported_nav)
            or not np.allclose(nav.nav_cny/nav.nav_cny.shift(fill_value=capital)-1, nav.daily_return,
                               rtol=0, atol=1e-10)):
        raise ValueError('净值、已记录逐日收益与普通无出入金现金账不勾稽')
    total = float(nav.nav_cny.iloc[-1]/capital-1)
    if abs(total-review['total_return']) > 1e-10 or abs(total-evaluation['metrics']['total_return']) > 1e-10:
        raise ValueError('原始账累计净收益与签回及独立复盘不一致')
    line = pd.Series(nav.daily_return.to_numpy(), index=days)
    return dict(returns=line, total=total, proof=dict(role=role, nav_ref=nav_ref, accounting_ref=cash_ref,
                daily_return_sha256=FIRE.array_sha(line), nav_sha256=FIRE.array_sha(nav.nav_cny)))


def formation_book(batch, role, cohort):
    target, ref = table(batch, role, cohort, 'formation', ['role', 'formation_date', 'ts_code', 'target_weight'])
    target = target.loc[target['role'].eq(role)].drop(columns='role')
    target = target.sort_values(['formation_date', 'ts_code'], ignore_index=True)
    if target.empty or target.duplicated(['formation_date', 'ts_code']).any():
        raise ValueError(f'签名形成角色缺少唯一目标明细 {role}/{cohort}')
    return target, ref


def order_evidence(batch, role, cohort, dates):
    orders, ref = table(batch, role, cohort, 'orders',
                        ['formation', 'trade_date', 'fill_quantity', 'execution_price', 'raw_open_price'])
    prior = orders['formation'].lt(PUBLICATION)
    fill = orders.fill_quantity.ne(0) & orders.fill_quantity.notna()
    open_used = fill & orders.raw_open_price.gt(0) & orders.execution_price.gt(0)
    touched = orders['formation'].isin(pd.to_datetime(dates))
    return dict(orders_ref=ref, prepublication_order_formations=sorted(orders.loc[prior, 'formation']
                .dt.strftime('%Y-%m-%d').unique()), prepublication_fill_count=int((prior & fill).sum()),
                fills_on_probe_changed_dates=int((touched & fill).sum()),
                fills_using_recorded_open=int(open_used.sum()), opening_clock=batch['fee_clock'][1])


def basis(row):
    return dict(comparison_id=row['comparison_id'], result_sha256=row['result_ref']['sha256'],
                cohort=row['cohort'], central_revision=row['revision'], start=row['start'], end=row['end'],
                website_projection_status=row['status'])


def inspect_batch(rows, errata, originals):
    reader = ObservatoryData()
    first = identify(reader, rows[0])
    batch = signed_batch(reader, first)
    audit, comparisons, meta = {}, {}, {}
    base_role = batch['active']['batch_role'] if batch['active'] else 'base'
    base_name = batch['active']['role'] if batch['active'] else '510880.SH'
    base_id = batch['active']['reference_sha256'] if batch['active'] else base_name
    cases = {r['dividend_delivery_item_id']: identify(reader, r) for r in rows if r['cohort'] == 'continuous'}
    base_books = {}
    for row in rows:
        cid, role, cohort = row['comparison_id'], row['candidate_role'], row['dividend_cohort_key']
        original = cases[row['dividend_delivery_item_id']]
        stamp = row['result_ref']['sha256']
        if (original['signed_envelope'] != first['signed_envelope'] or original['ledger_evidence'] != first['ledger_evidence']
                or original.get('active_reference') != first.get('active_reference') or role not in batch['definition']['candidates']):
            raise ValueError(f'当前候选与同批签名冻结输入不符 {cid}')
        known = errata.get((row['dividend_delivery_item_id'], stamp))
        exact = originals.get(role)
        if exact and exact['result_ref']['sha256'] != stamp:
            exact = None
        probe = {k: exact[k] for k in ('U3_split_probe', 'U3_bank_label_probe', 'U3_membership_permutation')
                 if exact and exact.get(k)}
        changed = sorted({day for item in probe.values() for day in item['changed_formation_dates']})
        evidence = {**basis(row), **batch['proof'], 'signed_account_status': batch['evaluation'][role, cohort]['status'],
                    'formation_route': known.get('taxonomy_route') if known else None,
                    'historical_erratum_matches_current_result': bool(known and known['run_id'] == batch['proof']['service_run_id']),
                    'observed_target_change_dates': changed, 'target_probe': probe if cohort == 'continuous' else None}
        study_root = original['study_id'].removesuffix('-'+row['dividend_batch'])
        meta[row['dividend_delivery_item_id']] = dict(review_result=original['result'],
            freeze_path=f"reports/{study_root}/round-{row['dividend_batch']}/freeze.md",
            freeze_sha256=batch['proof']['freeze_ref']['sha256'],
            current_signoff_at=batch['proof']['attested_at'])
        formation = None
        try:
            formation, ref = formation_book(batch, role, cohort)
            evidence['formation_ref'] = ref
            evidence.update(order_evidence(batch, role, cohort, changed))
            evidence['sw2021_used_in_account_formation'] = bool(
                evidence['historical_erratum_matches_current_result'] and known['hard_lookahead_contaminated']
                and evidence['prepublication_order_formations'])
            evidence['legacy_open_on_recorded_fills'] = bool(
                evidence['historical_erratum_matches_current_result']
                and evidence['opening_clock'] == 'legacy_v1' and evidence['fills_using_recorded_open']
                and evidence['signed_account_status'] == 'verified')
        except (KeyError, ValueError, OSError) as exc:
            evidence['timing_read_error'] = str(exc)
        audit[cid] = evidence

        result = {**basis(row), **batch['proof'], 'signed_account_status': evidence['signed_account_status'],
                  'base_role': base_role, 'base_name': base_name, 'base_identity': base_id,
                  'version': known['category'] if known else 'current_unmatched',
                  'result_item_id': row['dividend_delivery_item_id']}
        try:
            candidate = nav_book(batch, role, row)
            if cohort not in base_books:
                base_books[cohort] = nav_book(batch, base_role, row)
            base = base_books[cohort]
            if not candidate['returns'].index.equals(base['returns'].index):
                raise ValueError('候选与冻结真 Base 的同窗日历不同')
            window = candidate['returns'].index.strftime('%Y-%m-%d')
            # The observatory puts fallback January/December dates on a blocked delivery.
            result['actual_window'] = [window[0], window[-1]]
            context = dict(cohort=cohort, scenario='normal', capital=SCENARIOS['normal'][2],
                           fee_multiple=SCENARIOS['normal'][0], delay=SCENARIOS['normal'][1],
                           runner=batch['fee_clock'][0], opening_clock=batch['fee_clock'][1],
                           base_identity=base_id, base_name=base_name,
                           base_returns_sha256=base['proof']['daily_return_sha256'],
                           base_nav_sha256=base['proof']['nav_sha256'], calendar_sha256=AER.digest(window.tolist()))
            result.update(account=candidate['proof'], base_account=base['proof'],
                          candidate_total_return=candidate['total'], base_total_return=base['total'],
                          excess_total_return=candidate['total']-base['total'])
            if formation is None:
                raise ValueError('缺少当前签名形成权重，行为家族不可核')
            comparisons[cid] = (result, context, candidate['returns'], base['returns'],
                                {'target': formation, 'kind': 'candidate',
                                 'proof': {'target_ref': {'sha256': AER.digest([ref['sha256'], role])}}})
        except (KeyError, ValueError, OSError) as exc:
            result['unavailable'] = str(exc)
            comparisons[cid] = (result, None, None, None, None)
    return audit, comparisons, meta, batch['definition']['controls']


def group_statistics(family, base):
    books = {data[0]['comparison_id']: data[4] for data in family}
    series = {data[0]['comparison_id']: data[2] for data in family}
    # The common clustering helper orders candidate IDs independently of the Sharpe ranking.
    clusters = FIRE.behavior_clusters(books, base.index)
    usable = {k for k, line in series.items() if (line-base).std(ddof=1) > 1e-15}
    reps = [next(k for k in members if k in usable) for members in clusters.values() if usable.intersection(members)]
    metrics = dict(pbo=None, spa_pvalue=None, expected_max_sharpe=None, cscv_folds=0,
                   effective_n=len(clusters), observed_columns=len(reps), n_is_lower_bound=True)
    if reps:
        matrix = pd.DataFrame({k: series[k] for k in reps})
        metrics.update({k: v for k, v in diag.c5_multiple_testing(
            matrix, reps[0], effective_n=len(clusters), benchmark_returns=base, blocks=BLOCKS,
            block_length=BLOCK_LENGTH, resamples=RESAMPLES, seed=SEED).items() if k not in ('dsr', 'behavior_clusters')})
        if len(reps) < 2:
            metrics.update(pbo=None, spa_pvalue=None, expected_max_sharpe=None, status='unverified')
    if metrics['pbo'] is None:
        metrics['pbo_unavailable'] = ('少于两个可估行为列' if len(reps) < 2 else '至少一个 CSCV 折内存在恒定列')
        if len(reps) > 1:
            metrics['pbo_sensitivity_fold_nonconstant'] = AER.stable_pbo_sensitivity(matrix, base)
    cluster_by_cid = {cid: rep for rep, members in clusters.items() for cid in members}
    for data in family:
        evidence, _, line, _, _ = data
        cid = evidence['comparison_id']
        evidence.update(behavior_cluster=cluster_by_cid[cid], dsr=AER.target_dsr(
            (line-base).to_numpy(), metrics['expected_max_sharpe']) if cid in usable else None)
    return metrics, clusters, reps


def group_rows(comparisons, rows, controls):
    pooled = defaultdict(list)
    for values in comparisons.values():
        proof, context, *_ = values
        if context is not None:
            pooled[AER.digest(context)].append(values)
    groups = []
    for gid, family in sorted(pooled.items()):
        _, context, _, base, _ = family[0]
        metrics, clusters, reps = group_statistics(family, base)
        entries = [data[0] for data in family]
        ids = [entry['comparison_id'] for entry in entries]
        universe = {rows[cid]['dividend_study_id'] for cid in ids}
        unavailable = [proof for proof, ctx, *_ in comparisons.values()
                       if ctx is None and rows[proof['comparison_id']]['dividend_study_id'] in universe
                       and proof['cohort'] == entries[0]['cohort']]
        for e in entries:
            e['group_id'] = gid
        counts = Counter('win' if e['excess_total_return'] > 1e-10 else
                         'loss' if e['excess_total_return'] < -1e-10 else 'tie' for e in entries)
        groups.append(dict(group_id=gid, context=context, window=entries[0]['actual_window'], sessions=len(base),
                           c5=metrics, count_by_outcome=dict(counts), entered_candidate_versions=len(ids),
                           current_formal_candidates=sum(e['version'] != 'earlier_signed_version' for e in entries),
                           early_signed_versions=sum(e['version'] == 'earlier_signed_version' for e in entries),
                           candidate_comparisons=ids, missing_candidate_comparisons=[e['comparison_id'] for e in unavailable],
                           excluded_controls={study: controls[study] for study in sorted(universe)},
                           behavior_clusters=clusters, representative_order=reps))
    return groups


D = 'reports/dividend-advantage-search-20261201/qualified.md'
V = 'reports/dividend-active-challenger-20261201/qualified.md'
Z = 'reports/dividend-frontier-20261202/results.md'
BASE_ADVANCES = {
    'DSD01': ('documented_retrospective_selection', 'D 批唯一通过 13 项的正式候选。历史财富更高的固定六槽对照升为下一轮主动基准。', D),
    'DSV01': ('documented_retrospective_selection', '通过 13 项并参与同批最终择优。按三项最弱改善余量排序列第二，研究基准由 DSV03 获选。', V),
    'DSV03': ('historical_rank_reuse', '读取同一历史窗口的两名达标者后，按预登记择优规则排名第一，随后升为 X/Y/Z 的历史主动基准。', V),
    'DSZ04': ('documented_retrospective_selection', 'X/Y/Z 15 项中唯一满足 DSV03 历史双路径之一，成为该轮选出的历史候选。', Z),
}
SOURCE_REUSE = {
    'DSK02': ('documented_retrospective_selection', 'K02 同窗签名结果被 Q 批用于选择互补父袖，冻结文件引用与 DSN02 的日收益相关系数及跌段表现。', 'round-q'),
    'DSN02': ('documented_retrospective_selection', 'DSN02 早期签名版本的同窗结果被 Q 批用于选择互补父袖，冻结文件引用相关系数及跌段表现。', 'round-q'),
    'DSM04': ('documented_retrospective_selection', 'R 批从已跑的 DSM04 继承行业趋势组合以补前序 Q 的历史机制缺口。', 'round-r'),
    'DSQ04': ('documented_retrospective_selection', 'T 批读取 Q04 历史三条主线均通过但仅胜三个年度的结果，并以其配比作后续风险预算研究。', 'round-t'),
    'DST01': ('documented_retrospective_selection', 'V 批冻结时引用 T01 的同窗五年胜出和 11.451% 回撤，作为后续组合互补证据。', 'round-v'),
    'DST02': ('documented_retrospective_selection', 'V 批冻结时引用 T02 的同窗三条主线与三个胜出年度，作为后续组合互补证据。', 'round-v'),
    'DSR01': ('documented_retrospective_selection', 'V 批冻结时按 R01 在既知 2021 年胜负与回撤选择行业趋势风险来源。', 'round-v'),
}
OBSERVED_SEASONALITY = {'DSH01', 'DSH03', 'DSH04'}


def history_fact(role):
    if role in BASE_ADVANCES:
        category, text, path = BASE_ADVANCES[role]
    elif role in SOURCE_REUSE:
        category, text, folder = SOURCE_REUSE[role]
        path = f'reports/dividend-active-challenger-20261201/{folder}/freeze.md'
    elif role in OBSERVED_SEASONALITY:
        category = 'documented_retrospective_input_choice'
        text = 'H 冻结卡记录作者已查看 510880 存档并知道其历年一月分配，本规则实际用该 ETF 的历史登记节律切换仓位。'
        path = 'reports/dividend-active-challenger-20261201/round-h/freeze.md'
    else:
        return None
    return dict(finding=category, detail=text, path=path, sha256=sha256((ROOT/path).read_bytes()).hexdigest())


def compile_rows(scope, rows, timing, selection, meta):
    by_strategy = defaultdict(list)
    for cid, row in rows.items():
        by_strategy[row['candidate_id']].append(cid)
    timing_rows, selection_rows = [], []
    for strategy in scope['strategies']:
        sid, role = strategy['id'], strategy['item_id']
        ids = by_strategy[sid]
        primary = strategy['selected_comparison_id']
        t = [timing[cid] for cid in ids]
        s = [selection[cid][0] for cid in ids]
        m = meta[rows[primary]['dividend_delivery_item_id']]
        covered = [e for e in t if e.get('sw2021_used_in_account_formation') or e.get('legacy_open_on_recorded_fills')]
        source_count = sum(e.get('sw2021_used_in_account_formation', False) for e in t)
        main = timing[primary]
        if main.get('sw2021_used_in_account_formation'):
            reason = '当前正式回执的形成及委托读回确认使用了 2021-07-30 发布前已回填的 SW2021 行业分类。'
            probe = main.get('target_probe') or {}
            if main['observed_target_change_dates']:
                reason += f" 原分类敏感性对照累计改变 {len(main['observed_target_change_dates'])} 个形成月。"
            elif probe:
                reason += ' 原敏感性对照未测出目标变化，来源依赖仍有冻结形成路径可核。'
            if main['signed_account_status'] != 'verified':
                reason += ' 连续收益格另因企业行动限制而不可用。'
            elif main.get('legacy_open_on_recorded_fills'):
                reason += ' 原开盘时钟另有同一开盘定量与成交的前视。'
            status, badge = 'unusable_hard_lookahead', '不可用 · 硬前视偏差'
        else:
            reason = '当前正式回执缺少可绑定的原前视勘误或实际形成证据。'
            status, badge = 'audit_limited', '证据有限 · 时点待核'
        timing_rows.append(dict(strategy_id=sid, status=status, badge=badge, reason=reason,
                                affected_comparisons=[e['comparison_id'] for e in covered], evidence=t,
                                taxonomy_affected_comparisons=source_count))
        main_selection = selection[primary][0]
        available = sum('group_id' in e for e in s)
        finding = history_fact(role)
        historical_ids = [primary] if finding else []
        if role == 'DSN02':
            # Q explicitly used the old-source results before the first R3 result became visible.
            historical_ids = [e['comparison_id'] for e in s if e['cohort'] == 'continuous'
                              and e['version'] == 'earlier_signed_version']
        reason = f'当前范围有 {available}/{len(s)} 格普通账可与原冻结研究基准配对。'
        if main_selection.get('group_id'):
            reason += f" 正式连续账相对真 Base 的累计净收益差为 {main_selection['excess_total_return']*100:+.2f} 个百分点。"
            if main_selection.get('dsr') is not None:
                reason += f" DSR={main_selection['dsr']:.4f}。"
        else:
            reason += ' 正式连续账不可用。'
        if finding:
            reason += ' '+finding['detail']
        reason += ' 在已查登记、冻结材料和历史报告中未找到独立前瞻确认。'
        gate = m['review_result']
        selection_rows.append(dict(strategy_id=sid, status='limited', badge='证据有限 · 历史选择',
                                   reason=reason, affected_comparisons=historical_ids,
                                   evidence=s, selection_finding=finding['finding'] if finding else 'no_direct_evidence',
                                   selection_evidence=finding, independent_prospective_confirmation=False,
                                   prospective_search_status='no_independent_confirmation_found_in_reviewed_records',
                                   documented_historical_qualification=dict(original_13_gate=gate.get('historical_gate_passed'),
                                       primary_joint_gate=gate.get('primary_joint_passed'),
                                       frontier_dual_path=(gate.get('research_gate') or {}).get('passed')),
                                   primary_diagnostic=main_selection['comparison_id'],
                                   freeze={k: m[k] for k in ('freeze_path', 'freeze_sha256', 'current_signoff_at')}))
    return timing_rows, selection_rows


def run(scope):
    reader = ObservatoryData()
    revisions, prospective = current(scope, reader)
    errata, originals, prior_proof = old_sources(reader)
    rows = {r['comparison_id']: r for r in scope['comparisons']}
    batches = defaultdict(list)
    for row in rows.values():
        batches[row['dividend_study_id']].append(row)
    timing, selection, metadata, controls = {}, {}, {}, {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {batch: pool.submit(inspect_batch, cells, errata, originals) for batch, cells in batches.items()}
        for batch, future in futures.items():
            t, s, m, controls[batch] = future.result()
            timing.update(t)
            selection.update(s)
            metadata.update(m)
    groups = group_rows(selection, rows, controls)
    t_rows, s_rows = compile_rows(scope, rows, timing, selection, metadata)
    common = dict(source_revision=scope['source_revision'], scope_sha256=sha256((HERE/'scope.json').read_bytes()).hexdigest(),
                  central_revisions=revisions, scope_comparisons=len(rows), covered_strategies=len(s_rows))
    timing_summary = dict(status=dict(Counter(r['status'] for r in t_rows)),
                          timing_read_errors=sum('timing_read_error' in e for e in timing.values()),
                          matching_historical_errata=sum(e['historical_erratum_matches_current_result'] for e in timing.values()),
                          sw2021_prepublication_account_cells=sum(e.get('sw2021_used_in_account_formation', False) for e in timing.values()),
                          observed_legacy_open_cells=sum(e.get('legacy_open_on_recorded_fills', False) for e in timing.values()),
                          formal_candidates_with_observed_probe_effect=sum(bool(timing[s['selected_comparison_id']]
                              ['observed_target_change_dates']) for s in scope['strategies']),
                          clock_corrections_in_current_results=sum(e['service_runner'] == 'historical' for e in timing.values()))
    selection_summary = dict(findings=dict(Counter(r['selection_finding'] for r in s_rows)),
                             paired_cells=sum(values[1] is not None for values in selection.values()),
                             verified_paired_annual_cells_projected_blocked=sum(
                                 values[1] is not None and values[0]['website_projection_status'] == 'blocked'
                                 and values[0]['cohort'] != 'continuous' for values in selection.values()),
                             unpaired_cells=sum(values[1] is None for values in selection.values()),
                             unpaired_formal_continuous=sum('unavailable' in selection[s['selected_comparison_id']][0]
                                                            for s in scope['strategies']),
                             formal_continuous_dsr=sum(selection[s['selected_comparison_id']][0].get('dsr') is not None
                                                       for s in scope['strategies']),
                             groups_with_pbo=sum(g['c5']['pbo'] is not None for g in groups),
                             groups_with_spa=sum(g['c5']['spa_pvalue'] is not None for g in groups),
                             independent_prospective_confirmations=0)
    return {
        'timing.json': dict(**common, rows=t_rows, summary=timing_summary, original_errata=prior_proof,
            sw2021_source=dict(source='stock_sw_industry_membership_history', published_on='2021-07-30'),
            opening_clock_evidence='reports/spiral-full-reaudit-20261208/paired-clock.json',
            evidence_limit='敏感性探针只说明已使用分类输入及可测目标差异。未取得 2021-07-30 前实际发布的旧申万一级表，未重算去前视收益。'),
        'selection.json': dict(**common, rows=s_rows, groups=groups, summary=selection_summary,
            prospective_central_head_matches=prospective,
            methods=dict(basis='签名日净值逐日配对到各冻结历史门的真实 Base，保留落后候选和 M/N 已签旧版本',
                groups='同 cohort、实际交易日历、资金、费率倍数、执行时钟和真实 Base 身份及净值',
                controls='直接、固定、反向及曾升格对照保留账户身份，未进入候选分母；Base 从其各组候选日收益扣除',
                behavior='组内形成权重逐日向前对齐，complete-link，相关性大于 0.98 或完全相同；已知行为数是下界',
                pbo=f'CSCV {BLOCKS} 个连续块及 70 个互补划分，按相对 Base 的日超额 Sharpe 排名',
                spa=f'项目 C5 同步居中学生化最大均值，环形 {BLOCK_LENGTH} 会话块，{RESAMPLES} 次，种子 {SEED}',
                dsr='逐候选超额日收益按组内行为代表 Sharpe 分布及偏度和峰度去膨胀',
                limitations='独立年度与连续账户窗口重叠。诊断描述历史选择不确定性，直接选型证据来自冻结文件与复盘。'))}


if __name__ == '__main__':
    scope = read(HERE/'scope.json')
    for filename, result in run(scope).items():
        (HERE/filename).write_bytes((json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode('utf-8'))
        print(filename, json.dumps(result['summary'], ensure_ascii=False))

