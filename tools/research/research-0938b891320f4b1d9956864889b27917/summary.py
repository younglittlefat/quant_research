"""FIRE67 reviewer-facing table and final conclusion."""
from quant_research.adapters.storage import read_json, write_json
from study import RUN,OUT,REPORT

ITEMS=[f'FIRE67-{i:02}' for i in range(1,6)]
def pct(x):return f'{100*x:.3f}%'
def pp(x):return f'{100*x:+.3f}'

def main():
    progress=read_json(REPORT/'receipts/task-progress-final.json')
    inv=read_json(REPORT/'receipts/account-inventory.json')
    assert progress['ready'] and (progress['N'],progress['M'],progress['R'])==(5,5,5)
    assert inv['role_paths']==130 and inv['reference_cells_inherited']==1872
    rows=[]
    for item in ITEMS:
        m=read_json(OUT/'analysis'/item/'metrics.json');by={r['role']:r for r in m['roles']};cash={r['role']:r for r in m['cash_bridges']}
        rows.append({'item_id':item,'mechanism':m['name'],'candidate_annual_return':by['candidate']['annual_return'],
          'candidate_volatility':by['candidate']['annual_volatility'],'candidate_drawdown':-by['candidate']['max_drawdown'],
          'control_annual_return':by['control']['annual_return'],'parent_annual_return':by['parent']['annual_return'],
          'reverse_annual_return':by['reverse']['annual_return'],'deployed_base_annual_return':by['base:candidate']['annual_return'],
          'control_gap':m['comparisons']['control']['normal']['annual_return_gap'],
          'parent_gap':m['comparisons']['parent']['normal']['annual_return_gap'],
          'base_gap':m['comparisons']['base:candidate']['normal']['annual_return_gap'],
          'withdrawal_terminal_nav_cny':by['candidate_withdrawal']['terminal_nav_cny'],
          'withdrawal_total_wealth_cny':by['candidate_withdrawal']['total_wealth_cny'],
          'double_cost_withdrawal_total_wealth_cny':by['candidate_withdrawal_cost']['total_wealth_cny'],
          'withdrawal_net_paid_coverage':cash['candidate_withdrawal']['net_paid_coverage'],
          'double_cost_net_paid_coverage':cash['candidate_withdrawal_cost']['net_paid_coverage'],
          'reserve_breach_days':by['candidate_withdrawal']['reserve_breaches'],
          'double_cost_reserve_breach_days':by['candidate_withdrawal_cost']['reserve_breaches'],
          'forced_sales':by['candidate_withdrawal']['forced_sales'],
          'double_cost_forced_sales':by['candidate_withdrawal_cost']['forced_sales'],
          'qualification_eligible':m['qualification']['eligible']})
    assert all(not r['qualification_eligible'] for r in rows)
    assert all(abs(r['deployed_base_annual_return']-rows[0]['deployed_base_annual_return'])<1e-12 for r in rows)
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':67,'N':5,'M':5,'R':5,'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lines=['# FIRE67：五项现金流与执行机制研究','',
      f'中央任务 `{RUN}` 完成五个不同候选、五次100万元原生同cohort完整比较及全部经济复盘，N/M/R=5/5/5。长期参考1872/1872继承、旧参考重算0；正式替代和新认证Base均0，生产未变。','',
      '2022-01-04—2025-12-31，969交易会话、17个60会话形成日，各角色空仓起账。真实部署Base普通净年化16.643%，资产池和日频与本轮候选不同，只作总体机会成本；同池control和parent用于机制判断。各候选完整运行普通、双费、T+2、提款、双费提款及反向账户。','',
      '| 候选 | 普通净年化 | 波动 | 回撤幅度 | 对control/pp | 对parent/pp | 对真实Base/pp |','|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| [{r['item_id']} {r['mechanism']}](candidates/{r['item_id']}/review.md) | {pct(r['candidate_annual_return'])} | {pct(r['candidate_volatility'])} | {pct(r['candidate_drawdown'])} | {pp(r['control_gap'])} | {pp(r['parent_gap'])} | {pp(r['base_gap'])} |")
    lines+=['','五项经济判断：','']
    for r in rows:
        j=read_json(REPORT/'candidates'/r['item_id']/'judgment.json')
        lines.append(f"- [{r['item_id']}](candidates/{r['item_id']}/review.md)：{j['decision']}")
    lines+=['','| 候选 | 提款末NAV/元 | 提款总财富/元 | 双费提款总财富/元 | 净实付提款覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |','|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['item_id']} | {r['withdrawal_terminal_nav_cny']:,.2f} | {r['withdrawal_total_wealth_cny']:,.2f} | {r['double_cost_withdrawal_total_wealth_cny']:,.2f} | {pct(r['withdrawal_net_paid_coverage'])} / {pct(r['double_cost_net_paid_coverage'])} | {r['reserve_breach_days']}/{r['double_cost_reserve_breach_days']} | {r['forced_sales']}/{r['double_cost_forced_sales']} |")
    lines+=['',
      '净实付覆盖=(实际到账股息现金−已发生股息税)/已付提款；卖出本金和应收股息不计。费税已入原生NAV，不重复扣。'+str(inv['role_paths'])+'个角色路径、'+str(inv['unique_account_identities'])+'个唯一账户身份与'+str(inv['physical_manifests'])+'个物理manifest已核。','',
      '收益前原三方向撤回、更正及父审读按原字节保留。FIRE67-04相对纯已付率仅9/17目标形成差，低于原minimum_interventions=12次计数门；不是固定12/17比例，也不等于成交或统计功效。该题reverse是在压力门内取低已付率，extra才取低压力可卖率。实际补储备卖单均为511010国债ETF且成交，未证实改善股票开盘卖出；[04关联更正](candidates/FIRE67-04/review-addendum-v2.md)保留原文并精确说明。历史窗口已暴露，现有修订财报缺首发PIT证书；目标干预、成交、来源发布和统计功效不能互换。105个非Base角色原生参与检查全部通过；[01关联更正](candidates/FIRE67-01/review-addendum-v2.md)亦保留原文。','',
      '[最终冻结计划](plan-v3.md)、[逐项复盘](candidates/)、[指标总表](candidate-summary.json)、[来源阶段续行说明](source-stage-continuation.md)、[中央进度](receipts/task-progress-final.json)、[账户清单](receipts/account-inventory.json)与[最终NAS异目录回读](receipts/archive.json)保留可核。下一次FIRE研究从中央新建task68；本金、生产和原科学门不变。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    conclusion=('FIRE67 completed five distinct native CNY1m same-cohort comparisons and five economic reviews, N/M/R=5/5/5, with 1872 inherited reference cells and no reference recomputation. '
      +' '.join(f"{r['item_id']}: {read_json(REPORT/'candidates'/r['item_id']/'judgment.json')['decision']}" for r in rows)
      +' FIRE67-04 observed 9 of 17 formation target differences against paid-yield control, below frozen minimum_interventions=12 count; its reverse is low paid yield within the gate, while extra is low stress sellability. All observed reserve-refill sell orders used 511010 government ETF and filled, so improved stressed stock selling is unproved. '
      +' All five fail original formal qualification, including switching against deployed Base; current vendor vintage lacks certified first PIT and cohort is historically viewed. '
      +' Pretarget source/target checks, original failed probes, native accounts and raw stdout/stderr remain available. '
      +' No formal replacement/new certified Base or production change; next FIRE round requires a new task68.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE67 summary and closeout conclusion written',flush=True)

if __name__=='__main__':main()
