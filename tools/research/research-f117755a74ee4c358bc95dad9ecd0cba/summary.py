"""Readable delivery summary from reviewed native account evidence."""
from study import *
from paths import result_path
def main():
    rows=[]
    for i,k in enumerate(policy.KEYS,1):
        item=f'FIRE71-{i:02}';m=read_json(OUT/'analysis'/item/'metrics.json');by={r['role']:r for r in m['roles']};cash={r['role']:r for r in m['cash_bridges']};judgment=read_json(REPORT/'candidates'/item/'judgment.json')
        row={'item_id':item,'mechanism':TITLES[k],'classification':CLASS[k],'ordinary_annual_return':by['candidate']['annual_return'],'ordinary_volatility':by['candidate']['annual_volatility'],'ordinary_max_drawdown':by['candidate']['max_drawdown'],'control_annual_returns':{r:by[r]['annual_return'] for r in ('control','parent','extra')},'base_annual_return':by['base:candidate']['annual_return'],'withdrawal_terminal_nav_cny':by['candidate_withdrawal']['terminal_nav_cny'],'withdrawal_total_wealth_cny':by['candidate_withdrawal']['total_wealth_cny'],'doublefee_withdrawal_total_wealth_cny':by['candidate_withdrawal_cost']['total_wealth_cny'],'net_paid_coverage':cash['candidate_withdrawal']['net_paid_coverage'],'doublefee_net_paid_coverage':cash['candidate_withdrawal_cost']['net_paid_coverage'],'forced_sales':by['candidate_withdrawal']['forced_sales'],'doublefee_forced_sales':by['candidate_withdrawal_cost']['forced_sales'],'reserve_breaches':by['candidate_withdrawal']['reserve_breaches'],'doublefee_reserve_breaches':by['candidate_withdrawal_cost']['reserve_breaches'],'qualification':m['qualification'],'decision':judgment['decision'],'result_ref':reference(result_path(item)),'review_ref':reference(REPORT/'candidates'/item/'review.md')};rows.append(row)
    for row in rows:
        item=row['item_id'];rev={'FIRE71-02':'reserve-v2','FIRE71-04':'close-tolerance-v2'}.get(item);rp=REPORT/'candidates'/item/f'review-{rev}.md'
        if rp.exists():
            row['original_review_ref']=row['review_ref'];row['review_ref']=reference(rp)
            row['linked_explanation_ref']=reference(REPORT/'candidates'/item/'explanation-correction.json')
        dp=OUT/'analysis'/item/'reserve-semantics.json'
        if dp.exists():
            diag=read_json(dp)['roles'];row['reserve_metric_scope']='Native withdrawal-adjusted flag; literal 80000 cash is supplementary'
            row['literal_80000_cash_days']={r:diag[r]['literal_80000_cash_days'] for r in ('candidate_withdrawal','candidate_withdrawal_cost')}
    best=max(rows,key=lambda r:r['ordinary_annual_return']);approved=sum(bool(r['qualification']['eligible']) for r in rows)
    conclusion=f"FIRE71五个不同候选完整比较及五项经济复盘已完成；正式替代及新认证Base均{approved}。最高普通年化{100*best['ordinary_annual_return']:.3f}%为{best['item_id']}，真实Base16.643%；同池必要强控、总经济价值和提款原账分列，局部历史优势不构成独立确认。1872长期参考继承且旧参考重算0，100万元和原科学门保持。"
    write_json(REPORT/'comparison-overview.json',{'run_id':RUN,'round':71,'N':5,'M':5,'R':5,'candidate_rows':rows,'formal_replacements':approved,'new_certified_base':approved,'reference_inherited':1872,'reference_replays':0})
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    lines=['# FIRE71：授权第3/10轮','',conclusion,'','2022-01-04—2025-12-31，969会话，100万元空仓；十股目标各4%、两国债42%/18%，形成60会话。控制同池、同预算；真实Base每日carry且资产池不同。资格、净财富与提款不能因控制局部收益领先而省略。当前修订版财报不是首发PIT，独立功效/未来确认未运行。','', '| 候选 | 普通净年化 | 波动 | 回撤幅度 | 控制/父/extra年化 | 提款NAV/元 | 提款含已付财富/元 | 净实付覆盖 | 强卖普通/双费 |','|---|---:|---:|---:|---|---:|---:|---:|---:|']
    for r in rows:lines.append(f"| [{r['item_id']}](candidates/{r['item_id']}/review.md) {r['mechanism']} | {100*r['ordinary_annual_return']:.3f}% | {100*r['ordinary_volatility']:.3f}% | {-100*r['ordinary_max_drawdown']:.3f}% | "+'/'.join(f'{100*v:.3f}%' for v in r['control_annual_returns'].values())+f" | {r['withdrawal_terminal_nav_cny']:,.2f} | {r['withdrawal_total_wealth_cny']:,.2f} | {100*r['net_paid_coverage']:.3f}% | {r['forced_sales']}/{r['doublefee_forced_sales']} |")
    lines+=['','真实Base普通年化/波动/回撤16.643%/6.953%/4.632%，普通提款NAV1,502,709.93元、含已付财富1,667,574.25元，净实付覆盖71.264%。提款实付和应收、卖出本金、费用税分开，原费用税已进NAV不重复扣。全部21×5非Base角色按收益前implementation声明与原账参与回读，Base五情景/项另核。', '', '首完整比较FIRE71-01复盘登记后才执行02；之后同样逐项核账登记。原01/04/05前两形成共同已实付率暖机，新规则普通2022-07-07起848会话、T+2次日后847；02/03首形成可用。新规则切片保持原账户，不伪装新cohort或样本外。', '', '研发首稿核心重复在目标/收益前撤回，不计候选；来源版本、父纠正、暖机、粗化及元数据补充原件保留。来源空窗标准差RuntimeWarning、只读路径检索错误和一次补丁未命中如实记录；未触发新的候选错误重试，不称零错误。时间仅原时钟/真实stage，早期与未覆盖间隔未知。', '', '冻结[计划](plan.md)、[父收益前反馈](parent-feedback.md)、[代表回执](receipts/representative.json)、[账户清单](receipts/account-inventory.json)、[最终进度](receipts/task-progress-final.json)。原source/targets/账户/日志与完整双期经济摘要在artifacts/NAS；最终closeout、异目录回读与时钟回执在receipts。其他lane、生产、本金/原资格未改。']
    lines += ['', '储备指标说明：原生flag按cash < max(0,80000-monthly_due)-1e-6，提款日扣当日应付额；不等于每日固定8万元。本轮02候选/纯实收/父两提款情景各22原生flag日、固定8万元观察23日，现金在区间内随7/10实付上升；旧解释与[关联更正](candidates/FIRE71-02/review-reserve-v2.md)都保留，未改账户或资格。其余新复盘按各自原账并列；零flag也不排除强卖。', '', '私有输入脚本ImportError及两次缺judgment登记失败、PowerShell误直接调用.py均见[过程记录](process-deviations.md)和原stdout；输入失败旧版本独立保全并关联。它们未重算候选账户，不计新候选或抹除失败。']
    lines += ['', '04原复盘和[raw close精度解释关联](candidates/FIRE71-04/review-close-tolerance-v2.md)并列保留：端点按收益前预定abs/rel 1e-6容差核验通过，不是逐bit一致；同日两市值比例才在代数上约去价格。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8');print(conclusion,flush=True)
if __name__=='__main__':main()
