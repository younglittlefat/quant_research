"""Read-only lookahead-bias and audit-usability classification for the observatory.

Consumes the repository's frozen audit errata and full re-audit summaries without
modifying any research state, accounts, or historical qualifications.
"""
from __future__ import annotations

from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
SPIRAL_ERRATA_PATH = Path('reports/spiral-full-reaudit-20261208/errata.json')
SPIRAL_SUMMARY_PATH = Path('reports/spiral-full-reaudit-20261208/summary.json')
LIVE_AUDIT_ERRATA_PATH = Path('reports/live-deployed-strategies-audit-20261208/errata.json')
AER_AUDIT_PATH = Path('reports/aer-bias-audit-20261209/certificates.json')
FIRE_AUDIT_PATH = Path('reports/fire-bias-audit-20261210/certificates.json')
CERTIFICATE_PATHS = {'adaptive_etf_rotation': AER_AUDIT_PATH, 'bank_fire_cashflow': FIRE_AUDIT_PATH}

# Confirmed hindsight-patching lineage documented in:
# - reports/lookahead-audit-20261207/README.md
# - reports/trend-ts88-09-debiased-20261207/README.md
# - reports/spiral-full-reaudit-20261208/README.md
TREND_HINDSIGHT_LINEAGE = {
    'TS88-09': (4, '4层读账后定向补丁 (C6=4)：单点硬编码 159980→512400、豁免512400、针对2021-10能化见顶急涨减半、仅对两只工业期货乘0.95；撤去定向规则纯通用 Top-1 年化仅 5.17%，双压力均失守。'),
    'TS87-06': (3, '3层读账后定向补丁 (C6=3)：针对2021-10能化见顶增设仅作用于159980/159981的急涨减半规则，全期仅触发10次，且依赖事后幸存名册与硬编码配对。'),
    'TS86-02': (2, '2层读账后定向补丁 (C6=2)：继承 159980→512400 硬编码配对及 512400 保护豁免，并按历史深亏日选搭档，依赖事后幸存名册。'),
    'TS85-09': (2, '2层读账后定向补丁 (C6=2)：读完 R84 2025年日账后新增第9项，精准豁免 512400.SH 分仓保护（单标的贡献48.49%正盈利），且依赖事后幸存名册。'),
    'TS84-03': (1, '1层读账后定向补丁 (C6=1)：继承 159980→512400 单点硬编码配对并在事后固定幸存名册上针对2021–22回撤调优。'),
    'TS82-05': (1, '结构性事后硬编码 (C6=1)：单点硬编码 159980.SZ→512400.SH 替换，跳过其余产业链；512400 单标的贡献近半正盈利，依托事后幸存名册。'),
    'TS75-04': (0, '趋势 R74–R88 历史继承链节点，依托固定事后幸存名册 (Base20/Old95) 并在已暴露同窗多重搜索，A+C 点名不合格。'),
    'TS75-02': (0, '趋势 R75 降风险节点，机制归因极弱（去核心机制对照年化更高），且依托事后幸存名册与已暴露窗口，A+C 点名不合格。'),
    'TS74-04': (1, '趋势 R74 历史继承链起点，单标的盈利集中度 83.49%、单年 52.01%，依托事后幸存名册，等敞口父策略可解释。'),
}

TREND_U7_CALENDAR_DIVERGENT = {'TS66-02', 'TS67-03', 'TS74-03'}
DIVIDEND_SEASONAL_GAMING = {'DSH01', 'DSH03', 'DSH04', 'DSK02', 'DSV01', 'DSV03', 'DSZ04'}

HARD_STATUS_LABELS = {
    'contaminated_sw2021_taxonomy': ('申万2021行业分类回填前视 (U3)', '历史选股在 2019-12 至 2021-06 消费了 2021-07-30 才发布的申万 2021 版一级行业分类（煤炭/石油石化提前拆分），属于已进入真实选股与成交的硬性前视偏差。'),
    'opening_price_sizing_and_full_session_volume': ('开盘价定股与全日成交量前视 (A3/U5)', '历史账户使用执行日开盘价反算整手股数并在同价加滑点成交，且读取开盘时尚未生成的当日全日成交量作阻断检查。'),
    'historical_universe_current_master_status': ('历史回放使用当前证券主表 (U3/U4)', '历史截面按当前证券主表状态与 ST/退市标签过滤，排除了 2020-01-02 当日尚未退市的 199 只股票，存在硬性幸存者与主数据前视。'),
    'unpurged_forward_20_session_label_at_year_boundary': ('跨年20日未来标签泄漏 (U1/U2)', '年度滚动训练使用 shift(-20) 生成未来标签，跨年边界未剔除未到期标签，130个可比日中7日跨越交易阈值。'),
    'opening_full_session_bar_lookahead': ('开盘过滤读取全日高低价或成交量 (U5)', '开盘成交过滤消费了执行日收盘后才可见的全日高低价或全日成交量。'),
}

LIVE_AUDIT_NOTES = {
    'bank_income_v2_equal_weight': {
        'recommendation': 'FIX_OR_REPLACE',
        'severity': 'warning',
        'label': '建议修复或替换',
        'note': '2026-12-08 审计：获奖回测为六股 2022 起买入持有，实盘为两股月末再平衡，业绩口径不匹配。',
    },
    'bank_fire_i9a3_exdiv_reentry_margin_veto': {
        'recommendation': 'KEEP_WITH_MONITORING',
        'severity': 'caution',
        'label': '保留并监控',
        'note': '2026-12-08 审计：生产目标匹配，但旧回测存在开盘价定股与读全日量前视，且融资余额首发时刻未证。',
    },
    'adaptive_etf_rotation_top1': {
        'recommendation': 'FIX_OR_REPLACE',
        'severity': 'critical',
        'label': '建议修复或替换（含前视缺陷）',
        'note': '2026-12-08 审计：整段向量化回放存在跨年 20 日未来标签前视，旧账户用开盘价定股且读全日量，2020 单年占正利润 51.69%。',
    },
    'aer228_05_gold_bond': {
        'recommendation': 'FIX_OR_REPLACE',
        'severity': 'critical',
        'label': '建议修复或替换（含前视缺陷）',
        'note': '2026-12-08 审计：中央旧账使用开盘价定股并读全日成交量，历史优势低于噪声 SE 且缺严格 2× 成本格。',
    },
    't43_crossasset_opening': {
        'recommendation': 'KEEP_WITH_MONITORING',
        'severity': 'caution',
        'label': '保留并监控',
        'note': '2026-12-08 审计：生产已核实 09:30 首笔报价守卫，但固定七票存在黄金利润集中与降仓可解释特征。',
    },
    'equity_market_neutral_report_rc_emn42_b1_shadow': {
        'recommendation': 'SHADOW_ONLY',
        'severity': 'critical',
        'label': '仅保留影子（回放有前视）',
        'note': '2026-12-08 审计：历史回放用当前证券主表过滤 ST/退市股（排除 199 只未退市标的），禁止据此升实盘。',
    },
}

_TS_CODE_RE = re.compile(r'\bTS(\d+)-(\d+)\b', re.IGNORECASE)
_DS_CODE_RE = re.compile(r'\bDS([A-Z])(\d+)\b', re.IGNORECASE)


def _read_json_safe(path: Path):
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_bytes().decode('utf-8-sig'))
    except Exception:
        return None


@lru_cache(maxsize=4)
def load_audit_index(workspace_str: str):
    """Build an immutable lookup index from repository audit artifacts."""
    root = Path(workspace_str)
    errata_by_sha = {}
    errata_by_key = {}
    for rel in (SPIRAL_ERRATA_PATH, LIVE_AUDIT_ERRATA_PATH):
        doc = _read_json_safe(root / rel)
        if not isinstance(doc, dict):
            continue
        for entry in doc.get('entries') or []:
            if not entry.get('hard_lookahead_contaminated'):
                continue
            lane = entry.get('lane')
            enriched = {**entry, '_source_file': str(rel).replace('\\', '/')}
            sha = (entry.get('result_ref') or {}).get('sha256')
            if lane and sha:
                errata_by_sha[(lane, sha)] = enriched
            for key in (entry.get('item'), entry.get('role')):
                if lane and key:
                    errata_by_key.setdefault((lane, str(key)), enriched)
                    # Also index normalized role prefix (e.g. DSS01, AER228-05)
                    errata_by_key.setdefault((lane, str(key).upper()), enriched)

    trend_reaudit = {}
    summary = _read_json_safe(root / SPIRAL_SUMMARY_PATH)
    if isinstance(summary, dict):
        rows = (summary.get('trend') or {}).get('rows') or {}
        for code, row in rows.items():
            u6 = row.get('U6') or {}
            u7 = row.get('U7') or {}
            c2 = (row.get('flags') or {}).get('C2') or {}
            trend_reaudit[code.upper()] = {
                'round': row.get('round'),
                'u4': row.get('U4'),
                'u6_status': u6.get('status'),
                'literal_codes': list(u6.get('literal_codes_in_frozen_formula') or []),
                'u7_divergent': bool(u7.get('calendar_divergence')),
                'c2_high': bool(c2.get('high_concentration')),
                'top_asset_share': c2.get('top_asset_share'),
                'top_year_share': c2.get('top_year_share'),
            }
    return {
        'errata_by_sha': errata_by_sha,
        'errata_by_key': errata_by_key,
        'trend_reaudit': trend_reaudit,
        'certificates': {lane: (_read_json_safe(root / path) or {}).get('strategies', {})
                         for lane, path in CERTIFICATE_PATHS.items()},
    }


def comparison_digest(comparisons, *, withdrawn=()):
    """Bind an audit to the owned comparisons, including blocked deliveries."""
    bindings = sorted([
        row.get('record_key'), row.get('comparison_id'),
        row.get('status') == 'completed' and row.get('comparison_id') not in withdrawn,
        row.get('provider_id'), row.get('plan_hash'), (row.get('plan_ref') or {}).get('sha256'),
        (row.get('workload_ref') or {}).get('sha256'), row.get('candidate_role'), row.get('base_role'),
        # The frozen plan binds capital. Metric hydration may clear initial_cash
        # for a failed account, while the underlying delivery stays identical.
        row.get('start'), row.get('end'),
        (row.get('result_ref') or {}).get('sha256'),
        (row.get('economic_review_ref') or {}).get('sha256'),
    ] for row in comparisons)
    return hashlib.sha256(json.dumps(bindings, separators=(',', ':')).encode()).hexdigest()


# The frozen AER audit imports the original name when replayed from NAS.
aer_comparison_digest = comparison_digest


def _certificate_verdict(strategy, comparisons, certificates):
    row = certificates.get(strategy['id'])
    if row and comparisons and row['comparison_digest'] == comparison_digest(
            comparisons, withdrawn=row.get('withdrawn_comparisons', ())):
        return row['verdict'].copy()
    reason = '当前比较或结果版本尚未取得对应审计记录。'
    return dict(usable=None, status='audit_pending', severity='warning', badge='待审 · 当前版本',
                short_reason=reason, detail=reason, codes=[], evidence_report=None)


def _extract_codes(strategy, comparisons):
    texts = [
        str(strategy.get('item_id') or ''),
        str(strategy.get('name') or ''),
        str(strategy.get('id') or ''),
        *(str(a) for a in (strategy.get('aliases') or [])),
        *(str(c.get('item_id') or '') for c in comparisons),
    ]
    ts_codes = []
    ds_codes = []
    for text in texts:
        for m in _TS_CODE_RE.finditer(text):
            code = f'TS{int(m.group(1)):02d}-{int(m.group(2)):02d}'
            if code not in ts_codes:
                ts_codes.append(code)
        for m in _DS_CODE_RE.finditer(text):
            code = f'DS{m.group(1).upper()}{int(m.group(2)):02d}'
            if code not in ds_codes:
                ds_codes.append(code)
    return ts_codes, ds_codes


def classify_strategy(strategy, comparisons=(), *, workspace=None):
    """Return a structured lookahead-usability verdict for one deduplicated strategy."""
    root = str(Path(workspace or WORKSPACE_ROOT).resolve())
    index = load_audit_index(root)
    lane = strategy.get('lane')
    ts_codes, ds_codes = _extract_codes(strategy, comparisons)
    audit = None
    if lane in CERTIFICATE_PATHS and strategy.get('research_scope') == 'quant_research':
        owned = [c for c in comparisons if c.get('research_scope') == 'quant_research']
        audit = _certificate_verdict(strategy, owned, index['certificates'][lane])
        comparisons = owned
        if audit['status'] == 'unusable_hard_lookahead':
            return audit

    # 1. Hard lookahead errata match (SHA first, then exact item/role/alias).
    matched_erratum = None
    for row in comparisons:
        sha = (row.get('result_ref') or {}).get('sha256')
        if sha and (lane, sha) in index['errata_by_sha']:
            matched_erratum = index['errata_by_sha'][(lane, sha)]
            break
    if matched_erratum is None and audit is None:
        candidate_keys = [
            strategy.get('item_id'),
            strategy.get('id'),
            strategy.get('name'),
            *(strategy.get('aliases') or []),
            *ds_codes,
            *(c.get('item_id') for c in comparisons),
        ]
        for key in candidate_keys:
            if not key:
                continue
            for probe in (str(key), str(key).upper()):
                if (lane, probe) in index['errata_by_key']:
                    matched_erratum = index['errata_by_key'][(lane, probe)]
                    break
            if matched_erratum is not None:
                break

    if matched_erratum is not None:
        raw_status = matched_erratum.get('hard_lookahead_status') or 'hard_lookahead_contaminated'
        short_base, detail_base = HARD_STATUS_LABELS.get(
            raw_status,
            ('已确认硬性前视偏差', '该策略在官方防前视审计中被标记为硬性前视污染，历史回测不可用。'),
        )
        codes = [short_base]
        extra_parts = []
        months = matched_erratum.get('split_affected_months')
        fills = matched_erratum.get('fills_on_changed_targets')
        if isinstance(months, int) and months > 0:
            codes.append(f'{months}个月目标改变')
            extra_parts.append(f'行业合并对照中 {months} 个形成月目标发生变化')
        if isinstance(fills, int) and fills > 0:
            codes.append(f'{fills}笔成交受影响')
            extra_parts.append(f'原连续账户有 {fills} 笔真实成交落在变动标的上')
        if any(c in DIVIDEND_SEASONAL_GAMING for c in ds_codes):
            codes.append('事后先知/季节刷分红')
            extra_parts.append('另存在已知 510880 历年1月派息规则构造与除息价差抵销问题')
        short_reason = short_base + (f'（{"，".join(codes[1:3])}）' if len(codes) > 1 else '')
        detail = detail_base.rstrip('。') + (('；' + '，'.join(extra_parts)) if extra_parts else '') + '。'
        detail += ' 该策略回测结果不可用，禁止作为实盘点名或采用依据。'
        return {**(audit or {}),
            'usable': False,
            'status': 'unusable_hard_lookahead',
            'severity': 'critical',
            'badge': '不可用 · 硬前视偏差',
            'short_reason': short_reason,
            'detail': detail,
            'codes': codes,
            'evidence_report': matched_erratum.get('_source_file', str(SPIRAL_ERRATA_PATH).replace('\\', '/')),
        }

    # 2. Confirmed opening full-session bar lookahead in signed qualifications.
    for row in comparisons:
        qual = row.get('qualification') if isinstance(row.get('qualification'), dict) else {}
        limits = qual.get('limitations') if isinstance(qual.get('limitations'), dict) else {}
        finding = limits.get('opening_full_session_bar_lookahead')
        if isinstance(finding, dict) and finding.get('status') == 'confirmed':
            short_base, detail_base = HARD_STATUS_LABELS['opening_full_session_bar_lookahead']
            return {**(audit or {}),
                'usable': False,
                'status': 'unusable_hard_lookahead',
                'severity': 'critical',
                'badge': '不可用 · 硬前视偏差',
                'short_reason': short_base,
                'detail': detail_base + ' 该未修复历史版本的开盘回测结果不可用，须使用已修复开盘时钟版本重测。',
                'codes': ['U5:开盘全日量价前视'],
                'evidence_report': 'docs/research-framework/anti-lookahead-governance-requirements.md',
            }

    if audit is not None:
        return audit

    # 3. Trend R63-R88 spiral audit (hindsight patching + fixed survivor universe + exposed window)
    if lane == 'trend_following' and ts_codes:
        primary_ts = ts_codes[0]
        m = _TS_CODE_RE.match(primary_ts)
        round_num = int(m.group(1)) if m else None

        # 3a. Debiased dynamic ETF spiral R89+ (verified lookahead-free)
        if round_num is not None and round_num >= 89:
            formed_auth = any(
                isinstance(r.get('qualification'), dict) and r['qualification'].get('formation_authenticated') is True
                for r in comparisons
            )
            return {
                'usable': True,
                'status': 'verified_debiased',
                'severity': 'clean',
                'badge': '无前视认证 · 动态全市场',
                'short_reason': f'R{round_num} 无幸存动态1,878只ETF · U6/U7盲测通过' + (' · 形成认证' if formed_auth else ''),
                'detail': (
                    f'R{round_num} 去偏动态 ETF 螺旋研究（方案 C）：使用 Tushare 全市场 1,878 只场内 ETF（含 131 只历史已退市/清盘基金）'
                    '按形成日机械构建动态资产池，通过 U1–U15 截断/扰动、U6 证券代码双射盲测、U7 日历平移盲测及 C6=0 零定向补丁门禁，'
                    '并附 2015–2019 跨周期独立早段验证。收益数据无前视偏差，可真实参考（是否适合实盘仍需核对收益/风险/成本表现）。'
                ),
                'codes': ['无前视认证', '1,878只含退市ETF', 'U6/U7通过', 'C6=0'],
                'evidence_report': 'docs/research-framework/trend-debiased-aggressive-30-spiral-20261208.md',
            }

        # 3b. Trend R63-R88 audited spiral (unusable due to hindsight patching / survivor bias / exposed window)
        if round_num is not None and 63 <= round_num <= 88:
            audit_row = index['trend_reaudit'].get(primary_ts) or {}
            literal_codes = audit_row.get('literal_codes') or []
            u7_div = bool(audit_row.get('u7_divergent')) or primary_ts in TREND_U7_CALENDAR_DIVERGENT
            c2_high = bool(audit_row.get('c2_high'))

            if primary_ts in TREND_HINDSIGHT_LINEAGE or literal_codes or u7_div:
                codes = []
                if primary_ts in TREND_HINDSIGHT_LINEAGE:
                    depth, note = TREND_HINDSIGHT_LINEAGE[primary_ts]
                    if depth > 0:
                        codes.append(f'C6={depth}定向补丁')
                    codes.append('事后先知补丁链')
                else:
                    note = ''
                if literal_codes:
                    codes.append(f'U6明写代码({",".join(literal_codes[:2])})')
                if u7_div:
                    codes.append('U7日历平移变异')
                codes.append('U4幸存名册')
                if c2_high:
                    codes.append('C2利润高度集中')
                short_reason = (
                    f'{codes[0]} + 固定幸存名册(U4/U6) · R63–R88已暴露螺旋'
                    if codes else '定向补丁与事后幸存名册前视'
                )
                detail = (
                    note or f'{primary_ts} 属于 R63–R88 历史螺旋候选，触发 {"、".join(codes)}。'
                )
                if literal_codes and '硬编码' not in detail:
                    detail += f' 冻结公式明写具名代码：{", ".join(literal_codes)}。'
                if u7_div:
                    detail += ' 日历平移 137 天盲测 (U7) 发生目标变化。'
                detail += ' 2026-12-08 全量复核确认 A+C 点名合格数为 0（N≥253，CSCV PBO 58.57%），策略不可用。'
                return {
                    'usable': False,
                    'status': 'unusable_hindsight_patching',
                    'severity': 'critical',
                    'badge': '不可用 · 靶向补丁前视',
                    'short_reason': short_reason,
                    'detail': detail,
                    'codes': codes,
                    'evidence_report': 'reports/lookahead-audit-20261207/README.md',
                }

            codes = ['U4幸存名册(Base20/Old95)', 'U6拒绝匿名', 'N≥253暴露窗(PBO 58.6%)']
            if c2_high:
                codes.append('C2单标/单年集中')
            return {
                'usable': False,
                'status': 'unusable_survivor_exposed',
                'severity': 'high',
                'badge': '不可用 · 幸存/暴露偏差',
                'short_reason': f'R{round_num} 固定事后幸存名册(U4/U6) · 同窗多重搜索(PBO 58.6%) · 点名0合格',
                'detail': (
                    f'{primary_ts} 属于 2026-12-08 全量复核覆盖的趋势 R63–R88 螺旋候选：依托事后留存的固定 ETF 名册（缺少退市/清盘基金，'
                    'U4=universe_coverage_unknown，U6 拒绝匿名代码），且处于同一 2020–2026 已暴露窗口的大规模自适应搜索中'
                    '（有效分母下界 N≥253，全组 CSCV PBO 58.57%，全 139 项 A+C 点名合格数为 0）。历史收益不可外推，策略不可用。'
                ),
                'codes': codes,
                'evidence_report': 'reports/spiral-full-reaudit-20261208/README.md',
            }

    # 4. Formed-service authenticated strategies on any lane
    if any(isinstance(r.get('qualification'), dict) and r['qualification'].get('formation_authenticated') is True
           for r in comparisons):
        return {
            'usable': True,
            'status': 'verified_debiased',
            'severity': 'clean',
            'badge': '无前视认证',
            'short_reason': '服务形成认证通过 · 无已确认前视偏差',
            'detail': '已通过独立服务形成认证 (formation_authenticated=true)，未命中前视勘误记录。',
            'codes': ['形成认证通过'],
            'evidence_report': 'docs/research-framework/anti-lookahead-governance-requirements.md',
        }

    return {
        'usable': True,
        'status': 'unchecked',
        'severity': 'none',
        'badge': '',
        'short_reason': '',
        'detail': '',
        'codes': [],
        'evidence_report': None,
    }


def extract_round_label(strategy, comparisons=()):
    """Extract human-readable round/batch tag (e.g. 'R93', 'Z批', 'A-R1') when present."""
    ts_codes, ds_codes = _extract_codes(strategy, comparisons)
    if ts_codes:
        m = _TS_CODE_RE.match(ts_codes[0])
        if m:
            return f'R{int(m.group(1))}', int(m.group(1))
    if ds_codes:
        batch = strategy.get('dividend_batch')
        if batch:
            return f'{str(batch).upper()} 批', None
        m = _DS_CODE_RE.match(ds_codes[0])
        if m:
            return f'{m.group(1).upper()} 批', None
    for row in comparisons:
        rn = row.get('round_number')
        if isinstance(rn, int) and rn > 0:
            return f'R{rn}', rn
    return None, None


def annotate_snapshot(snapshot, *, workspace=None):
    """Attach lookahead verdicts and spiral summaries onto a snapshot in place."""
    by_strategy = {}
    for row in snapshot.get('comparisons', []):
        by_strategy.setdefault((row['lane'], row['candidate_id']), []).append(row)

    for item in snapshot.get('strategies', []):
        comps = by_strategy.get((item['lane'], item['id']), [])
        verdict = classify_strategy(item, comps, workspace=workspace)
        round_label, round_num = extract_round_label(item, comps)
        item['lookahead'] = verdict
        item['round_label'] = round_label
        item['round_number'] = round_num

    # Compute per-lane and global lookahead statistics
    def count_stats(items):
        unusable = sum(1 for s in items if (s.get('lookahead') or {}).get('usable') is False)
        limited = sum(1 for s in items if (s.get('lookahead') or {}).get('usable', True) is None)
        hard = sum(1 for s in items if (s.get('lookahead') or {}).get('status') == 'unusable_hard_lookahead')
        hindsight = sum(1 for s in items if (s.get('lookahead') or {}).get('status') == 'unusable_hindsight_patching')
        survivor = sum(1 for s in items if (s.get('lookahead') or {}).get('status') == 'unusable_survivor_exposed')
        debiased = sum(1 for s in items if (s.get('lookahead') or {}).get('status') == 'verified_debiased')
        return {
            'total': len(items),
            'unusable': unusable,
            'usable': len(items) - unusable - limited,
            'limited_or_pending': limited,
            'hard_lookahead': hard,
            'hindsight_patching': hindsight,
            'survivor_exposed': survivor,
            'verified_debiased': debiased,
        }

    for lane in snapshot.get('lanes', []):
        lane_items = [s for s in snapshot.get('strategies', []) if s['lane'] == lane['id']]
        lstats = count_stats(lane_items)
        lane['lookahead_stats'] = lstats
        lane['stats']['unusable_lookahead'] = lstats['unusable']
        lane['stats']['verified_debiased'] = lstats['verified_debiased']

    overall = count_stats(snapshot.get('strategies', []))
    snapshot['lookahead_stats'] = overall
    if isinstance(snapshot.get('stats'), dict):
        snapshot['stats']['unusable_lookahead'] = overall['unusable']
        snapshot['stats']['verified_debiased'] = overall['verified_debiased']

    # Build recent spiral round digest for overview visibility
    spiral_round_notes = {
        93: '日频40日低点通道退出、3×20全正、二次曲率、Omega 与低相关双席（正交机制摸底）',
        92: '跳近月长动量、全池OLS截距、200日高点邻近度（早段+7.82%新高）与换席优势',
        91: '强中长期入场+成交额续留（5.88×换手）、广度开关与波动清仓对照',
        90: '低换手预算（6–15×）：成交额续留、三段最弱领涨、120日新高突破与负日承接',
        89: '首轮全市场动态1,878只ETF（含131退市）高换手基线验证，证实摩擦吞噬毛利',
    }
    spiral_rounds = []
    trend_items = [s for s in snapshot.get('strategies', []) if s['lane'] == 'trend_following']
    for rn in (93, 92, 91, 90, 89):
        group = [s for s in trend_items if s.get('round_number') == rn]
        if not group:
            continue
        scored = [s for s in group if isinstance((s.get('metrics') or {}).get('annual_return'), (int, float))]
        best = max(scored, key=lambda s: s['metrics']['annual_return']) if scored else None
        spiral_rounds.append({
            'id': f'trend-R{rn}',
            'lane': 'trend_following',
            'lane_name': '趋势跟随',
            'label': f'趋势 R{rn} · 无前视动态 ETF',
            'query': f'TS{rn}-',
            'count': len(group),
            'with_metrics': len(scored),
            'usable': True,
            'status': 'verified_debiased',
            'badge': '无前视认证',
            'window': '2020-01-02 → 2026-12-07',
            'metric_basis': '252会话年化',
            'best_item': best.get('item_id') if best else None,
            'best_annual_return': best['metrics']['annual_return'] if best else None,
            'best_max_drawdown': best['metrics']['max_drawdown'] if best else None,
            'note': spiral_round_notes.get(rn, '1,878只含退市动态ETF · U6/U7盲测通过'),
        })

    r63_88 = [s for s in trend_items if isinstance(s.get('round_number'), int) and 63 <= s['round_number'] <= 88]
    if r63_88:
        scored = [s for s in r63_88 if isinstance((s.get('metrics') or {}).get('annual_return'), (int, float))]
        best = max(scored, key=lambda s: s['metrics']['annual_return']) if scored else None
        spiral_rounds.append({
            'id': 'trend-R63-R88',
            'lane': 'trend_following',
            'lane_name': '趋势跟随',
            'label': '趋势 R63–R88 · 历史螺旋（已审计作废）',
            'query': 'TS88-',
            'count': len(r63_88),
            'with_metrics': len(scored),
            'usable': False,
            'status': 'unusable_hindsight_patching',
            'badge': '不可用 · 靶向补丁/幸存偏差',
            'window': '2020-01-02 → 2026-12-02',
            'metric_basis': '252会话年化',
            'best_item': best.get('item_id') if best else None,
            'best_annual_return': best['metrics']['annual_return'] if best else None,
            'best_max_drawdown': best['metrics']['max_drawdown'] if best else None,
            'note': '事后幸存名册 (Base20/Old95) + 四级读账后定向补丁 (C6=4) + PBO 58.6%，A+C 点名 0 合格',
        })

    div_items = [s for s in snapshot.get('strategies', []) if s['lane'] == 'a_share_dividend_income']
    if div_items:
        scored = [s for s in div_items if isinstance((s.get('metrics') or {}).get('annual_return'), (int, float))]
        best = max(scored, key=lambda s: s['metrics']['annual_return']) if scored else None
        spiral_rounds.append({
            'id': 'dividend-A-Z',
            'lane': 'a_share_dividend_income',
            'lane_name': 'A 股现金分红',
            'label': '红利 A–Z 批 · 历史螺旋（已审计作废）',
            'query': 'DSZ',
            'count': len(div_items),
            'with_metrics': len(scored),
            'usable': False,
            'status': 'unusable_hard_lookahead',
            'badge': '不可用 · SW2021硬前视',
            'window': '2020-01-02 → 2026-11-30',
            'metric_basis': '252会话年化',
            'best_item': best.get('item_id') if best else None,
            'best_annual_return': best['metrics']['annual_return'] if best else None,
            'best_max_drawdown': best['metrics']['max_drawdown'] if best else None,
            'note': '115 项全量消费申万 2021 回填分类 (U3)，60 项改变选股目标，7 项公司行动未决，A+C 0 合格',
        })

    snapshot['recent_spirals'] = spiral_rounds
    return snapshot
