"""Summarize five original native comparisons; no account replay."""
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from study import RUN,OUT,REPORT,policy,TITLES

def main():
    rows=[]
    lines=['# FIRE70：五个完整候选与经济复盘','',
      '100万元空仓；2022-01-04—2025-12-31，969交易会话、17形成、60会话间隔。目标仍是替代真实每日部署策略。1历史共同下行风险改进、3独立探索、1灵活同期关联探索，来源失败/初稿撤回和收益前父纠正保留。原1872长期参考继承，旧参考重算0。','',
      '|候选|净年化|波动|回撤幅度|提款NAV/元|含已付提款财富/元|净实付覆盖提款|决定|',
      '|---|---:|---:|---:|---:|---:|---:|---|']
    for i,key in enumerate(policy.KEYS,1):
        item=f'FIRE70-{i:02}';m=read_json(OUT/'analysis'/item/'metrics.json');suffix='-corrected' if (REPORT/'candidates'/item/'judgment-corrected.json').exists() else '';n=read_json(REPORT/'candidates'/item/('judgment'+suffix+'.json'))
        by={r['role']:r for r in m['roles']};c=by['candidate'];w=by['candidate_withdrawal'];cash=next(r for r in m['cash_bridges'] if r['role']=='candidate_withdrawal')
        rows.append({'item_id':item,'mechanism':TITLES[key],'candidate':c,'withdrawal':w,'net_paid_coverage':cash['net_paid_coverage'],'base':by['base:candidate'],'qualification':m['qualification'],'judgment':n,'review_ref':reference(REPORT/'candidates'/item/('review'+suffix+'.md'))})
        lines.append(f"|[{item}](candidates/{item}/review{suffix}.md)|{100*c['annual_return']:.3f}%|{100*c['annual_volatility']:.3f}%|{-100*c['max_drawdown']:.3f}%|{w['terminal_nav_cny']:,.2f}|{w['total_wealth_cny']:,.2f}|{100*cash['net_paid_coverage']:.3f}%|{n['decision']}|")
    bm=read_json(OUT/'analysis/FIRE70-01/metrics.json');bb={r['role']:r for r in bm['roles']};b=bb['base:candidate'];bw=bb['base:candidate_withdrawal'];bc=next(r for r in bm['cash_bridges'] if r['role']=='base:candidate_withdrawal')
    lines+=['',f"真实每日Base普通净年化{100*b['annual_return']:.3f}%、波动{100*b['annual_volatility']:.3f}%、回撤幅度{-100*b['max_drawdown']:.3f}%；提款NAV {bw['terminal_nav_cny']:,.2f}元、含已付财富{bw['total_wealth_cny']:,.2f}元、净实付覆盖{100*bc['net_paid_coverage']:.3f}%。资产配置与每日carry不同，必要控制辨识局部机制，整体目标与资格仍强制比较Base。",'',
      '五项各26角色：候选、control、parent、extra各普通/双费/T+2/提款/双费提款，reverse普通及五真实Base。合计130角色、105非Base；角色不是独立账户或样本。非Base逐原账核冻结targets/formation receipt哈希并重做inspect_participation，真实新算/复用与物理manifest见[账户清单](receipts/account-inventory.json)。', '',
      '01五个非Base机制角色同小整手池十名单、同共同有效日期、股票权重50%，Base资产池/配置不同；原下行二阶矩/对角/中心化全协方差优化固定，reverse是同优化器驻点诊断，不称全局最坏组合。02的candidate/control/extra三季度特征共用最新已知年度资产；弱两年FCF父各用各年度资产，是历史强控而非精确同分母消融。逐输入可用日明确，不叫派息季节或已验证外部融资压力。03−CV²=−(n×HHI−1)是日期无序的相对金额离散，04真实相邻对协方差只用于60会话持有选择，05同期Pearson不证明资金流或因果冲击。', '',
      '01/02/04从首形成起机制；03/05前两形成全角色统一现金率暖机，2022-07-06起新信号。各场景按其实际执行日对齐，全期与活动期切片/暖机损益见active-window.json，不升级新cohort或样本外。真实120交易会话、金额CNY与来源日期逐形成保存，不以annual available_at冒充所有特征可用日。', '',
      '提款NAV与含已付提款财富分列；净实付仅实际到账减已发生股息税，不含应收或卖出本金，费用已入NAV不重复扣。原8万元储备、整手、容量及14槽保持。原生摘要资产分类unknown，研究暴露附加映射按实际载体；储备独立余额表未持久化，仅报告breach/forced-sale/实际日现金，缺项保持。', '',
      '原资格按原函数判断；首发PIT、2019扩窗、独立功效/未来确认未执行或未获，旧曝光窗口不构成正式替代或新认证Base。目标形成差、成交干预、来源发布与统计功效不互换。继承理论国债只作同日期资金机会成本，保留原理论容量例外。', '',
      '[收益前冻结计划](plan-v2.md)、[父纠正](parent-feedback.md)、[原初稿](direction-draft-v1.md)、[流程偏差](process-deviations.md)及[结案/异目录回读](receipts/archive.json)。来源预筛失败、撤回及警告保留，不称零错误。原时钟与阶段按实际结束，未知缺口不补填，未证明效率改善。生产及其他lane未修改，父负责验收合入与D盘保全。']
    conclusion='FIRE70五个不同完整候选及全部经济复盘完成；真实每日Base为总经济价值与原资格强制比较。旧曝光、首发PIT和独立确认缺口保持，正式替代及新认证Base为0；精确实现判断与最小改变判断证据逐项见复盘。'
    write_json(REPORT/'conclusion.json',{'run_id':RUN,'round':70,'N':5,'M':5,'R':5,'formal_replacements':0,'new_certified_base':0,'production_changes':0,'reference_inherited':1872,'reference_recomputed':0,'candidates':rows,'conclusion':conclusion})
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Five original economic reviews summarized',flush=True)

if __name__=='__main__':main()
