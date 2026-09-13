"""Review every completed definition without changing the frozen capital study."""
from pathlib import Path
import argparse
import json
import zipfile

from quant_research.adapters.storage import read_json,write_json,json_value
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require,verify_ref
from trend_history_inventory import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
REPORT=ROOT/'reports/trend-history-capital-v1'


def percent(value):return f'{value*100:.3f}%' if value is not None else 'N/A'
def ratio(value):return f'{value:.3f}' if value is not None else 'N/A'


def main(batch):
    latest=read_json(OUT/('batch-'+batch+'-latest.json'));root=Path(latest['root']);trial=root.parent.name
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=ledger.status()['state']
    require(state['lease'] is None and state['trials'][trial]['status']=='completed','review requires a completed batch')
    rows=read_json(root/'definition-results.json');details=[]
    for row in rows:
        with zipfile.ZipFile(verify_ref(row['package_ref'],ROOT)) as archive:
            asset=json.loads(archive.read('full_supported/asset-attribution.json'))
            years=json.loads(archive.read('full_supported/calendar-year-attribution.json'))
        full=next(c for c in row['cohorts'] if c['cohort']['window_id']=='full_supported')
        pair=full['comparisons']['deployed']['normal'];bad=[]
        for c in row['cohorts']:
            failed=[k for k,v in c['numeric_checks'].items() if not v]
            if failed:bad.append({'cohort_id':c['cohort']['window_id'],'failures':failed,
                'annual_return_gap':c['comparisons']['deployed']['normal']['annual_return_gap']})
        worst=min(row['cohorts'],key=lambda c:c['comparisons']['deployed']['normal']['annual_return_gap'])
        pnl=sorted(asset['pnl_cny'].items(),key=lambda kv:kv[1],reverse=True)
        exposure=sorted(asset['average_nav_weight'].items(),key=lambda kv:kv[1],reverse=True)
        details.append({'definition_id':row['definition_id'],'normal_four_pass_count':row['normal_four_pass_count'],
            'stress_and_available_controls_pass_count':row['stress_and_available_controls_pass_count'],
            'full_normal':pair,'full_account_metrics':row['full_account_metrics'],
            'bad_windows':bad,'worst_return_gap_cohort':worst['cohort']['window_id'],
            'asset_attribution':{'largest_pnl':pnl[:3],'smallest_pnl':list(reversed(pnl[-3:])),
                'total_pnl_cny':asset['total_pnl_cny'],'daily_accounting_residual':asset['max_daily_nav_attribution_error']},
            'calendar_year_attribution_cny':{year:sum(v.values()) for year,v in years.items()},
            'concentration':{'largest_average_nav_weights':exposure[:3],
                'top3_average_nav_weight_sum':sum(v for _,v in exposure[:3]),
                'maximum_single_asset_nav_weight':max(asset['max_nav_weight'].values(),default=0.)},
            'original_clock_defects':row['original_information_clock_defects'],
            'control_findings':{'matched_gross_normal_return_gap':full['comparisons']['matched_gross']['normal']['annual_return_gap'],
                'cash_normal_return_gap':full['comparisons']['control:cash']['normal']['annual_return_gap'],
                'versus_T22_candidate_normal_return_gap':full['comparisons']['candidate']['normal']['annual_return_gap'],
                'old_mechanism_controls':'Not fully replayed by this target archive; retain original failures. No valid mechanism promotion.'},
            'results_ref':ref(root/'definitions'/(row['definition_id']+'.json')),'package_ref':row['package_ref'],
            'formal_eligible':False})
    REPORT.mkdir(parents=True,exist_ok=True);path=REPORT/(batch+'-review.json')
    body={'trial_id':trial,'execution_status':'completed_and_audited','definitions':details,
        'unique_accounts':latest['finding']['unique_accounts'],'cohorts_per_definition':15,
        'native_formula_changed':False,'capital_only_change':False,'initial_cash':100000.,
        'original_selection_count':678,'formal_eligible':0,'parent_bundle':latest['bundle'],
        'boundary':'All results are selected-sample historical diagnostics. Native frozen weights, symbol priority and1000CNY tickets are retained; raw quotes, official corporate actions and coherent cash/share accounts are explicit accounting/source normalizations. Original controls, unknown history and future-availability/first-vintage restrictions remain. Two recent cohorts and other historical policy categories remain pending.'}
    body=json_value(body)
    if path.exists():require(read_json(path)==body,'existing economic review differs; preserve the earlier version')
    else:write_json(path,body)
    lines=[f'# 历史潜力策略10万元复测：{batch}',
        '',f'中心试验 `{trial}` 已完成 {len(rows)} 个候选、15 个独立起账窗口和 {latest["finding"]["unique_accounts"]} 个唯一候选／对照账户。全部现金、份额和净值审计通过。正式替代资格为0。',
        '', '各窗口从10万元现金、空持仓开始，沿用原目标公式、信号日历、1000元最小订单及原标的顺序。行情、公司行动及账户核算的修正另行标记，因此旧原生结果与本轮差异不能全部归因于本金。',
        '', '| 候选 | 全窗口年化 | 波动率 | 最大回撤 | Sharpe | 普通四项通过 | 压力及现有对照通过 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for d in details:
        m=d['full_normal']['candidate']
        lines.append(f'| {d["definition_id"]} | {percent(m["annual_return"])} | {percent(m["annual_volatility"])} | {percent(m["max_drawdown"])} | {ratio(m["sharpe"])} | {d["normal_four_pass_count"]}/15 | {d["stress_and_available_controls_pass_count"]}/15 |')
    base=details[0]['full_normal']['control']
    lines += ['',f'实际每日Base同窗口：年化 {percent(base["annual_return"])}，波动率 {percent(base["annual_volatility"])}，最大回撤 {percent(base["max_drawdown"])}，Sharpe {ratio(base["sharpe"])}。',
        '', '普通四项及压力门槛沿用原中心合同；现有对照含现金、同总仓位等权和4个冻结母策略。旧反向／时滞／置换等机制对照未完整重放，不得把当前数值通过计为机制验证或正式晋级。',
        '', '逐项资产、日历年、坏窗口及集中度归因见同名JSON。两段近期窗口和其他历史类别仍待完成；本表不是全lane排名。',
        '', f'中央发现入口：`quant-research storage source --name quant-research:reports/trend-history-capital-v1/{batch}-review.json`。']
    markdown=REPORT/(batch+'-review.md');markdown.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    objects=[]
    for source in [path,markdown,*[verify_ref(d['results_ref'],ROOT) for d in details]]:
        obj=ledger.store.stage_object(source)
        alias='quant-research:'+source.relative_to(ROOT).as_posix()
        obj['sources']=[alias];objects.append(obj)
    ledger.store.register_objects(objects)
    summary={'definitions':len(details),'all15_normal_four_pass':sum(d['normal_four_pass_count']==15 for d in details),
        'all15_stress_and_available_controls_pass':sum(d['stress_and_available_controls_pass_count']==15 for d in details),
        'formal_eligible':0,'review_ref':ref(path),'report_ref':ref(markdown)}
    ledger.reflect({'trial_id':trial,'observed':f'{len(details)} candidates and all{latest["finding"]["unique_accounts"]} unique accounts completed; every cohort and failed gate retained.',
        'explanation':'Capital and minimum tickets change realized exposure; official accounting normalization also changes old headlines. A strong full-window value does not remove bad windows, concentration or original control failures.',
        'next_action':'Complete the remaining already-selected historical capital definitions and the unresolved source/funding horizons; do not tune from this batch.',
        'memory_application':'Keep original negatives, failed32 startup, sample overlaps, native capital identities and all current failed checks. No new independent mechanism or future confirmation.',
        'asset_attribution':{'review_ref':ref(path),'definitions_with_reconciled_daily_asset_pnl':len(details)},
        'regime_attribution':{'review_ref':ref(path),'scope':'All15 cohorts plus calendar-year PnL; overlapping windows are not independent evidence.'},
        'bad_windows':{d['definition_id']:{'failed_cohorts':len(d['bad_windows']),'worst_return_gap_cohort':d['worst_return_gap_cohort']} for d in details},
        'concentration':{'review_ref':ref(path),'scope':'Per-definition top3 averageNAV weights, max single-asset NAV weight and PnL contributors.'},
        'information_clock':'Frozen historical targets retain original future-open availability masks and first-vintage uncertainty; no prospective eligibility.',
        'control_findings':summary,
        'failure_boundary':'No candidate obtains formal qualification. Native mechanism controls and recent horizons remain incomplete, and whole-lane ranking is pending.',
        'learning_refs':[ref(path),ref(markdown),latest['bundle']]})
    direction=state['trials'][trial]['direction_id']
    ledger.converge({'direction_id':direction,'verdict':'inconclusive','reason':'Completed this fixed historical capital batch; original source/control qualification remains insufficient.',
        'failure_boundary':'A historical numerical result cannot create prospective evidence or close missing mechanism controls.',
        'reopen_condition':'Only untested registered historical definitions/cohorts or explicit source/execution repairs; no parameter tuning.',
        'next_action':'Continue the remaining frozen capital campaign and source/funding reconstruction.'})
    print(json.dumps(summary),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--batch',required=True);main(parser.parse_args().batch)
