"""Review every T42 funded result and reconstruct specified policy books from NAS."""
from pathlib import Path
import argparse
import json
import shutil
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research.markets.etf_account import DIVIDEND_COLUMNS
from trend_framework_account import audit, market_inputs
from trend_funded_packages import load_book
from trend_history_framework_worker import scoped_source, scoped_actions
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
REPORT = ROOT / 'reports/trend-history-capital-v1'


def restore(ledger, contract, workload, index, folder):
    source = pd.read_parquet(verify_ref(workload['quote_ref'], ROOT))
    source.trade_date = pd.to_datetime(source.trade_date)
    actions = read_json(verify_ref(workload['actions_ref'], ROOT))
    calendar = pd.DatetimeIndex(read_json(verify_ref(workload['runtime_ref'], ROOT))['dates'])
    receipts = []
    # Fixed before candidate NAV: first definition and the two final definitions,
    # including T42-14's extra feature blocks; original roles and both horizons.
    for did in ['T42-01', 'T42-14', 'T42-15']:
        for role in ['candidate', 'no_confirmation', 'inverse_confirmation']:
            label = did + '/' + role
            value = index[label]
            path = ledger.store.resolve(value['archived_package_ref']['sha256'])
            require(ref(path)['sha256'] == value['package_ref']['sha256'], 'framework NAS archive differs')
            copied = folder / (label.replace('/', '-') + '.zip')
            shutil.copyfile(path, copied)
            require(ref(copied)['sha256'] == value['package_ref']['sha256'], 'framework NAS restoration differs')
            specification = value['summary']['specification']
            available = [r['cohort'] for r in value['summary']['cohorts']]
            historical = [c for c in available if c['window_id'] not in ['recent_bridge', 'v1_recent']]
            chosen = [max(historical, key=lambda c:c['expected_return_sessions'])]
            chosen += [c for c in available if c['window_id'] in ['recent_bridge', 'v1_recent']]
            symbols = list(pd.read_parquet(verify_ref(specification['targets_ref'], ROOT)).columns.drop('formation_date'))
            identity = dict(schema='funded_framework_book.v1', kind='policy', specification=specification,
                workload_ref=contract['workload_ref'], implementation_refs=contract['implementation_refs'], cohorts=available)
            with zipfile.ZipFile(copied) as archive:
                manifest = json.loads(archive.read('manifest.json'))
                require(manifest['identity'] == identity, 'NAS framework policy identity differs')
                for cohort in chosen:
                    dates = calendar[(calendar >= cohort['formation_start']) & (calendar <= cohort['end_date'])]
                    projection, scope = scoped_source(source, symbols, dates, workload)
                    quotes, session = market_inputs(projection, dates, symbols)
                    events = scoped_actions(actions, symbols, dates)
                    for variant, cost, delay in [('normal', 1., 1), ('cost', 2., 1), ('delay', 1., 2)]:
                        tables, entry = load_book(archive, cohort['window_id'], variant)
                        require(entry['identity']['package_identity'] == canonical_hash(identity), 'NAS framework account identity differs')
                        pd.testing.assert_frame_equal(tables['execution_source_scope'], scope)
                        checked = audit(tables, quotes, session, pd.DataFrame(events['dividends'], columns=DIVIDEND_COLUMNS),
                            events['splits'], events['dividend_share_actions'], cost=cost, delay=delay, initial_cash=100000.)
                        require(checked == entry['audit'], 'NAS framework source/cash/share reconstruction differs')
                        receipts.append(dict(definition_id=did, role=role, cohort=cohort, variant=variant, audit=checked,
                            tables=len(tables), restored_ref=ref(copied), nas_ref=value['archived_package_ref']))
    result = dict(status='passed', accounts=len(receipts), tables=sum(r['tables'] for r in receipts), records=receipts,
        selection='Preselected T42-01/14/15, all three roles, longest admitted historical cohort and every admitted recent cohort, all three execution paths.')
    write_json(folder / 'nas-restore.json', result)
    return ref(folder / 'nas-restore.json')


def main(trial_id):
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    trial = state['trials'][trial_id]
    require(state['lease'] is None and trial['status'] == 'completed' and trial['reflection'].get('pending'), 'framework review requires completed unreviewed batch')
    latest = read_json(OUT / 'framework-batch-latest.json')
    root = Path(latest['root'])
    require(root.parent.name == trial_id, 'framework pointer names another trial')
    contract = read_json(verify_ref(latest['contract_ref'], ROOT))
    workload = read_json(verify_ref(contract['workload_ref'], ROOT))
    rows = read_json(verify_ref(latest['finding']['results_ref'], ROOT))
    index = read_json(verify_ref(latest['finding']['package_index_ref'], ROOT))
    attrs = read_json(verify_ref(latest['finding']['attribution_ref'], ROOT))
    require(len(rows) == 15 and len(index) == 45, 'framework completed scope changed')
    folder = OUT / 'reviews' / trial_id
    require(not folder.exists(), 'framework review already exists')
    folder.mkdir(parents=True)
    shutil.copyfile(__file__, folder / Path(__file__).name)
    restored = restore(ledger, contract, workload, index, folder)
    metrics, assets, failures, blocked = [], [], [], []
    for row in rows:
        did = row['definition_id']
        for result in row['cohorts']:
            cohort = result['cohort']
            common = dict(definition_id=did, window_id=cohort['window_id'], start=cohort['start_date'], end=cohort['end_date'],
                sessions=cohort['expected_return_sessions'], initial_cash=100000., execution_status=result['execution_status'], formal_eligible=False)
            if result['comparisons'] is None:
                blocked.append(dict(**common, source_block=result['source_block']))
                metrics.append(dict(**common, candidate_annual_return=None, normal_four_pass=None, all_controls_pass=None,
                    block_reason=json.dumps(result['source_block'], ensure_ascii=False)))
                continue
            pairs = result['comparisons']
            normal = pairs['deployed']['normal']
            a, b = normal['candidate'], normal['control']
            details = next(r for r in attrs if r['policy'] == did + '/candidate' and r['window_id'] == cohort['window_id'] and r['variant'] == 'normal')
            require(abs(details['attribution']['total_pnl_cny'] - a['total_return'] * 100000.) < 1e-6, 'framework attribution/return mismatch')
            entry = dict(**common, candidate_total_return=a['total_return'], base_total_return=b['total_return'],
                candidate_annual_return=a['annual_return'], base_annual_return=b['annual_return'], annual_gap=normal['annual_return_gap'],
                candidate_volatility=a['annual_volatility'], base_volatility=b['annual_volatility'], candidate_drawdown=a['max_drawdown'],
                base_drawdown=b['max_drawdown'], candidate_sharpe=a['sharpe'], base_sharpe=b['sharpe'],
                double_slippage_gap=pairs['deployed']['cost']['annual_return_gap'], delay_gap=pairs['deployed']['delay']['annual_return_gap'],
                no_confirmation_gap=pairs['no_confirmation']['normal']['annual_return_gap'], inverse_confirmation_gap=pairs['inverse_confirmation']['normal']['annual_return_gap'],
                fees_cny=details['fee_cny'], slippage_cny=details['slippage_cny'], normal_four_pass=result['normal_four_pass'],
                all_controls_pass=result['stress_and_available_controls_pass'], failed_checks=','.join(k for k,v in result['numeric_checks'].items() if not v))
            metrics.append(entry)
            if entry['failed_checks']:
                failures.append(entry)
    for row in attrs:
        attr = row['attribution']
        for symbol, pnl in attr['pnl_cny'].items():
            assets.append(dict(policy=row['policy'], window_id=row['window_id'], variant=row['variant'], symbol=symbol, pnl_cny=pnl,
                fees_cny=attr['fees_cny'].get(symbol, 0.), average_nav_weight=attr['average_nav_weight'].get(symbol, 0.), max_nav_weight=attr['max_nav_weight'].get(symbol, 0.)))
    pd.DataFrame(metrics).to_csv(folder / 'cohort-metrics.csv', index=False, encoding='utf-8')
    pd.DataFrame(assets).to_csv(folder / 'asset-attribution.csv', index=False, encoding='utf-8')
    write_json(folder / 'source-blocks.json', blocked)
    write_json(folder / 'definition-review.json', rows)
    write_json(folder / 'concentration-regimes.json', attrs)
    summary = dict(definitions=15, initial_cash=100000., completed_definition_cohorts=sum(r['completed_cohorts'] for r in rows),
        blocked_definition_cohorts=len(blocked), policy_accounts=latest['finding']['policy_accounts'],
        normal_four_pass_definition_cohorts=sum(r['normal_four_pass_count'] for r in rows),
        all_controls_pass_definition_cohorts=sum(r['stress_and_available_controls_pass_count'] for r in rows), formal_eligible=0,
        execution_ref=latest['finding']['results_ref'], nas_restore_ref=restored, review_code_ref=ref(__file__), boundary=contract['boundary'])
    write_json(folder / 'summary.json', summary)
    report = REPORT / 'framework-funded-review.md'
    require(not report.exists(), 'framework report already exists')
    text = '\n'.join(['# T42历史定义的10万元资金账户复测', '',
        f'15个原定义、17个独立起账窗口、普通／双倍滑点／T+2三条路径。完成{summary["completed_definition_cohorts"]}个候选定义／窗口，另{len(blocked)}个因来源或原特征缺失保留N/A；候选及两类原机制对照共{summary["policy_accounts"]}个审计账户。普通四项通过{summary["normal_four_pass_definition_cohorts"]}个定义／窗口，三路径及全部适用对照通过{summary["all_controls_pass_definition_cohorts"]}个；正式资格0。', '',
        '每个账户以100,000元现金空仓起账，使用原T42形成目标、订单规模、最低订单额、反向交易控制、公司行动和分红支付日收盘到账规则，费用使用统一实际滑点成交额上的佣金合同。逐笔现金、股份、应收分红、来源事件、成交资格和资产损益在保存后独立核对。', '',
        '比较包含来源更正后的实际每日部署Base、现金、原no_confirmation及inverse_confirmation。全部15项原关闭结论及具体失败理由保留；本金、来源、费用及窗口初始化共同影响旧新差异，不能声称差异仅由本金造成。510190的2022-03-02及原特征缺失继续逐窗口阻塞；其他窗口保留带原来源哈希的独立范围准入。', '',
        '预先指定T42-01、T42-14、T42-15的全部策略／控制角色、最长合格历史窗口及合格近期窗口、三条路径，从NAS复制后再次按实际来源重建审计。历史时点和未来确认限制仍保留。', '',
        '逐项[窗口指标](framework-funded-cohort-metrics.csv)及[三路径资产归因](framework-funded-asset-attribution.csv)；NAS完整报告另含逐年贡献、所有原始关闭原因、全部账簿和来源阻塞证据。本报告属于678项总任务的T42子集。', ''])
    report.write_text(text, encoding='utf-8')
    shutil.copyfile(report, folder / report.name)
    for source, name in [('cohort-metrics.csv', 'framework-funded-cohort-metrics.csv'), ('asset-attribution.csv', 'framework-funded-asset-attribution.csv')]:
        shutil.copyfile(folder / source, REPORT / name)
    reflection = dict(trial_id=trial_id, observed=f'All15 T42 definitions: {summary["completed_definition_cohorts"]} completed and{len(blocked)} blocked definition/cohorts; formal0.',
        explanation='Original targets, order policy, corporate-action clocks and original controls with actual independent100000-CNY cash/share accounts.',
        next_action='Continue the remaining frozen678-definition task, retaining every completed gate miss and explicit source block.',
        memory_application='Original15 close decisions and all old/new/source-clock limits remain. No tuning, new mechanism or independent future evidence.',
        asset_attribution=dict(ref=ref(folder / 'asset-attribution.csv')), regime_attribution=dict(ref=ref(folder / 'concentration-regimes.json')),
        bad_windows=dict(ref=ref(folder / 'cohort-metrics.csv'), failed_definition_cohorts=len(failures), source_blocks=blocked),
        concentration=dict(ref=ref(folder / 'concentration-regimes.json')), information_clock=contract['boundary'],
        control_findings=dict(summary=summary, ref=ref(folder / 'cohort-metrics.csv'), roles=['no_confirmation', 'inverse_confirmation', 'deployed', 'cash']),
        failure_boundary=contract['old_new_difference_boundary'], learning_refs=[ref(report), ref(folder / 'summary.json'), ref(folder / 'definition-review.json'), restored])
    write_json(folder / 'reflection.json', reflection)
    bundle = ledger.store.freeze_tree(folder)
    ledger.reflect(read_json(folder / 'reflection.json'))
    for path in [report, REPORT / 'framework-funded-cohort-metrics.csv', REPORT / 'framework-funded-asset-attribution.csv']:
        obj = ledger.store.stage_object(path)
        obj['sources'] = ['quant-research:' + path.relative_to(ROOT).as_posix()]
        ledger.store.register_objects([obj])
    write_json(OUT / 'framework-reviewed-latest.json', dict(trial_id=trial_id, summary=summary, bundle=bundle, report_ref=ref(report)))
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--trial', required=True)
    main(parser.parse_args().trial)
