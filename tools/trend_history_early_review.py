"""Review every early funded result and independently reconstruct NAS samples."""
from pathlib import Path
import argparse
import json
import shutil
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require,verify_ref
from trend_early_definitions import file_ref,read_reference
from trend_early_account import audit_native
from trend_family_audit import audit_family
from trend_funded_packages import load_book,audit_aggregate
from trend_history_early_portfolios import native_specs,funded_mappings,child_key

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
REPORT=ROOT/'reports/trend-history-capital-v1'


def restore_samples(ledger,contract,workload,gate,portfolios,sleeves,folder):
    records=workload['records'];samples=[next(r for r in records if not r['allocation_policy'])]
    for kind in ['relative_momentum_drawdown_switch','northbound_flow_regime_switch']:
        samples.append(next(r for r in records if r['allocation_policy'] and r['allocation_policy']['policy_type']==kind))
    source_map={s['symbol']:s for s in workload['sources']};events=read_reference(workload['events_ref']);receipts=[]
    flow_scopes={r['cohort']['window_id']:r for r in read_reference(gate['family_flow_scopes_ref'])['records']}
    for record in samples:
        did=record['definition_id'];cid=gate['ready_definition_cohorts'][did][0]
        cohort=next(c for c in contract['cohorts'] if c['window_id']==cid)
        labels=['candidate','buy_hold']
        if len(record['components'])>1:labels.append('funding_matched_hold')
        if record['allocation_policy']:labels.append('static_allocation')
        for label in labels:
            result=portfolios[did+':'+label];nas=ledger.store.resolve(result['archived_package_ref']['sha256'])
            require(file_ref(nas)['sha256']==result['package_ref']['sha256'],'NAS portfolio hash mismatch')
            # A local restoration from the NAS bytes demonstrates that the
            # independently read package is sufficient for the same audit.
            restored=folder/(did+'-'+label+'.zip');shutil.copyfile(nas,restored)
            require(file_ref(restored)['sha256']==result['package_ref']['sha256'],'Restored portfolio bytes differ')
            with zipfile.ZipFile(restored) as archive:
                for variant in ['normal','cost','delay']:
                    tables,entry=load_book(archive,cid,variant)
                    if label=='candidate' and record['allocation_policy']:
                        specs=native_specs(record,workload);flow=None
                        if record['allocation_policy']['policy_type']=='northbound_flow_regime_switch':
                            flow=pd.read_parquet(verify_ref(flow_scopes[cid]['state_ref'],ROOT)).set_index('trade_date')
                            flow.index=pd.to_datetime(flow.index).strftime('%Y-%m-%d')
                        checked=audit_family(tables,specs,flow_state=flow)
                    else:
                        role={'candidate':'static_native','static_allocation':'static_allocation_control'}.get(label,label)
                        kind='hold' if label in ['buy_hold','funding_matched_hold'] else 'native';books=[]
                        for mapping in funded_mappings(record,role):
                            child=sleeves[kind+':'+child_key(mapping,role)]
                            child_path=ledger.store.resolve(child['archived_package_ref']['sha256'])
                            require(file_ref(child_path)['sha256']==child['package_ref']['sha256'],'NAS funded child hash differs')
                            with zipfile.ZipFile(child_path) as child_archive:book,child_entry=load_book(child_archive,cid,variant)
                            source=source_map[mapping['symbol']]
                            quotes=pd.read_parquet(verify_ref(source['quotes_ref'],ROOT));signal=pd.read_parquet(verify_ref(source['signal_ref'],ROOT))
                            actions=[e for e in events if e['symbol']==mapping['symbol']]
                            require(audit_native(book,quotes,actions,signal)==child_entry['audit'],'NAS child reconstruction differs')
                            books.append((mapping['component_id']+'|'+mapping['symbol'],book))
                        checked=audit_aggregate(tables,books)
                    require(checked==entry['audit'],'Restored portfolio accounting differs')
                    receipts.append(dict(definition_id=did,role=label,cohort=cohort,variant=variant,
                        tables=len(tables),audit=checked,restored_ref=file_ref(restored),nas_ref=result['archived_package_ref']))
    write_json(folder/'nas-restore.json',dict(status='passed',accounts=len(receipts),tables=sum(r['tables'] for r in receipts),records=receipts))
    return file_ref(folder/'nas-restore.json')


def main(trial_id):
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=ledger.status()['state'];trial=state['trials'][trial_id]
    require(state['lease'] is None and trial['status']=='completed' and trial['reflection'].get('pending'),'Review requires the completed unreviewed early batch')
    latest=read_json(OUT/'early-batch-latest.json');root=Path(latest['root'])
    require(root.parent.name==trial_id,'Latest early execution is another trial')
    contract=read_reference(latest['contract_ref']);gate=read_reference(contract['execution_admission_ref']);workload=read_reference(contract['workload_ref'])
    rows=read_reference(latest['finding']['results_ref']);require(len(rows)==130,'Early result scope changed')
    portfolios=read_reference(latest['finding']['portfolio_index_ref']);sleeves=read_reference(latest['finding']['sleeve_index_ref'])
    review=OUT/'reviews'/trial_id;require(not review.exists(),'Early review already exists');review.mkdir(parents=True)
    shutil.copyfile(__file__,review/Path(__file__).name)
    restored_ref=restore_samples(ledger,contract,workload,gate,portfolios,sleeves,review)
    table=[];asset=[];bad=[];concentration=[];definitions=[]
    for row in rows:
        did=row['definition_id'];definitions.append(dict(definition_id=did,completed_cohorts=row['completed_cohorts'],blocked_cohorts=row['blocked_cohorts'],
            normal_four_pass_count=row['normal_four_pass_count'],all_available_controls_pass_count=row['stress_and_available_controls_pass_count'],
            original_metrics=row['original_metrics'],old_new_difference_boundary=row['old_new_difference_boundary'],package_ref=row['package_ref'],formal_eligible=False))
        for result in row['cohorts']:
            cohort=result['cohort'];base=dict(definition_id=did,window_id=cohort['window_id'],start=cohort['start_date'],end=cohort['end_date'],
                sessions=cohort['expected_return_sessions'],execution_status=result['execution_status'],initial_cash=100000.,formal_eligible=False)
            if result['comparisons'] is None:
                table.append(dict(base,blocked_reason='; '.join(result['reasons']),candidate_annual_return=None,
                    normal_four_pass=None,all_available_controls_pass=None))
                continue
            normal=result['comparisons']['deployed']['normal'];a,b=normal['candidate'],normal['control']
            failed=[k for k,v in result['numeric_checks'].items() if not v]
            detail=result['account_summary']['variants']['normal'];attr=detail['attribution']
            require(abs(attr['total_pnl_cny']-a['total_return']*100000.)<1e-6,'Early attribution and return differ')
            metric=dict(base,candidate_total_return=a['total_return'],base_total_return=b['total_return'],
                candidate_annual_return=a['annual_return'],base_annual_return=b['annual_return'],annual_gap=normal['annual_return_gap'],
                candidate_volatility=a['annual_volatility'],base_volatility=b['annual_volatility'],
                candidate_drawdown=abs(a['max_drawdown']),base_drawdown=abs(b['max_drawdown']),candidate_sharpe=a['sharpe'],base_sharpe=b['sharpe'],
                cost_annual_gap=result['comparisons']['deployed']['cost']['annual_return_gap'],
                delay_annual_gap=result['comparisons']['deployed']['delay']['annual_return_gap'],
                same_pool_hold_gap=result['comparisons']['buy_hold']['normal']['annual_return_gap'],
                funding_matched_hold_gap=result['comparisons'].get('funding_matched_hold',{}).get('normal',{}).get('annual_return_gap'),
                static_allocation_gap=result['comparisons'].get('static_allocation',{}).get('normal',{}).get('annual_return_gap'),
                candidate_fees_cny=detail['total_fees_cny'],average_gross=sum(attr['average_nav_weight'].values()),
                normal_four_pass=result['normal_four_pass'],all_available_controls_pass=result['stress_and_available_controls_pass'],failed_checks=','.join(failed))
            table.append(metric)
            if failed:bad.append(metric)
            for symbol,pnl in attr['pnl_cny'].items():asset.append(dict(definition_id=did,window_id=cohort['window_id'],symbol=symbol,
                pnl_cny=pnl,fees_cny=attr['fees_cny'].get(symbol,0.),average_nav_weight=attr['average_nav_weight'].get(symbol,0.),
                max_nav_weight=attr['max_nav_weight'].get(symbol,0.)))
            largest=sorted(attr['pnl_cny'].items(),key=lambda p:p[1],reverse=True)[:3]
            concentration.append(dict(definition_id=did,window_id=cohort['window_id'],largest_positive_asset_pnl=largest,
                total_pnl_cny=attr['total_pnl_cny'],calendar_year_attribution=detail['calendar_year_attribution']))
    frame=pd.DataFrame(table);frame.to_csv(review/'cohort-metrics.csv',index=False,encoding='utf-8')
    pd.DataFrame(asset).to_csv(review/'asset-attribution.csv',index=False,encoding='utf-8')
    write_json(review/'definition-review.json',definitions);write_json(review/'concentration-regimes.json',concentration)
    completed=frame[frame.execution_status.eq('completed_and_audited')];blocked=frame[~frame.execution_status.eq('completed_and_audited')]
    require(len(completed)==2182 and len(blocked)==28 and len(frame)==2210,'Early definition/cohort coverage differs')
    summary=dict(definitions=130,cohorts=17,paths=3,completed_definition_cohorts=len(completed),source_blocked_definition_cohorts=len(blocked),
        normal_four_pass_definition_cohorts=int(completed.normal_four_pass.sum()),all_available_controls_pass_definition_cohorts=int(completed.all_available_controls_pass.sum()),
        formal_eligible=0,initial_cash=100000.,execution_ref=latest['finding']['results_ref'],nas_restore_ref=restored_ref,review_code_ref=file_ref(__file__),
        scope='Original130 early definitions only; capital, funded aggregation, source, requested/effective native parameter and terminal differences jointly affect old/new comparisons.')
    write_json(review/'summary.json',summary)
    report=REPORT/'early-funded-review.md';require(not report.exists(),'Early report already exists')
    lines=['# 早期趋势定义的10万元资金账户复测','',
        f'130个原定义覆盖17个独立起账窗口、三条执行路径。已完成2182个定义／窗口的6546个候选账户；另28个定义／窗口的84条路径因北向净流量来源问题保持N/A。普通四项通过{summary["normal_four_pass_definition_cohorts"]}/2182，三路径及全部适用对照通过{summary["all_available_controls_pass_definition_cohorts"]}/2182；正式替代资格0。','',
        '每个组合本金100,000元，按原家族比例、原标的池分配独立资金。实际原生策略在该窗口观测条上重新预热并形成订单；整手、最低佣金、可用现金、分红拆份、已知停牌和T+2均进入账目。七个动态组合执行真实资金调拨，并按份额变化计算组件状态。组合净值由人民币账目相加后归一，不使用旧收益率平均值。','',
        '共同对照来自已复盘的来源更正Base。每个定义另有原标的池的等资金买入持有对照；35个多家族组合额外保留同家族拆资持有对照，七个动态组合另有固定家族比例的原生账户。所有候选及对照的逐笔账目均在序列化后审计；指定静态、相对状态和北向状态账户及对照再次从NAS恢复重审。','',
        '原结果使用的资金、归一化均值、共同截短价格窗口、末尾强制平仓和原生代码身份不完全等同。原指标及证据逐项保留，不能把新旧收益差全部归因于本金。当前恢复了CLI实际生效参数；原运行未保存每个策略的历史代码哈希，因此本次保留明确的当前代码诊断身份，不授予原历史策略复刻或首发时点资格。','',
        '四个北向切换定义各有七个窗口阻塞：2024年披露规则变更后，现有字段不再具备原净流量意义，另有2024-07-08分项不相加问题。阻塞账户没有收益或零值代理，既有早期合格窗口继续独立评价。','',
        '全范围逐项结果：[窗口指标CSV](early-funded-cohort-metrics.csv)；[资产损益与费用CSV](early-funded-asset-attribution.csv)。旧数值、失败门槛、逐年资产贡献及原来源差异见NAS完整定义报告。本报告覆盖早期130项，其他类别和近期原公式延展按678项总任务索引继续处理。','']
    report.write_text('\n'.join(lines),encoding='utf-8');shutil.copyfile(report,review/report.name)
    for source,name in [('cohort-metrics.csv','early-funded-cohort-metrics.csv'),('asset-attribution.csv','early-funded-asset-attribution.csv')]:shutil.copyfile(review/source,REPORT/name)
    reflection=dict(trial_id=trial_id,observed=f'130 early definitions:2182 completed and28 source-blocked definition/cohorts; normal{summary["normal_four_pass_definition_cohorts"]}, all available controls{summary["all_available_controls_pass_definition_cohorts"]}, formal0.',
        explanation='Funded original-pool and family sleeves preserve currency, fees, native state and actual transfers. Old pooled-average metrics, final liquidation and missing historical native code identities prevent a pure capital attribution.',
        next_action='Continue the remaining frozen678-definition task; retain every early numerical failure and source block without retuning.',
        memory_application='Same selected mechanisms and already-viewed overlapping cohorts. Source/interface success does not repair original clock/vintage qualification or create prospective evidence.',
        asset_attribution=dict(ref=file_ref(review/'asset-attribution.csv')),regime_attribution=dict(ref=file_ref(review/'concentration-regimes.json')),
        bad_windows=dict(ref=file_ref(review/'cohort-metrics.csv'),failed_definition_cohorts=len(bad),source_blocks=blocked.to_dict(orient='records')),
        concentration=dict(ref=file_ref(review/'concentration-regimes.json')),
        information_clock='Native signals restart on cohort observations and execute at fixedT+1/T+2; confirmed opening halts forbid signed buy/sell fills. First-release vintages and original per-strategy hashes remain unqualified.',
        control_findings=dict(summary=summary,ref=file_ref(review/'cohort-metrics.csv'),original_pool_control=workload['original_control_proof']),
        failure_boundary='No formal replacement. Source blocks remainN/A; completed poor returns, risk increases and control misses remain economic failures. Historical old/new differences are not a pure cash experiment.',
        learning_refs=[file_ref(report),file_ref(review/'summary.json'),file_ref(review/'definition-review.json'),restored_ref])
    write_json(review/'reflection.json',reflection);bundle=ledger.store.freeze_tree(review);ledger.reflect(reflection)
    for path in [report,REPORT/'early-funded-cohort-metrics.csv',REPORT/'early-funded-asset-attribution.csv']:
        obj=ledger.store.stage_object(path);obj['sources']=['quant-research:'+path.relative_to(ROOT).as_posix()];ledger.store.register_objects([obj])
    write_json(OUT/'early-reviewed-latest.json',dict(trial_id=trial_id,summary=summary,bundle=bundle,report_ref=file_ref(report)))
    print(json.dumps(summary),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--trial',required=True);args=parser.parse_args();main(args.trial)
