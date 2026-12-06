"""Prepare a collected trend study for economic review and closeout.

The notes are the researcher's interpretation and decision. This operator
helper reads already collected accounts through the existing
reviewer. The existing publish/resume path registers the funded reviews and closes
the task after the researcher inspects these files.

Notes JSON: {"TSxx-01": {"interpretation": "...", "decision": "..."}, ...}.
"""

import argparse
import json
from pathlib import Path
import re
import time

from ops.backtest_service import publish_trend_round as publication
from ops.backtest_service.verify_trend_drawdown import verify_goals
from quant_research.adapters.storage import read_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference


WORKSPACE = Path(__file__).resolve().parents[2]
COHORTS = publication.COHORT_ORDER


def _need(condition, reason):
    if not condition:
        raise ValueError('trend_drawdown_report_' + reason)


def _pct(value):
    return f'{100 * value:.2f}%'


def _money(value):
    return f'{value:,.2f} 元'


def _sharpe(value):
    return '—' if value is None else f'{value:.3f}'


def _notes(notes, items):
    _need(set(notes) == set(items), 'notes_inventory_differs')
    for item, row in notes.items():
        _need(isinstance(row, dict) and set(row) == {'interpretation', 'decision'} and
              all(isinstance(value, str) and value.strip() for value in row.values()),
              'notes_incomplete:' + item)


def _native(review, item):
    role = review['candidates'][item]['candidate_role']
    return review['cohorts']['continuous']['roles'][role + '/normal']


def _goals(definition, review):
    criteria = definition['criteria']
    if not publication._is_absolute_offensive(criteria):
        return verify_goals(review)
    publication.validate_absolute_offensive_opponent(definition)
    opponent = criteria['research_opponent']
    _need(review['research_opponent'] == opponent and set(review['cohorts']) == set(COHORTS),
          'absolute_offensive_scope_differs')
    checks = {}
    for item, role in definition['candidates'].items():
        annual = {cohort: {'candidate': review['cohorts'][cohort]['roles'][role + '/normal']['metrics_252']}
                  for cohort in COHORTS[1:]}
        result = publication._study_routes(criteria, _native(review, item)['metrics_252'], {}, {}, annual=annual)
        candidate = review['candidates'][item]
        _need(result == candidate['stop_routes'] and annual.keys() == candidate['independent_annual'].keys() and
              all(row['candidate'] == candidate['independent_annual'][cohort]['candidate']
                  for cohort, row in annual.items()), 'absolute_offensive_projection_differs:' + item)
        checks[item] = result['absolute_offensive_four_thresholds']
    return {'schema': 'trend_absolute_offensive_goal_check_v1', 'opponent': opponent,
            'criteria': criteria, 'candidates': checks}


def build_analyses(task, definition, review, goals, notes, audit=None):
    """Use actual central comparison IDs; never infer hashes from an item name."""
    items = definition['candidates']
    _notes(notes, items)
    _need(set(goals['candidates']) == set(items) == set(review['candidates']), 'candidate_inventory_differs')
    comparisons = [row for row in task['comparisons'] if row.get('kind') == 'campaign']
    _need(len(comparisons) == len(items) * len(COHORTS), 'comparison_count_differs')
    absolute_offensive = goals.get('schema') == 'trend_absolute_offensive_goal_check_v1'
    output = {}
    seen_cells = set()
    for row in comparisons:
        item = row['item_id']
        cohort = Path(row['account_root']).parent.name
        _need(item in items and cohort in COHORTS and row['comparison_id'] not in output and
              (item, cohort) not in seen_cells,
              'comparison_identity_differs')
        seen_cells.add((item, cohort))
        candidate = review['candidates'][item]
        role = candidate['candidate_role']
        _need(role == items[item], 'candidate_role_differs')
        normal = review['cohorts'][cohort]['roles'][role + '/normal']
        metrics = normal['metrics_252']
        period = normal['account_summary']['periods']['full_cohort']
        trend = normal['signed_trend_attribution']
        costs = period['native_order_totals']
        controls = list(definition['controls'][item])
        if absolute_offensive:
            controls += ['family_mix', 't43']
        controlled = review['cohorts'][cohort]['comparisons'][item]
        control_lines = []
        for peer in controls:
            for scenario in ('normal', 'cost', 'delay'):
                result = controlled[peer + '/' + scenario]
                control_lines.append(f'{peer}/{scenario}: 净年化差 {_pct(result["annual_return_gap"])}，'
                                     f'回撤差 {100 * result["drawdown_increment"]:+.2f} 个百分点')
        full = goals['candidates'][item]
        checked = ', '.join(f'{name}={value}' for name, value in full['checks'].items())
        pnl = sorted(period['asset_pnl_cny'].items(), key=lambda entry: -abs(entry[1]))
        leaders = '；'.join(f'{code} {_money(value)}' for code, value in pnl[:4])
        regimes = trend['pnl_by_regime_cny']
        regimes_text = '；'.join(f'{name} {_money(value)}' for name, value in sorted(regimes.items()))
        qualification = review['cohorts'][cohort]['signed_qualification']
        _need(qualification['production_adoption_certified'] is False and
              qualification['live_opening_tradability_certified'] is False,
              'certification_status_differs')
        funded_risk = ''
        account_label = '签名实账'
        history_scope = '历史窗口已暴露；工程签名不构成实盘采用资格。'
        fee_label = '显性费用'
        control_label = '同周期、同资金的直接对照：'
        if absolute_offensive:
            account_label = '已核对的回测账表'
            history_scope = '本轮使用已暴露历史窗口。'
            fee_label = '从现金扣除的佣金'
            calendar = normal['calendar_annualization_sensitivity']['annual_return']
            funded_risk = (f'累计净收益 {_pct(metrics["total_return"])}，'
                           f'自然日复利折算年化 {_pct(calendar)}。')
            control_label = '同周期、同资金对照含研究对手、直接控制、原部署基准 family_mix 及并行实盘参照 T43。'
        analysis = {
            'classification': definition['classifications'][item],
            'hypothesis': definition['experiments'][role]['hypothesis'],
            'pnl_drivers': (f'{account_label} {cohort}，标的净贡献：{leaders}。固定趋势盈亏：{regimes_text}。'
                            f'研究者解释：{notes[item]["interpretation"].strip()}'),
            'risk_and_regimes': (f'普通账户净年化 {_pct(metrics["annual_return"])}，最大回撤 '
                                 f'{_pct(abs(metrics["max_drawdown"]))}，夏普 {metrics["sharpe"]}。{funded_risk}'
                                 f'固定趋势上行贡献 {_money(trend["trend_income_cny"])}。' + history_scope),
            'cost_and_exposure': (f'独立现金起账 100,000 元，{metrics["sessions"]} 个会话，'
                                  f'平均实际投资比例 {_pct(period["mean_invested_weight"])}，'
                                  f'{period["filled_orders"]} 笔成交；{fee_label} {_money(costs["cost"])}，'
                                  f'成交价内含滑点 {_money(costs["slippage_cost"])}。'
                                  f'双滑点净年化 {_pct(review["cohorts"][cohort]["roles"][role+"/cost"]["metrics_252"]["annual_return"])}，'
                                  f'延一日 {_pct(review["cohorts"][cohort]["roles"][role+"/delay"]["metrics_252"]["annual_return"])}。'),
            'controls_and_qualification': (control_label + '；'.join(control_lines) +
                                           f'。四门槛复核：{checked}。本轮比较属于历史探索；'
                                           '首笔开盘时点、盘口深度及未来样本仍待独立证明。'),
            'decision': notes[item]['decision'].strip(),
        }
        _need(all(isinstance(value, str) and value.strip() for value in analysis.values()),
              'analysis_incomplete')
        output[row['comparison_id']] = analysis
    _need(len(output) == len(items) * len(COHORTS), 'analysis_inventory_differs')
    return output


def render_report(task_id, definition, review, goals, notes, *, audit=None, price=None):
    items = definition['candidates']
    absolute_offensive = goals.get('schema') == 'trend_absolute_offensive_goal_check_v1'
    title = '趋势进攻策略回测' if absolute_offensive else '趋势回撤研究'
    count = len(items) * len(COHORTS)
    lines = [f'# {title} · {task_id}', '']
    if absolute_offensive:
        lines += [f'本报告依据工程服务回执和原始账表复核了 {count} 份比较。所有历史窗口在研究前已暴露。'
                  '四项门槛用于判断本轮历史研究是否达标。开盘成交能力及未来样本仍待核验。', '']
    else:
        lines += [f'本报告读取独立工程服务签名账户及已收集的 {count} 份比较。所有历史窗口在研究前已暴露。'
                  '数值达标仅为历史探索结论，实盘采用、开盘可交易性和未来样本资格仍需另行证明。', '']
    lines += ['## 四项冻结门槛', '']
    if absolute_offensive:
        lines += [f'研究对手为 {goals["opponent"]["item_id"]}。两项净年化均须达到 30%，'
                  '连续最大回撤幅度至多 30%，连续日收益夏普至少 1.12。判定采用未舍入值。', '']
    lines += ['| 候选 | 连续净年化 | 独立年度会话加权 | 最大回撤 | 夏普 | 四项全过 |',
              '| --- | ---: | ---: | ---: | ---: | --- |']
    for item in sorted(items):
        g = goals['candidates'][item]
        d = g['diagnostics']
        lines.append(f'| {item} | {_pct(d["continuous_annual_return"])} | '
                     f'{_pct(d["session_weighted_independent_annual_return"])} | '
                     f'{_pct(d["continuous_max_drawdown_magnitude"])} | '
                     f'{_sharpe(d["continuous_sharpe"])} | {"是" if g["passed"] else "否"} |')
    lines += ['', '## 分项实账与解释', '']
    for item in sorted(items):
        candidate = review['candidates'][item]
        role = candidate['candidate_role']
        native = _native(review, item)
        period = native['account_summary']['periods']['full_cohort']
        trend = native['signed_trend_attribution']
        episode = candidate['continuous_drawdown_episode']
        second = candidate.get('continuous_second_drawdown_episode', {'status': 'unavailable'})
        yearly = candidate['independent_annual']
        lines += [f'### {item} · {definition["experiments"][role]["mechanism"]}', '',
                  definition['experiments'][role]['hypothesis'], '',
                  f'连续账户最大回撤：{_pct(episode["max_drawdown_magnitude"])}，'
                  f'峰值 {episode.get("peak_close")}，谷值 {episode.get("trough_close")}，'
                  f'恢复 {episode.get("recovery_close")}。第二深回撤：' +
                  (_pct(second['max_drawdown_magnitude']) + f'（{second.get("peak_close")} 至 {second.get("trough_close")}）'
                   if second.get('status') != 'unavailable' else '无第二个独立高水位回撤周期') + '。', '',
                  ]
        if absolute_offensive:
            metrics = native['metrics_252']
            calendar = native['calendar_annualization_sensitivity']['annual_return']
            lines += [f'连续账户累计净收益 {_pct(metrics["total_return"])}，'
                      f'期末净值 {_money(period["native_account_end_balances"]["reported_nav"])}，'
                      f'按自然日复利折算年化 {_pct(calendar)}。', '',
                      '| 独立起始年 | 会话 | 净收益 | 净年化 | 自然日折算年化 | 最大回撤 | 夏普 |',
                      '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
        else:
            lines += ['| 独立起始年 | 会话 | 净年化 | 最大回撤 | 夏普 |',
                      '| --- | ---: | ---: | ---: | ---: |']
        for cohort in COHORTS[1:]:
            m = yearly[cohort]['candidate']
            cells = [_pct(m['annual_return'])]
            if absolute_offensive:
                annual_native = review['cohorts'][cohort]['roles'][role + '/normal']
                cells = [_pct(m['total_return']), *cells,
                         _pct(annual_native['calendar_annualization_sensitivity']['annual_return'])]
            lines.append(f'| {cohort[-4:]} | {m["sessions"]} | ' + ' | '.join(cells) + ' | '
                         f'{_pct(abs(m["max_drawdown"]))} | {_sharpe(m["sharpe"])} |')
        leaders = sorted(period['asset_pnl_cny'].items(), key=lambda entry: -abs(entry[1]))[:5]
        lines += ['', '真实标的净盈亏主要项：' + '；'.join(f'{code} {_money(value)}' for code, value in leaders) + '。',
                  f'固定上行趋势盈亏 {_money(trend["trend_income_cny"])}；'
                  f'成交 {period["filled_orders"]} 笔，显性费用 {_money(period["native_order_totals"]["cost"])}，'
                  f'价内滑点 {_money(period["native_order_totals"]["slippage_cost"])}。',
                  '直接对照：' + '；'.join(
                      f'{peer} 净年化差 {_pct(review["cohorts"]["continuous"]["comparisons"][item][peer+"/normal"]["annual_return_gap"])}'
                      for peer in definition['controls'][item]) + '。',
                  ]
        if absolute_offensive:
            control = review['cohorts']['continuous']
            lines += ['', f'| 连续资金情景 | 候选净年化 | {goals["opponent"]["item_id"]} 净年化 | '
                      'family_mix 净年化 | T43 净年化 |',
                      '| --- | ---: | ---: | ---: | ---: |']
            for scenario, label in (('normal', '普通'), ('cost', '双滑点'), ('delay', '延迟一日')):
                peers = [role, goals['opponent']['role'], 'family_mix', 't43']
                values = [_pct(control['roles'][peer + '/' + scenario]['metrics_252']['annual_return'])
                          for peer in peers]
                lines.append(f'| {label} | ' + ' | '.join(values) + ' |')
            lines.append('')
        lines += ['研究者解释：' + notes[item]['interpretation'].strip(),
                  '研究者决定：' + notes[item]['decision'].strip(), '']
    lines += ['## 对照与证据', '']
    if absolute_offensive:
        lines += ['对照账户包括合同部署基准 `family_mix`（实盘 `trend_current_default_family_mix`）、'
                  '并行实盘参照 T43 开盘版（`t43_crossasset_opening`）、TREND58、被动组合及现金。', '',
                  '从 2020 年首个交易日起，候选与对应实盘策略以相同本金、日期、费用和滑点对比普通连续账户。'
                  '累计净收益严格更高且最大回撤幅度相等或更小，即列入可点名名单。切换由用户点名。 '
                  '[实盘点名规则](../../docs/research-framework/live-strategy-nomination.md)', '',
                  '佣金从现金扣除，滑点已计入成交价及成交额。双滑点情景只加倍滑点率。', '',
                  '八个起账周期的回执和账表见数值复盘 `numeric-review-v1.json`。'
                  '四项门槛复核见 `goal-check-v1.json`。', '',
                  '| 周期 | 服务环境 | 运行 ID | 账户归档 SHA-256 |', '| --- | --- | --- | --- |']
        for cohort in COHORTS:
            service = review['cohorts'][cohort]['service_result']
            lines.append(f'| {cohort} | {service["environment"]} | `{service["run_id"]}` | '
                         f'`{service["artifact"]["sha256"]}` |')
    else:
        lines += ['同周期真实资金对照包括被动组合、现金、T43、TREND58 与已部署组合；'
                  '对应签名评价和账表由数值复盘的八个 cohort 引用。',
                  '数值复盘：`numeric-review-v1.json`；四门槛复核：`goal-check-v1.json`。']
    if audit is not None:
        lines.append('独立目标复核：`independent-target-audit.json`，只验证形成权重和活动。')
    if price is not None:
        summary = read_json(price)
        lines += ['', '### 同日历市场价格参考', '',
                  '下表以首收归一的标的价格计算，不含资金、成交、费用或整手。', '',
                  '| 标的 | 代码 | 连续价格年化 | 价格最大回撤 |',
                  '| --- | --- | ---: | ---: |']
        continuous = next(row for row in summary['periods'] if row['period'] == 'continuous')
        for row in continuous['items']:
            lines.append(f'| {row["id"]} | {row["code"]} | '
                         f'{_pct(row["metrics"]["annual_return"])} | '
                         f'{_pct(abs(row["metrics"]["max_drawdown"]))} |')
        lines += ['', f'来源：`{price.name}`。']
    return '\n'.join(lines) + '\n'


def check_price_reference(path, review):
    summary = read_json(path)
    _need(summary.get('schema') == 'trend_reference_period_metrics_v1', 'price_schema_differs')
    rows = {row['period']: row for row in summary['periods']}
    _need(len(rows) == 8 and set(rows) == {'continuous', *(f'calendar_year_{year}' for year in range(2020, 2027))},
          'price_periods_differ')
    for cohort in COHORTS:
        price = rows['continuous' if cohort == 'continuous' else 'calendar_year_' + cohort[-4:]]
        funded = review['cohorts'][cohort]['period']
        _need((price['start'], price['end'], price['sessions']) ==
              (funded['start'], funded['end'], funded['sessions']) and
              {(item['id'], item['code']) for item in price['items']} ==
              {('treasury', '511010.SH'), ('csi300', '510300.SH'), ('nasdaq100', '513100.SH')},
              'price_calendar_or_items_differ:' + cohort)
    verify_ref(reference(path), WORKSPACE)
    return summary


def _retain(path, content):
    raw = content.encode('utf8') if isinstance(content, str) else (
        json.dumps(content, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + '\n').encode('utf8')
    return publication._retain_exact(path, raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task-id', required=True)
    parser.add_argument('--notes', type=Path, required=True)
    parser.add_argument('--price-reference', type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    _need(re.fullmatch(r'research-[0-9a-f]{32}', args.task_id), 'task_id_invalid')
    ledger = MySQLResearchLedger(publication.LANE, workspace=WORKSPACE)
    task = publication.central_task(ledger, args.task_id)
    folder = publication.comparison_folder(task, ledger.store.archive_root/'quant_research'/'research')
    study = folder.parent
    definition_path = study/'definition-v1.json'
    protocol_path = study/'protocol-v1.json'
    numeric_path = study/'numeric-review-v1.json'
    definition, protocol, numeric = (read_json(path) for path in
                                     (definition_path, protocol_path, numeric_path))
    _need(definition['task_id'] == args.task_id and numeric['schema'] == 'trend_round_review_v1' and
          set(numeric['candidates']) == set(definition['candidates']) and
          definition['frozen_protocol_ref']['sha256'] == reference(protocol_path)['sha256'],
          'frozen_inputs_differ')
    # Recheck the service receipts and original account books before reporting.
    started = time.perf_counter()
    _need(publication.review(ledger, folder, task=task) == numeric, 'numeric_review_differs_from_signed_books')
    checked_seconds = time.perf_counter() - started
    goals = _goals(definition, numeric)
    absolute_offensive = goals.get('schema') == 'trend_absolute_offensive_goal_check_v1'
    notes = read_json(args.notes)
    audit_path = study/'independent-target-audit.json'
    audit = read_json(audit_path) if not absolute_offensive and audit_path.exists() else None
    if audit is not None:
        _need(audit['task_id'] == args.task_id and
              audit['definition_sha256'] == reference(definition_path)['sha256'] and
              audit['r82_incumbent_exact'] is True, 'independent_audit_differs')
    price = args.price_reference.resolve(strict=True) if args.price_reference else None
    if price is not None:
        check_price_reference(price, numeric)
    analysis = build_analyses(task, definition, numeric, goals, notes, audit)
    report = render_report(args.task_id, definition, numeric, goals, notes, audit=audit, price=price)
    repair_refs = []
    if task.get('signed_service_repair'):
        repair = task['signed_service_repair']
        transport_ref = repair['transport_ref']
        retry_path = study / ('service-runs-' + transport_ref['sha256'] + '.json')
        retry_ids = read_json(retry_path)
        _need(retry_ids == {c: numeric['cohorts'][c]['service_result']['run_id'] for c in COHORTS},
              'review_repair_run_inventory_differs')
        repair_refs = [repair['original_runs_ref'], transport_ref, reference(retry_path)]
        report += ('\n## 首次服务失败与恢复\n\n'
                   '八个周期的首次作业遇到候选与直接控制共用同一资金账户的目录冲突。'
                   '本任务保留原比较、订单和失败作业，按修复后服务交付的完整账表评价。'
                   f'原运行索引 SHA-256 为 `{repair["original_runs_ref"]["sha256"]}`，'
                   f'修复计划索引 SHA-256 为 `{transport_ref["sha256"]}`。\n')
    destination = WORKSPACE/'reports'/args.task_id/'README.md'
    if not args.apply:
        print(json.dumps({'stage': 'ready', 'comparisons': len(analysis),
                          'signed_review_verification_seconds': checked_seconds,
                          'analysis_path': str(study/'economic-analyses-v1.json'),
                          'report_path': str(destination), 'closeout_path': str(study/'closeout-input.json')},
                         ensure_ascii=False))
        return 0
    _need(task['status'] == 'active', 'task_not_active')
    goal_ref = _retain(study/'goal-check-v1.json', goals)
    analysis_ref = _retain(study/'economic-analyses-v1.json', analysis)
    report_ref = _retain(destination, report)
    refs = [reference(path) for path in (definition_path, protocol_path, numeric_path, args.notes.resolve(strict=True))]
    refs += [goal_ref, analysis_ref, report_ref, *repair_refs]
    refs += [reference(audit_path)] if audit is not None else []
    oracle = study/'independent-target-oracle.py'
    if audit is not None and oracle.is_file():
        _need(reference(oracle)['sha256'] == audit['independent_check_source']['sha256'], 'target_oracle_differs')
        refs.append(reference(oracle))
    refs += [reference(price)] if price is not None else []
    refs += [numeric['cohorts'][cohort]['signed_evaluation_ref'] for cohort in COHORTS]
    for ref in refs:
        verify_ref(ref, WORKSPACE)
    winners = [item for item in sorted(goals['candidates']) if goals['candidates'][item]['passed']]
    conclusion = ('四项冻结历史资金门槛通过：' + '、'.join(winners) if winners else
                  f'{len(analysis)//len(COHORTS)}项候选均未同时通过四项冻结历史资金门槛')
    conclusion += f'。{len(analysis)} 份经济复盘随正式研究交付，实盘采用另行决定。'
    document_metadata = {
        'docs/research-framework/trend-offensive-drawdown-spiral.md': {
            'purpose': '记录趋势进攻策略的回撤改善标准、每轮检验和资金结论',
            'status': 'current', 'retention_reason': '供后续研究复用同一门槛及已验证的历史结论。'}}
    if absolute_offensive:
        document_metadata = {
            'docs/research-framework/trend-offensive-30-30.md': {
                'purpose': '记录趋势进攻策略的四项业绩门槛、研究协议和资金检验',
                'status': 'current', 'retention_reason': '供后续趋势研究查阅门槛、证据和结案结果。'},
            'docs/research-framework/README.md': {
                'purpose': '索引量化研究流程和趋势研究要求',
                'status': 'current', 'retention_reason': '保留本研究的规范入口。'}}
    closeout = {'conclusion': conclusion, 'evidence_refs': refs, 'document_metadata': document_metadata}
    closeout_ref = _retain(study/'closeout-input.json', closeout)
    print(json.dumps({'stage': 'prepared', 'comparisons': len(analysis),
                      'signed_review_verification_seconds': checked_seconds,
                      'analysis_ref': analysis_ref, 'report_ref': report_ref,
                      'closeout_ref': closeout_ref}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
