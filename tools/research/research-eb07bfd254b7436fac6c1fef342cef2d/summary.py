"""Write the FIRE58 delivery summary from native account reviews."""
from quant_research.adapters.storage import read_json, write_json
from study import OUT, REPORT, RUN

ITEMS=[f'FIRE58-{i:02}' for i in range(1,6)]
PARENTS={
 'FIRE58-01':'FIRE56-02付款挑战准入',
 'FIRE58-02':'同源池新增会计毛利',
 'FIRE58-03':'同源池货币资金/资产',
 'FIRE58-04':'同源池经营现金流/资产',
 'FIRE58-05':'同源池CFO增量/旧资产',
}
def pct(v):return f'{100*v:.3f}%'
def pp(v):return f'{100*v:+.3f}'

def main():
    metrics=[read_json(OUT/'analysis'/i/'metrics.json') for i in ITEMS]
    progress=read_json(REPORT/'receipts/task-progress-final.json')
    inventory=read_json(REPORT/'receipts/account-inventory.json')
    assert progress['ready'] and (progress['N'],progress['M'],progress['R'])==(5,5,5)
    assert inventory['role_paths']==105 and inventory['reference_cells_inherited']==1872
    rows=[]
    for m in metrics:
        by={r['role']:r for r in m['roles']};c=by['candidate'];w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost']
        q=m['comparisons'];cash=m['cash_bridges']
        rows.append({'item_id':m['item_id'],'mechanism':m['name'],'candidate_annual_return':c['annual_return'],
            'candidate_volatility':c['annual_volatility'],'candidate_drawdown':c['max_drawdown'],
            'control_annual_return':by['control']['annual_return'],'parent_annual_return':by['parent']['annual_return'],
            'deployed_base_annual_return':by['base:candidate']['annual_return'],
            'control_gap':q['control']['normal']['annual_return_gap'],
            'parent_gap':q['parent']['normal']['annual_return_gap'],
            'base_gap':q['base:candidate']['normal']['annual_return_gap'],
            'withdrawal_terminal_nav_cny':w['terminal_nav_cny'],
            'withdrawal_total_wealth_cny':w['total_wealth_cny'],
            'double_cost_withdrawal_terminal_nav_cny':wc['terminal_nav_cny'],
            'double_cost_withdrawal_total_wealth_cny':wc['total_wealth_cny'],
            'withdrawal_net_paid_coverage':cash[0]['net_paid_coverage'],
            'double_cost_net_paid_coverage':cash[1]['net_paid_coverage'],
            'reserve_breach_days':w['reserve_breaches'],
            'double_cost_reserve_breach_days':wc['reserve_breaches'],
            'forced_sales':w['forced_sales'],'double_cost_forced_sales':wc['forced_sales'],
            'qualification_eligible':m['qualification']['eligible'],
            'economic_review':str(REPORT/'candidates'/m['item_id']/'review.md')})
    assert not any(r['qualification_eligible'] for r in rows)
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':58,'N':5,'M':5,'R':5,
        'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lead=['# FIRE58：收入资本准入、实收与现金义务','',
      f'中央任务 `{RUN}`：5个不同候选、5次完整同 cohort 原生比较、5项逐项经济复盘，N/M/R=5/5/5。长期参考1872/1872格原样继承并复核，旧参考重算0。正式替代0、新认证Base0；生产和部署每日Base不变。','',
      '同 cohort 为2022-01-04—2025-12-31，969会话，100万元空仓起账，17个每60会话形成日。候选/控制/parent/reverse均50%股票、35%与15%两只国债ETF；真实部署Base每日carry、资产池与权重不同。每项有普通、双费、T+2、提款、双费提款的真实订单、持仓、现金、NAV。以下为扣已发生费税的净年化；回撤列幅度。','',
      '| 候选 | 净年化 | 波动 | 回撤 | 对同源控制/pp | 对parent/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for m,r in zip(metrics,rows):
        lead.append(f"| [{r['item_id']} {r['mechanism']}](candidates/{r['item_id']}/review.md) | {pct(r['candidate_annual_return'])} | {pct(r['candidate_volatility'])} | {pct(-r['candidate_drawdown'])} | {pp(r['control_gap'])} | {pp(r['parent_gap'])} | {pp(r['base_gap'])} |")
    lead += ['',
      '01统一盈利门与合法价格补位较两近邻规则分别+1.215pp/+0.345pp，但较真实Base-7.869pp；2022-04-07只有3个收入名、价格信号补至7名，补位对收益的单独贡献**未被识别**。02客户实收增量败给销售与新增会计毛利。03货币资金/到期义务虽胜两正序参照，但反向排序更强，机制方向未获负控支持。04职工税费实付后收款局部余量胜两近邻参照，但较Base-11.130pp且提款财富、风险门失败。05收付差增量败给两近邻，提款账户22日储备不足。五项均未过原资格函数；来源首发PIT与未来独立样本缺证。','',
      '| 候选 | 提款末NAV/元 | NAV+已付提款财富/元 | 双费提款末NAV/财富/元 | 净实付覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lead.append(f"| {r['item_id']} | {r['withdrawal_terminal_nav_cny']:,.2f} | {r['withdrawal_total_wealth_cny']:,.2f} | {r['double_cost_withdrawal_terminal_nav_cny']:,.2f} / {r['double_cost_withdrawal_total_wealth_cny']:,.2f} | {pct(r['withdrawal_net_paid_coverage'])} / {pct(r['double_cost_net_paid_coverage'])} | {r['reserve_breach_days']}/{r['double_cost_reserve_breach_days']} | {r['forced_sales']}/{r['double_cost_forced_sales']} |")
    lead += ['',
      '净实付覆盖=(已实际到账现金−已发生股息税)/已付提款，卖出本金和应收不计；费税已入NAV。05虽无未付提款，普通与双费提款各22个8%储备不足日、强卖4/3次，原spending/reserve门失败。', '',
      f"{inventory['role_paths']}个角色路径、{inventory['unique_account_identities']}个唯一账户身份、{inventory['physical_manifests']}个物理manifest经原账回读；目标预检五项各17/17形成日不同、代表Base七步验收通过。目标差不能替代实际成交、来源发布或独立功效；独立功效评价器未运行。",'',
      '[01原复盘收益归因措辞更正](candidates/FIRE58-01/wording-correction.md)与[02附属交付分类更正](candidates/FIRE58-02/classification-correction.md)保留原件。02原comparison正式分类为variant，附属经济复盘标签误写new，不增加候选。','',
      '[冻结计划](plan.md)、[来源采集与限制](source-acquisition-plan.md)、[逐项复盘](candidates/)、[机器摘要](candidate-summary.json)、[执行复盘](process-review.md)、[中央最终进度](receipts/task-progress-final.json)、[归档回执](receipts/archive.json)可核。下一获授权FIRE轮须新task59。']
    (REPORT/'README.md').write_text('\n'.join(lead)+'\n',encoding='utf-8')
    process=['# FIRE58 执行与机制复盘','',
      '前驱FIRE57中央任务已completed，领取FIRE58新task；1872格长期参考继承，旧参考重算0。先做精确历史检索并读前驱原经济复盘、控制定义及其更正；新来源先证实Tushare 8000积分下真实字段、单位、时点和缺值，再设计。','',
      '来源采集先复用经SHA核验的FIRE57市场/旧财务源帧，在无目标与收益访问的阶段完整分页抓取Tushare `cashflow_vip`、`balancesheet_vip` 2019—2024年度原页共80页，以及`income_vip`共38页；各年度/endpoint均有不足2000行或0行的终页、原页SHA清单。首次income采集遇TLS EOF，失败清单与脚本原件保留，续接后38页完整清单另存。凭据仅经旧安全路径读入，未写产物。','',
      '收益前源网格为每5会话194个源日，真正每60会话17个形成日；形成日原行30,931。最初候选池源计算把01的金融收入名错排，`candidate-source-pools.json`保留，v2按01独立收入准入恢复后最窄形成日仍有101行；五项对应最小同业过滤池分别101、197、178、367、232。原版source-consistency含未限定provider可用行的11个CFO/88个资产差异，原件保留；相同可见日可核provider配对行与旧快照数值一致，income 23,539行收入逐值一致。相同可见和数值不等于原始首发PIT：provider是当前修订版，财报可能追溯更正。借款与一年内到期字段缺失保持NaN，不改写为零；收款可含税、预收和旧应收，货币资金不保证不受限。','',
      '收益前冻结计划、五个设计和study代码SHA；五项目标/实施预检各17/17形成日与同源控制目标不同，来源年龄/时点、现金动作、原生角色可行。代表真实Base账户经七步验证及NAS原件回读。01先完整比较并立即中央经济复盘，后续02—05各完整比较、逐项逐角色核算和经济复盘均注册。01旧控制与FIRE57-01候选目标/日账/订单逐值相同，parent与其控制相同；这只证明所引用角色重现，不分离01新双分支收益。','',
      '01原经济复盘“补位提高价差”无法证明价格补位独立收益，关联更正明确只是2022-04-07价格名额由5增7。02附属`:economic-review`登记标签误写new，原comparison与收益前可行性卡均正确为variant；辅助标签原件保留、脚本修正并关联说明。若时钟投影沿用该附属标签，其自动分类也须按原comparison审读，不能据此声称4个new。正式分类为2个variant、3个new，N/M/R仍5/5/5。05普通/双费提款22日储备不足及4/3次强卖，虽然未付提款为零，原资格函数如实失败。','',
      '所有账户、目标、订单、仓位、现金、费税、NAV和提款桥保留；105角色路径原账回读。数据/比较均为旧暴露窗口描述性结果，财报首发版本和未来独立确认不足，原科学门不变；不声称长期alpha、零错误或资源节省。研究任务历史阅读stage实际覆盖了来源采集，此计时边界照原账保留，不重分类回填；归档后异目录NAS回读。']
    (REPORT/'process-review.md').write_text('\n'.join(process)+'\n',encoding='utf-8')
    conclusion=('FIRE58 completed five distinct native same-cohort comparisons and five registered economic reviews; '
      'all 1872 reference cells were inherited, no legacy replay. Uniform capital admission and payroll/tax cash surplus '
      'beat near controls only descriptively; receipt-supported sales and supplier cash spread lose direct controls, '
      'maturity liquidity fails its reverse negative control. FIRE58-05 has 22 reserve-breach days under each withdrawal '
      'stress and 4/3 forced sales. All five fail original qualification, including first-publication PIT and independent '
      'future confirmation, and all trail the true deployed Base. Linked 01 attribution wording and 02 auxiliary classification '
      'corrections preserve originals. No formal replacement or newly certified Base; production unchanged. Next FIRE round needs new task59.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE58 summary/process/conclusion written',flush=True)

if __name__=='__main__':main()
