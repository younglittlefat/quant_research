"""Add native TrendAccount summary-v2 corrections without rewriting v1 or accounts."""
from pathlib import Path
import argparse
import json
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.delivery import inspect_comparison
from quant_research.continuity.session import reference, load_session, economic_review, record_delivery, task_progress
from quant_research.continuity.contracts import require
from workflow import context, trial_name, MODELS


def main(workspace, model):
    root, out, report, ledger = context(workspace)
    require(model in ('relief_direction', 'range_consensus'), 'only frozen v1 reviews need correction')
    body, _, _ = load_session(ledger)
    state = ledger.status()['state']
    trial_id = trial_name(model)
    trial = state['trials'][trial_id]
    spec = next(s for s in body['comparisons'] if s.get('trial_id') == trial_id)
    observed, _, _ = inspect_comparison(spec, body, state, root)
    summary = observed['account_summary']
    require(summary['version'] == 2 and observed['complete'], 'native v2 summary unavailable')
    old_human = report/'candidates'/model/'review.md'
    old_machine = out/'candidates'/model/'economic-review.json'
    old = read_json(old_machine)
    require(old['summary_version'] == 1, 'preserved predecessor was not v1')
    candidate = summary['roles']['candidate:normal']['periods']
    parent = summary['roles']['control:direct_parent:normal']['periods']
    gaps = summary['differences']['control:direct_parent:normal']
    core = read_json(out/'candidates'/model/'economic-analysis.json')
    new_dir = report/'candidates'/model
    correction = out/'candidates'/model/'summary-v2-correction.json'
    machine_out = out/'candidates'/model/'economic-review-v2.json'
    human_out = new_dir/'summary-v2-correction.md'
    def pct(x): return f'{100*x:.3f}%'
    def top_actual(period):
        symbols = trial['candidate']['config']['symbols']
        return sorted(((s, period['asset_pnl_cny'].get(s, 0.)) for s in symbols), key=lambda x: x[1], reverse=True)[:3]
    lines = [f'# {MODELS[model][0]}：原生账户摘要v2更正', '',
             f'原完整复盘为 [v1 review](review.md)，v1机器原件 `{reference(old_machine)["sha256"]}`，保留不改。'
             '公共只读摘要v1未识别TrendAccount原生cash_after/positions/PnL字段；摘要v2在同一批原账户上读回，未重算策略、未更改trial/目标/费用或资格。',
             '', '## 全cohort与新规则执行期', '',
             '| 期间 | 会话 | 候选平均实仓 | 候选平均现金 | 直接父平均实仓 | 直接父平均现金 | 候选减父现金 |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for key, label in [('full_cohort','全cohort'), ('new_rule','新规则执行期，原账户非独立起账')]:
        c, p, g = candidate[key], parent[key], gaps[key]
        lines.append(f'| {label} {c["start"]}—{c["end"]} | {c["sessions"]} | {pct(c["mean_invested_weight"])} | {pct(c["mean_cash_weight"])} | {pct(p["mean_invested_weight"])} | {pct(p["mean_cash_weight"])} | {pct(g["mean_cash_weight_gap"])} |')
    c, p = candidate['full_cohort'], parent['full_cohort']
    c_rec = 1-c['mean_invested_weight']-c['mean_cash_weight']
    p_rec = 1-p['mean_invested_weight']-p['mean_cash_weight']
    lines += ['', f'现金为逐日 `daily_account.cash_after / reported_nav` 均值；实仓为逐日 `positions.market_value / reported_nav` 均值，分母含零持仓日。'
             f'旧报告“未投资比例=1−实仓”包含应收项，严格现金比例须按v2读取：候选{pct(c["mean_cash_weight"])}，父项{pct(p["mean_cash_weight"])}；'
             f'其均值差额中的应收比例约为候选{pct(c_rec)}、父项{pct(p_rec)}。期末原生余额：'
             f'候选现金{c["native_account_end_balances"]["cash_after"]:.2f}元、持仓{c["native_account_end_balances"]["market_value"]:.2f}元、NAV{c["native_account_end_balances"]["reported_nav"]:.2f}元。',
             '', '## 损益、费用与判断', '',
             '候选实际七ETF净贡献前三项：'+'、'.join(f'{s} {v:.2f}元' for s,v in top_actual(c))+'。'
             f'显式佣金{c["native_order_totals"]["cost"]:.2f}元，滑点{c["native_order_totals"]["slippage_cost"]:.2f}元已嵌入成交价，不再次从净损益扣除；'
             f'公司行动现金{c["native_separate_flows"].get("corporate_actions.cash_paid",0.):.2f}元按原生账表处理。',
             f'全期候选对直接父资产贡献差最大绝对占比{pct(gaps["full_cohort"]["largest_absolute_pnl_gap_share"])}（按绝对净贡献差分母，并非增量利润份额）。'
             'ETF资产分类原件未提供，v2明确标unknown，不能据此做资产类别归因。',
             f'原普通收益/风险和三执行路径、直接父及强父比较见旧复盘；固定评价 `{trial["outcome"]["status"]}`，原资格失败维持。'
             'v2只纠正现金、原生贡献和费用读数。']
    text='\n'.join(lines)+'\n'
    if human_out.exists():
        require(human_out.read_text(encoding='utf-8')==text,'preserve prior correction report')
    else:
        human_out.write_text(text, encoding='utf-8')
    evidence={'trial_id':trial_id,'parent_mechanism':trial['direction_id'],
        'old_human_ref':reference(old_human),'old_machine_ref':reference(old_machine),
        'evaluation_ref':trial['evaluation_ref'],'summary_version':2,
        'new_report_ref':reference(human_out),'summary_check':{'candidate_full_cash':c['mean_cash_weight'],
        'parent_full_cash':p['mean_cash_weight'],'candidate_full_invested':c['mean_invested_weight'],
        'parent_full_invested':p['mean_invested_weight'],'new_rule_sessions':candidate['new_rule']['sessions']},
        'previous_review_retained':True,'new_accounts_computed':0}
    write_json(correction, evidence)
    analysis=dict(old['analysis'])
    analysis['cost_and_exposure'] += f' 摘要v2同一原账户现金均值：候选{pct(c["mean_cash_weight"])}、直接父{pct(p["mean_cash_weight"])}；实仓{pct(c["mean_invested_weight"])}对{pct(p["mean_invested_weight"])}。旧1−实仓是含应收的未投资比例，不等于严格现金。滑点已嵌入成交价，佣金分列不重复扣。'
    analysis['decision'] += ' 本次v2只读更正见summary-v2-correction.md；原v1字节保留，科学资格与组合结论不变。'
    binding = economic_review(ledger, trial_id=trial_id, report_ref=reference(human_out),
        analysis=analysis, evidence_refs=[reference(correction), reference(old_machine), reference(old_human)],
        output=machine_out)
    require(read_json(machine_out)['summary_version']==2,'new review is not v2')
    record_delivery(ledger, item_id=trial_id+'-SUMMARY-V2', classification='variant', status='completed',
        trial_id=trial_id, result_ref=reference(correction), economic_review_ref=binding)
    progress=task_progress(ledger)
    write_json(out/'candidates'/model/'progress-after-v2.json',progress)
    print(json.dumps({'trial_id':trial_id,'review_v2_ref':binding,'N':progress['N'],'M':progress['M'],'R':progress['R']},ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--workspace',required=True);parser.add_argument('--model',required=True)
    args=parser.parse_args();main(args.workspace,args.model)
