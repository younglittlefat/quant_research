"""Review and activate the corrected common baseline without replacing history."""
from copy import deepcopy
from pathlib import Path
import shutil

import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_account import audit
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
TRIAL = 'TREND-HISTORY-COMMON-CORRECTION-38'
REPORT = ROOT / 'reports/trend-history-capital-v1'


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    trial = state['trials'][TRIAL]
    require(state['lease'] is None and trial['status'] == 'completed' and trial['reflection'].get('pending'),
            'inspect existing common review before repeating')
    latest_ref = ref(OUT / 'common-correction38-latest.json')
    latest = read_json(verify_ref(latest_ref, ROOT))
    root = Path(latest['root'])
    results = read_json(verify_ref(latest['finding']['results_ref'], ROOT))
    attribution = read_json(verify_ref(latest['finding']['attribution_ref'], ROOT))
    changes = {r['cohort']: r for r in read_json(verify_ref(latest['finding']['old_new_ref'], ROOT))}
    require(len(results) == 17 and len(attribution) == 204, 'common result inventory differs')
    request = read_json(root / 'request.json')
    gate = read_json(verify_ref(request['mandate']['data_admission_ref'], ROOT))
    runtime = read_json(verify_ref(gate['runtime_ref'], ROOT))
    quotes = pd.read_parquet(verify_ref(runtime['sources']['quotes'], ROOT))
    events = read_json(verify_ref(runtime['sources']['events'], ROOT))
    review = OUT / 'reviews/common-correction38'
    require(not review.exists(), 'common review folder already exists')
    review.mkdir(parents=True)
    # Freeze a copied account set so the completed execution tree stays intact.
    sample = root / 'full_supported/evaluated'
    copied = review / 'nas-sample-copy'
    shutil.copytree(sample, copied)
    sample_bundle = ledger.store.freeze_tree(copied)
    restored = review / 'nas-restored'
    ledger.store.restore_tree(sample_bundle['sha256'], restored)
    restored_store = RunStore(restored)
    restored_accounts = read_json(restored / 'accounts.json')['accounts']
    restored_receipts = []
    for key, record in restored_accounts.items():
        tables, _ = restored_store.load_account(record['account_id'], record['identity'], required=True)
        checked = audit(tables, quotes, events, cost=2. if key.endswith(':cost') else 1., initial_cash=100000.)
        require(len(tables) == 8, 'restored common account table inventory differs')
        restored_receipts.append(dict(role=key, audit=checked, tables=len(tables)))
    require(len(restored_receipts) == 12, 'common NAS sample lost a role or variant')
    write_json(review / 'nas-restore.json', dict(status='passed', accounts=12, tables=96,
        bundle=sample_bundle, restored_root=str(restored), receipts=restored_receipts))
    rows = []
    for result in results:
        cohort = result['cohort']
        cid = cohort['window_id']
        comparisons = result['comparisons']
        normal = comparisons['deployed']['normal']
        candidate, base = normal['candidate'], normal['control']
        candidate_attr = attribution[cid + ':candidate:normal']
        base_attr = attribution[cid + ':deployed:normal']
        require(abs(candidate_attr['total_pnl_cny'] - candidate['total_return'] * 100000.) < 1e-6,
                'common attribution and return differ', cohort=cid)
        require(not result['qualification']['eligible'], 'historical source repair cannot grant formal eligibility')
        old = changes[cid]['old_comparisons']
        rows.append(dict(window_id=cid, cohort=cohort['cohort'], start=cohort['start_date'], end=cohort['end_date'],
            sessions=cohort['expected_return_sessions'], initial_cash=100000.,
            candidate_total_return=candidate['total_return'], base_total_return=base['total_return'],
            candidate_annual_return=candidate['annual_return'], base_annual_return=base['annual_return'],
            annual_gap=normal['annual_return_gap'], candidate_volatility=candidate['annual_volatility'], base_volatility=base['annual_volatility'],
            candidate_drawdown=abs(candidate['max_drawdown']), base_drawdown=abs(base['max_drawdown']),
            candidate_sharpe=candidate['sharpe'], base_sharpe=base['sharpe'],
            cost_annual_gap=comparisons['deployed']['cost']['annual_return_gap'], delay_annual_gap=comparisons['deployed']['delay']['annual_return_gap'],
            no_trend_annual_return=comparisons['control:no_trend']['normal']['control']['annual_return'],
            no_trend_annual_gap=comparisons['control:no_trend']['normal']['annual_return_gap'],
            candidate_mean_gross=sum(candidate_attr['average_nav_weight'].values()), base_mean_gross=sum(base_attr['average_nav_weight'].values()),
            candidate_fees=sum(candidate_attr['fees_cny'].values()), base_fees=sum(base_attr['fees_cny'].values()),
            old_candidate_annual_return=old['deployed']['normal']['candidate']['annual_return'],
            old_base_annual_return=old['deployed']['normal']['control']['annual_return'],
            base_source_correction_cny=(base['total_return'] - old['deployed']['normal']['control']['total_return']) * 100000.,
            candidate_source_correction_cny=(candidate['total_return'] - old['deployed']['normal']['candidate']['total_return']) * 100000.,
            old_three_paths_and_controls=changes[cid]['old_numeric_pass'], three_paths_and_controls=result['numeric_pass'],
            normal_four_gates=all(result['numeric_checks'][key] for key in ['normal:return', 'normal:volatility', 'normal:drawdown', 'normal:sharpe']),
            failed_checks=','.join(k for k, v in result['numeric_checks'].items() if not v),
            planning_power=result['qualification']['power']['power'], formal_replacement_eligible=False))
    frame = pd.DataFrame(rows)
    frame.to_csv(review / 'cohort-metrics.csv', index=False, encoding='utf-8')
    write_json(review / 'cohort-metrics.json', rows)
    by_id = {r['window_id']: r for r in rows}
    full = by_id['full_supported']
    detail = attribution['full_supported:candidate:normal']
    largest = sorted(detail['pnl_cny'].items(), key=lambda pair: pair[1], reverse=True)[:2]
    summary = dict(cohorts=17, accounts=204, initial_cash=100000.,
        normal_four_gate_windows=frame.loc[frame.normal_four_gates, 'window_id'].tolist(),
        all_path_control_windows=frame.loc[frame.three_paths_and_controls, 'window_id'].tolist(),
        newly_passing_windows=frame.loc[frame.three_paths_and_controls & ~frame.old_three_paths_and_controls, 'window_id'].tolist(),
        newly_failing_windows=frame.loc[~frame.three_paths_and_controls & frame.old_three_paths_and_controls, 'window_id'].tolist(),
        formal_eligible=0, results_ref=latest['finding']['results_ref'], attribution_ref=latest['finding']['attribution_ref'],
        source_differences_ref=latest['finding']['old_new_ref'], nas_restore_ref=ref(review / 'nas-restore.json'))
    write_json(review / 'summary.json', summary)
    pct = lambda number: f'{number * 100:.2f}%'
    lines = ['# 趋势10万元共同窗口：来源更正后的比较', '',
        f'2026-09-12。验收37的修正来源用于重新执行17个独立窗口、204个账户。普通四项门槛通过{int(frame.normal_four_gates.sum())}/17；三路径及现金／去趋势对照通过{int(frame.three_paths_and_controls.sum())}/17；正式替代资格0。已知停牌期间禁止开盘买卖成交均为0。12个完整窗口账户从NAS恢复，96张表核对通过。', '',
        '每个窗口以100,000元空仓起账。真实Base按原每日原生函数执行；原七资产候选及两对照的全部目标权重与原记录精确匹配。普通、双倍滑点、T+2分别建立账户；没有截取完整账户净值或继承持仓。旧T22完成记录、原来源收益、后来发现的54笔禁止成交及错误的买入单边计数均保留。', '',
        f'完整支持窗口内，候选年化{pct(full["candidate_annual_return"])}，Base年化{pct(full["base_annual_return"])}；去趋势对照年化{pct(full["no_trend_annual_return"])}，趋势增量{pct(full["no_trend_annual_gap"])}。候选／Base平均实际仓位为{pct(full["candidate_mean_gross"])}/{pct(full["base_mean_gross"])}；费用为{full["candidate_fees"]:.2f}/{full["base_fees"]:.2f}元。', '',
        '| 窗口 | 累计收益：候选／Base | 年化：候选／Base | 最大回撤：候选／Base | Base来源更正损益（元） | 三路径及对照 |',
        '| --- | ---: | ---: | ---: | ---: | --- |']
    for row in rows:
        lines.append(f'| {row["window_id"]} | {pct(row["candidate_total_return"])}/{pct(row["base_total_return"])} | {pct(row["candidate_annual_return"])}/{pct(row["base_annual_return"])} | {pct(row["candidate_drawdown"])}/{pct(row["base_drawdown"])} | {row["base_source_correction_cny"]:.2f} | {"通过" if row["three_paths_and_controls"] else "未通过"} |')
    lines += ['', f'完整支持窗口中，正贡献最大的两项为{largest[0][0]}（{largest[0][1]:.2f}元）和{largest[1][0]}（{largest[1][1]:.2f}元）。逐资产损益、费用、平均与最大持仓权重覆盖全部204账户；这属于账目归因，不能单独证明经济因果机制。', '',
        f'来源更正后新通过窗口：{summary["newly_passing_windows"]}；新未通过窗口：{summary["newly_failing_windows"]}。其余原窗口与门槛保持不变。完整支持窗口在固定效应下的开发功效为{pct(full["planning_power"])}；原时点、容量、机制对照、未来确认及影子切换边界保留。所有窗口是已查看的重叠历史，不增加独立样本外证据。', '',
        '本次完成共同比较来源修复。678项历史候选的全范围复测仍继续；本报告不是全lane排名，也不授予生产信号或实盘变更资格。', '',
        '完整机器可读指标：[来源更正共同窗口CSV](corrected-common-cohort-metrics.csv)。旧证据与计数更正：[来源复盘](source-correction-review-v2.md)。']
    report_path = REPORT / 'corrected-common-review.md'
    require(not report_path.exists(), 'corrected common report already exists')
    report_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    shutil.copyfile(report_path, review / report_path.name)
    shutil.copyfile(review / 'cohort-metrics.csv', REPORT / 'corrected-common-cohort-metrics.csv')
    reflection = dict(trial_id=TRIAL,
        observed=f'Corrected common17 cohorts/204 accounts complete; normal four gates{int(frame.normal_four_gates.sum())}/17, all paths and controls{int(frame.three_paths_and_controls.sum())}/17, formal0; NAS12 accounts/96 tables restored.',
        explanation=f'Full-supported candidate annual return{full["candidate_annual_return"]:.8f}, correctedBase{full["base_annual_return"]:.8f}, no-trend{full["no_trend_annual_return"]:.8f}. Original candidate/control targets match exactly; known opening-halting execution conflicts were repaired without altering formula or criteria.',
        next_action='Use these corrected common references for the selected historical capital batches; finish the recent event-source tail and all remaining selected definitions.',
        memory_application='Keep T22 old completion, source errors, signed-fill undercount and all original counterexamples. Same100000-CNY scenario, parent and exposed samples; no new mechanism or prospective qualification.',
        asset_attribution=dict(full_supported={key: value for key, value in attribution.items() if key.startswith('full_supported:')}, all_accounts_ref=latest['finding']['attribution_ref']),
        regime_attribution={row['window_id']: dict(cohort=row['cohort'], return_value=row['candidate_total_return'], failed_checks=row['failed_checks']) for row in rows},
        bad_windows=[row for row in rows if not row['three_paths_and_controls']],
        concentration=dict(largest_positive_pnl=largest, total_pnl_cny=detail['total_pnl_cny'], mean_gross=full['candidate_mean_gross']),
        information_clock='Exact original target grids and global decisions. Known opening/full halts prohibit buys and sells. Actual native observations remove full-halt synthetic bars; historical first-release vintage remains unqualified.',
        control_findings=dict(trend_increment_by_cohort={row['window_id']: row['no_trend_annual_gap'] for row in rows}, summary=summary),
        failure_boundary='No formal replacement eligibility. Original numerical/control misses, planning-power limits, source-vintage and opening-depth restrictions remain; source success does not certify strategy efficacy.',
        learning_refs=[ref(report_path), ref(review / 'summary.json'), ref(review / 'cohort-metrics.json'), ref(review / 'nas-restore.json'), latest['finding']['old_new_ref']])
    write_json(review / 'reflection.json', reflection)
    bundle = ledger.store.freeze_tree(review)
    ledger.reflect(reflection)
    activation = dict(execution=latest, review_bundle=bundle, review_ref=ref(review / 'summary.json'),
        report_ref=ref(report_path), source_admission_ref=request['mandate']['data_admission_ref'],
        status='corrected_common_reference_active', initial_cash=100000., cohorts=17, accounts=204)
    activation_path = OUT / 'common-reference38/activation.json'
    require(not activation_path.exists(), 'common reference activation already exists')
    write_json(activation_path, activation)
    ledger.store.freeze_tree(activation_path.parent)
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    mandate['historical_common_comparison_ref'] = ref(activation_path)
    ledger.revise(dict(mandate=mandate, authorization_ref=mandate['requirements_ref'],
        reason='Activate the17-cohort204-account corrected common reference after independent signed-fill audit, full comparison/attribution review and NAS restoration. Preserve every prior source result and cumulative budget.'))
    write_json(OUT / 'common-correction38-reviewed.json', activation)
    print(f'Corrected common reference active:17 cohorts/204 accounts; normal{int(frame.normal_four_gates.sum())}/17, all paths{int(frame.three_paths_and_controls.sum())}/17, formal0.', flush=True)


if __name__ == '__main__':
    main()
