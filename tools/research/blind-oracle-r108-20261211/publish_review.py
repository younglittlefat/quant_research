"""Publish the R108 verified-book projection and Chinese account review."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from ops.backtest_service.admit_research_orders import store_for
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_backtest_service.daily import daily_release


LABELS = {'C1': '触发与敏感性', 'C2': '收益集中度', 'C3': '噪声与压力', 'C4': '控制与安慰剂',
          'C5': '多重检验', 'C6': '机制谱系', 'C7': '前瞻衰减', 'C8': '风险等价',
          'C9': '财富守恒', 'C10': '来源与裁决'}
SCENARIOS = {'normal': '普通执行', 'cost': '2×成本', 'delay': '+1日延迟'}


def checked(store, path):
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    archived = store.resolve(digest).read_bytes()
    if archived != raw:
        raise ValueError(f'Review archive differs: {path}')
    return json.loads(raw), {'sha256': digest, 'bytes': len(raw)}


def money(value):
    return f'{value:,.2f}'


def percent(value):
    return f'{value:.2%}'


def health(flags):
    result = []
    for key, label in LABELS.items():
        flag = flags[key]
        summary = {
            'C1': '以相对精确父控制的目标差异及下一交易日生效做收益替换归因；完整事件移除重放未观测。',
            'C2': '根据已核账户的资产及年度损益贡献计算集中度。',
            'C3': '这里的区块重采样和压力对照为研究 Base；完整同窗实盘 C3 未观测。',
            'C4': '对比已核父策略及可用析因控制；不是新的安慰剂账户。',
            'C5': '可核搜索下界 746；全族 DSR/PBO/SPA 尚未观测。',
            'C6': '缺少完整前瞻祖先与条件作用域深度证据。',
            'C7': '历史窗口已暴露，前瞻配对数为零。',
            'C8': '按父账户收益作等敞口混合诊断，不是独立交易账户。',
            'C9': '现金、应收及 NAV 已由真实账表勾稽；完整财富分解尚未核验。',
            'C10': '历史母池覆盖及全部来源裁决对称性尚未完全证明。',
        }[key]
        result.append({'id': key, 'label': label, 'status': flag['status'], 'summary': summary,
                       'limitations': '详见归档 C1–C10 原始证据。'})
    return result


def comparison(label, kind, row, control):
    scenarios = []
    for scenario, title in SCENARIOS.items():
        cand, ref = row['candidate'][scenario], control[scenario]
        def side(account):
            account_ref = account['ref']
            return {'account_role': account_ref['role'], 'metrics': account['summary'],
                    'receipt': {'run_id': account_ref['run_id'], 'artifact_sha256': account_ref['artifact_sha256']}}
        scenarios.append({'id': scenario, 'label': title, 'status': 'observed',
                          'candidate': side(cand), 'control': side(ref)})
    return {'id': label, 'label': label, 'kind': kind, 'start': '2020-01-02', 'end': '2026-12-07',
            'sessions': 1679, 'full_window': True, 'qualified': None,
            'summary': '已核验同窗账户比较；该比较不构成实盘点名。', 'scenarios': scenarios, 'c3': {}}


def main(args):
    store = store_for(json.loads((daily_release() / 'installation.json').read_bytes()))
    diagnostics, diagnostic_ref = checked(store, args.diagnostics or args.validation / 'continuous-diagnostics.json')
    original_reviews = {}
    for route in ('a', 'b', 'd'):
        original_reviews[route], _ = checked(store, args.validation / f'{route}-v1-v2-review.json')
    matrix_raw = store.resolve('21d8535e6739c8654cd4735a969d1026669ac31971c5f2c2afa4ff8ee66d8670').read_bytes()
    if len(matrix_raw) != 57015 or sha256(matrix_raw).hexdigest() != '21d8535e6739c8654cd4735a969d1026669ac31971c5f2c2afa4ff8ee66d8670':
        raise ValueError('C V1 matrix differs from the Root lock')
    c_matrix = json.loads(matrix_raw)
    c_lock = json.loads(store.resolve('61cf7359e81aa7bac667017e7c530498cc23276e85288023ef1af27bbe602da7').read_bytes())
    projections = []
    for row in diagnostics['finalists']:
        normal = row['candidate']['normal']
        refs = [value['ref'] for group in ('candidate', 'base', 'parent') for value in row[group].values()]
        refs = list({(r['run_id'], r['role'], r['scenario'], r['computation_id']): r for r in refs}.values())
        comparisons = [comparison('research_base', 'research_base', row, row['base']),
                       comparison('parent', 'parent', row, row['parent'])]
        live = diagnostics['live']
        live_row = row.get('partial_live_comparison')
        if live_row:
            comparisons.append({'id': 'aer255_central', 'label': '实盘 AER255', 'kind': 'live',
                'start': live['start'], 'end': live['end'], 'sessions': live['sessions'], 'full_window': False,
                'qualified': None, 'summary': '仅有已核共同子区间普通账户；完整窗口及配套压力未观测。',
                'scenarios': [{'id': 'normal', 'label': SCENARIOS['normal'], 'status': 'observed',
                    'candidate': {'metrics': live_row['candidate']}, 'control': {'metrics': live_row['incumbent']}},
                    *[{'id': s, 'label': SCENARIOS[s], 'status': 'unobserved', 'candidate': None, 'control': None}
                      for s in ('cost', 'delay')]], 'c3': {}, 'source': live['source']})
        scenarios = []
        for scenario, title in SCENARIOS.items():
            account = row['candidate'][scenario]
            account_ref = account['ref']
            scenarios.append({'id': scenario, 'label': title, 'metrics': account['summary'],
                'candidate': {'account_role': account_ref['role'], 'metrics': account['summary'],
                    'receipt': {'run_id': account_ref['run_id'], 'artifact_sha256': account_ref['artifact_sha256']}}})
        nomination = {'status': 'observed', 'qualified': None, 'title': '2020 起连续账户点名复核',
            'summary': '完整同窗实盘及匹配压力证据尚未核验；点名资格未定。',
            'start': '2020-01-02', 'end': '2026-12-07', 'sessions': 1679, 'initial_cash': 50000,
            'exposure_class': 'contaminated_retest', 'source': {
                'run_id': normal['ref']['run_id'], 'artifact_sha256': normal['ref']['artifact_sha256'],
                'environment': 'engineering', 'formation_authenticated': True,
                'review_sha256': row['review_ref']['sha256'], 'review_bytes': row['review_ref']['bytes']},
            'scenarios': scenarios, 'comparisons': comparisons,
            'health_checks': health(row['diagnostics']['diagnostics_2020']['flags']), 'account_refs': refs,
            'limitations': ['已暴露历史复测；非前瞻确认。', '完整实盘同窗及匹配成本、延迟压力未观测。',
                            '母池覆盖及实盘开盘可成交性尚未完全证明。']}
        projection_item = {'batch_id': row['batch_id'], 'trial_id': row['trial_id'],
                            'definition_sha256': row['definition'], 'kind': row['kind'],
                            'nomination': nomination, 'diagnostics': row['diagnostics']['diagnostics_2020']}
        if row['batch_id'] == 'r108c-factorial':
            ranking, = [entry for entry in c_lock['ranking'] if entry['id'] == row['trial_id']]
            cell, = [entry for entry in c_matrix['cells'] if entry['stream'] == row['trial_id']
                     and entry['scenario'] == 'normal']
            receipt = ranking['receipt']
            if (ranking['definition'] != row['definition'] or cell['trial_id'] != receipt['trial_id']
                    or cell['definition_sha256'] != receipt['definition_sha256']):
                raise ValueError('C V1 projection identity differs from the locked matrix')
            projection_item['v1'] = {'run_id': receipt['run_id'], 'artifact_sha256': receipt['artifact']['sha256'],
                                     'artifact_bytes': receipt['artifact']['bytes'], 'role': cell['role'],
                                     'plan_revision': cell['plan_revision'], 'formation_ref': cell['formation_ref'],
                                     'window': {'start': '2018-01-02', 'end': '2024-12-31', 'sessions': 1699}}
        else:
            route = row['batch_id'][4]
            original, = [item for item in original_reviews[route]['trials'] if item['trial_id'] == row['trial_id']]
            account = original['accounts']['candidate:normal']
            projection_item['v1'] = {'run_id': account['ref']['run_id'],
                'artifact_sha256': account['ref']['artifact_sha256'], 'artifact_bytes': account['ref']['artifact_bytes'],
                'role': account['ref']['role'], 'scenario': account['ref']['scenario'],
                'computation_id': account['ref']['computation_id'],
                'window': {'start': '2018-01-02', 'end': '2024-12-31', 'sessions': 1699}}
        projections.append(projection_item)
    projection = {'schema': 'qr-r108-nomination-projection-v1',
                  'campaign_ids': sorted({item['batch_id'] for item in projections}),
                  'source_review': diagnostic_ref, 'finalists': projections}
    raw = json.dumps(projection, ensure_ascii=False, indent=2, allow_nan=False).encode() + b'\n'
    projection_ref = archive_approved_bytes(store, raw)
    with args.projection.open('xb') as stream:
        stream.write(raw)
    ref_bytes = json.dumps(projection_ref, indent=2).encode() + b'\n'
    args.sidecar.parent.mkdir(parents=True, exist_ok=True)
    with args.sidecar.open('xb') as stream:
        stream.write(ref_bytes)

    lines = ['# R108 原账户经济复核', '', '所有窗口为 `contaminated_retest`；完整 V1 的严格目标为普通扣费净 CAGR >25%。',
             '连续账户各自以 50,000 元现金于 2020-01-02 独立起账。以下收益为描述性历史结果。',
             'A/B/D V1/V2 查询 68，V3 18，C V1 五定义；共享基线 655，总可核搜索下界 746，未聚合历史另留缺口。',
             'A/B 的 V2 实际选集存在中央摘要规范化导致的同分选择差异，保留中央已封存入围，不替换复验。',
             f'连续账户诊断 SHA `{diagnostic_ref["sha256"]}`；网站投影 SHA `{projection_ref["sha256"]}`。', '']
    for route in ('a', 'b', 'd'):
        review, ref = checked(store, args.validation / f'{route}-v1-v2-review.json')
        lines += [f'## {route.upper()}：全部 V1 原账户', '',
                  f'封存原账复核 SHA `{ref["sha256"]}`；V1 {sum(x["vault"] == "V1" for x in review["trials"])}，'
                  f'V2 {sum(x["vault"] == "V2" for x in review["trials"])}，唯一服务运行 {review["unique_runs"]}。', '']
        parent_id = review['parent_trial_id']
        for row in (x for x in review['trials'] if x['vault'] == 'V1'):
            stats = row['accounts']['candidate:normal']['summary']
            cost = row['accounts']['candidate:cost']['summary']
            delay = row['accounts']['candidate:delay']['summary']
            base = row['accounts']['base:normal']['summary']
            comp = row['comparisons']['parent:normal']
            role = '继承父控制' if row['trial_id'] == parent_id else '新定义'
            profits = stats['asset_pnl_cny']
            largest = max(profits, key=profits.get) if profits else None
            years = stats['year_pnl_cny']
            worst = min(years, key=years.get) if years else None
            lines += [f'### `{row["trial_id"]}` · {role}', '',
                f'定义 `{row["definition"]}`；run `{row["run_id"]}`；普通账户 artifact '
                f'`{row["accounts"]["candidate:normal"]["ref"]["artifact_sha256"]}`。',
                f'普通净 CAGR {percent(stats["annual_return"])}、累计 {percent(stats["total_return"])}、'
                f'最大回撤 {percent(stats["max_drawdown"])}；真实 Base 净 CAGR {percent(base["annual_return"])}，'
                f'相对精确父 CAGR {percent(comp["cagr_delta"])}。',
                f'2×成本 CAGR {percent(cost["annual_return"])}、回撤 {percent(cost["max_drawdown"])}；'
                f'+1日延迟 CAGR {percent(delay["annual_return"])}、回撤 {percent(delay["max_drawdown"])}。',
                f'平均持仓 {percent(stats["mean_gross"])}、现金 {percent(stats["cash_fraction"])}；'
                f'费用 {money(stats["fees_cny"])} 元，成交 {stats["filled_orders"]} 笔，'
                f'成交额/NAV 日比之和 {stats["gross_turnover_sum"]:.3f}。',
                f'相对父目标不同 {comp["target_distinctness"]["different_target_dates"]} 日，'
                f'日均持仓集合 Jaccard {comp["realized"]["mean_daily_jaccard"]:.3f}，'
                f'成交键 Jaccard {comp["realized"]["filled_trade_key_jaccard"]:.3f}。',
                f'最大资产贡献 {largest or "未观测"}（{money(profits[largest]) if largest else "未知"} 元）；'
                f'最弱年度 {worst or "未知"}（{money(years[worst]) if worst else "未知"} 元）。'
                '贡献与持仓、成本差异为描述性归因，不能单独证明机制因果。',
                '原账户角色、情景、computation_id 和逐账表 SHA 均在上述原账复核引用中；'
                '目标、订单、持仓、现金、应收及 NAV 已勾稽。', '']
    a_continuous, a_ref = checked(store, args.validation / 'a-continuous-review.json')
    b_continuous, b_ref = checked(store, args.validation / 'b-continuous-review.json')
    a_parent, = [row for row in a_continuous['finalists'] if row['kind'] == 'inherited_control']
    b_parent, = [row for row in b_continuous['finalists'] if row['kind'] == 'inherited_control']
    lines += ['## A/B 精确父策略重复账户核对', '',
              'A/B 两个成功作业均按原账户保留。逐情景核对发现冻结输入、目标、行情、执行参数及全部账表字节相同；'
              '普通、成本、延迟账户摘要也相同。服务 run、artifact 与 computation 身份分别保留。',
              f'A复核 SHA `{a_ref["sha256"]}`；B复核 SHA `{b_ref["sha256"]}`。', '',
              '|情景|A run / artifact|B run / artifact|A computation_id|B computation_id|输入 SHA|目标 SHA|账表 SHA 相同|',
              '|---|---|---|---|---|---|---|---|']
    for scenario in ('normal', 'cost', 'delay'):
        left = a_parent['accounts'][f'candidate:{scenario}']
        right = b_parent['accounts'][f'candidate:{scenario}']
        if (left['target_check'] != right['target_check'] or left['market_ref'] != right['market_ref']
                or left['summary'] != right['summary']
                or [(t['name'], t['sha256'], t['bytes']) for t in left['ref']['tables']]
                   != [(t['name'], t['sha256'], t['bytes']) for t in right['ref']['tables']]):
            raise ValueError(f'A/B parent account differs: {scenario}')
        lines.append(f'|{SCENARIOS[scenario]}|`{left["ref"]["run_id"]}` / `{left["ref"]["artifact_sha256"]}`|'
            f'`{right["ref"]["run_id"]}` / `{right["ref"]["artifact_sha256"]}`|'
            f'`{left["ref"]["computation_id"]}`|`{right["ref"]["computation_id"]}`|'
            f'`{left["target_check"]["input_sha256"]}`|`{left["target_check"]["frozen_target_sha256"]}`|是|')
    lines += ['', '以上身份中的实际账户角色仍为各原服务回执所列的 `candidate`；在跨批次比较中它们代表精确父策略。', '']
    lines += ['## A/B/D 后续 V3 账户', '',
              'V3-Early 为 2015-01-05 至 2017-12-29（732 会话）；V3-Recent 为 2025-01-02 至 2026-12-07（467 会话）。'
              '各窗只核普通账户候选与同批 Base；成本和延迟情景在该窗没有账，不作推断。', '']
    for route in ('a', 'b', 'd'):
        review, ref = checked(store, args.validation / f'{route}-v3-review-window-checked.json')
        lines += [f'### {route.upper()} V3 · 原账复核 `{ref["sha256"]}`', '']
        for finalist in review['finalists']:
            for row in (item for item in review['trials'] if item['finalist'] == finalist['trial_id']):
                candidate = row['accounts']['candidate']['summary']
                base = row['accounts']['base']['summary']
                lines.append(f'- `{finalist["trial_id"]}` / {row["vault"]}：候选净 CAGR {percent(candidate["annual_return"])}、'
                    f'累计 {percent(candidate["total_return"])}、回撤 {percent(candidate["max_drawdown"])}；'
                    f'同窗 Base CAGR {percent(base["annual_return"])}、累计 {percent(base["total_return"])}、'
                    f'回撤 {percent(base["max_drawdown"])}。run `{row["accounts"]["candidate"]["ref"]["run_id"]}`，'
                    f'artifact `{row["accounts"]["candidate"]["ref"]["artifact_sha256"]}`。')
        lines.append('')
    lines += ['## C：固定五项 V1', '',
              '五项组合及其 P00/A-only/B-only/真实 Base、三情景的完整原账中文复盘以 Root 已接收原件为准：',
              '`reports/blind-oracle-r108-20261211/combination/v1-review.md`（Root 主树提交 `e7927a9c5`）。'
              'C02、C03、C04 为锁定后续名单；五项均未超过 25%。', '',
              '## 入围者连续账户与 C1–C10', '']
    target_manifest = json.loads((args.validation / 'c-followup-targets.json').read_bytes())
    continuous_review = json.loads((args.validation / 'c-continuous-review.json').read_bytes())
    prepared_ref = continuous_review['prepared_ref']
    prepared_bytes = store.resolve(prepared_ref['sha256']).read_bytes()
    if len(prepared_bytes) != prepared_ref['bytes'] or sha256(prepared_bytes).hexdigest() != prepared_ref['sha256']:
        raise ValueError('C follow-up preparation differs from the archived reference')
    prepared = json.loads(prepared_bytes)
    frozen_ref = prepared['target_ref']
    frozen_bytes = store.resolve(frozen_ref['sha256']).read_bytes()
    if len(frozen_bytes) != frozen_ref['bytes'] or sha256(frozen_bytes).hexdigest() != frozen_ref['sha256']:
        raise ValueError('C follow-up frozen targets differ from the archived reference')
    frozen_targets = json.loads(frozen_bytes)
    if target_manifest != frozen_targets:
        raise ValueError('C follow-up local targets differ from the archived freeze')
    for window_name, filename in (('Early', 'c-early-review.json'), ('Recent', 'c-recent-review.json'),
                                  ('Continuous', 'c-continuous-review.json')):
        review, ref = checked(store, args.validation / filename)
        frozen_window = frozen_targets['windows'][window_name.lower()]
        lines += [f'## C {window_name} 窗口：五角色因子复核', '',
                  f'窗口 {review["window"]["start"]} 至 {review["window"]["end"]}，'
                  f'{review["window"]["sessions"]} 会话，{review["unique_stream_scenarios"]} 个唯一 stream×情景，'
                  f'{review["verified_unique_runs"]} 个唯一服务运行；原账 SHA `{ref["sha256"]}`。',
                  '角色顺序为 AB、P00、A-only、P00×B、`broad_liquid_20`；不把共享控制计作候选。', '']
        for row in review['candidates']:
            mapping = row['mapping']
            role_names = [('candidate', 'AB'), ('P00', 'P00'), ('A_only', 'A-only'),
                          ('B_only', 'P00×B'), ('base', 'broad_liquid_20')]
            for scenario in ('normal', 'cost', 'delay'):
                if scenario not in row['accounts']['candidate']:
                    continue
                if scenario != 'normal' and window_name != 'Continuous':
                    continue
                title = SCENARIOS[scenario]
                lines += [f'### {row["candidate_id"]} · {title}', '',
                          '|角色|净 CAGR|累计净收益|最大回撤|平均现金|费用（元）|目标事件数|空目标现金事件|',
                          '|---|---:|---:|---:|---:|---:|---:|---:|']
                for role, label in role_names:
                    account = row['accounts'][role][scenario]
                    stats = account['summary']
                    stream = mapping[role]['stream']
                    grid = frozen_window['grids'][stream]
                    empty_targets = sum(not weights for weights in grid.values())
                    lines.append(f'|{label}|{percent(stats["annual_return"])}|{percent(stats["total_return"])}|'
                        f'{percent(stats["max_drawdown"])}|{percent(stats["cash_fraction"])}|{money(stats["fees_cny"])}|'
                        f'{len(grid)}|{empty_targets}|')
                lines += ['', f'冻结映射：AB `{mapping["candidate"]["stream"]}`、A-only `{mapping["A_only"]["stream"]}`、'
                    f'P00×B `{mapping["B_only"]["stream"]}`、P00 `{mapping["P00"]["stream"]}`、'
                    f'Base `{mapping["base"]["stream"]}`。空目标对应该流显式现金目标；持仓按原形成节奏延续，'
                    '这里计数来自冻结目标，不把每个现金日另算一次形成。', '']
    for row in diagnostics['finalists']:
        stats = row['candidate']['normal']['summary']
        parent = row['parent']['normal']['summary']
        live = row.get('partial_live_comparison')
        lines += [f'### {row["batch_id"]} / `{row["trial_id"]}` · {row["kind"]}', '',
                  f'普通累计 {percent(stats["total_return"])}、CAGR {percent(stats["annual_return"])}、'
                  f'回撤 {percent(stats["max_drawdown"])}；父控制累计 {percent(parent["total_return"])}、'
                  f'回撤 {percent(parent["max_drawdown"])}。',
                  f'2×成本累计 {percent(row["candidate"]["cost"]["summary"]["total_return"])}；'
                  f'+1日延迟累计 {percent(row["candidate"]["delay"]["summary"]["total_return"])}。']
        if live:
            lines.append(f'与 AER255 已核共同区间截至 {diagnostics["live"]["end"]}：'
                f'候选累计 {percent(live["candidate"]["total_return"])}、回撤 {percent(live["candidate"]["max_drawdown"])}；'
                f'现役累计 {percent(live["incumbent"]["total_return"])}、回撤 {percent(live["incumbent"]["max_drawdown"])}。'
                '完整同窗及现役双压力缺失，点名资格未定。')
        for item in health(row['diagnostics']['diagnostics_2020']['flags']):
            lines.append(f'- **{item["id"]} {item["label"]}：{item["status"]}**。{item["summary"]}')
        lines.append('')
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write('\n'.join(lines) + '\n')
    print(json.dumps({'projection_ref': projection_ref, 'finalists': len(projections),
                      'report': str(args.report)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validation', type=Path, required=True)
    parser.add_argument('--diagnostics', type=Path)
    parser.add_argument('--projection', type=Path, required=True)
    parser.add_argument('--sidecar', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    main(parser.parse_args())
