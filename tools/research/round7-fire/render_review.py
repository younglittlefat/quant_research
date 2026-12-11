"""Compact human matrix report; each cell's six evidence-bound analyses stay in JSON."""
def pct(x):return f'{x*100:.2f}%'


def compact_review(sid,name,phase,cells,blocked,labels):
    rows=list(cells.values());normal=[r for r in rows if r['scenario']=='normal']
    main=next((r for r in normal if r['cohort_id']=='2019-01-02__2025-12-31'),normal[0])
    worst=min(rows,key=lambda r:r['metrics']['max_drawdown'])
    costly=max(rows,key=lambda r:r['cost_cny'])
    normal_map={r['cohort_id']:r for r in normal}
    stresses=[r for r in rows if r['scenario']!='normal' and r['cohort_id'] in normal_map]
    weakest=min(stresses,key=lambda r:r['metrics']['annual_return']-normal_map[r['cohort_id']]['metrics']['annual_return']) if stresses else None
    lines=[f'# {name}：百万元完整对照复盘','',f'策略身份：`{sid}`。{phase}阶段规定26个独立起账cohort×6情景；已完成并经济复盘{len(rows)}格，未完成{len(blocked)}格。',
        '',main['analysis']['hypothesis'],'',
        '所有cohort均100万元空仓重起，重叠窗口不增加独立统计样本数。正常/费用/延迟不提款；另三个提款情景保留初始8%现金准备、首年4万元并每年递增2%。',
        '', '## 主要经济结论','',
        '以下主比较使用2019-01-02至2025-12-31共同筛选窗口，其余所有窗口及情景逐格列于表中。',
        '',main['analysis']['pnl_drivers'],'',main['analysis']['risk_and_regimes'],'',main['analysis']['cost_and_exposure'],'',
        f"全矩阵最大回撤出现在{worst['cohort_id']}/{labels[worst['scenario']]}，为{pct(worst['metrics']['max_drawdown'])}，同期年化收益{pct(worst['metrics']['annual_return'])}。这不是将不同起点账户拼接成一条收益。",
        '', f"最高累计账户成本出现在{costly['cohort_id']}/{labels[costly['scenario']]}：交易费{costly['transaction_fee_cny']:,.2f}元、股息追税{costly['dividend_tax_cny']:,.2f}元，合计{costly['cost_cny']:,.2f}元。窗口长短不同，不能仅以累计费用高低判断策略优劣。"]
    if weakest:
        gap=weakest['metrics']['annual_return']-normal_map[weakest['cohort_id']]['metrics']['annual_return']
        lines+=['',f"相对自身同cohort正常情景，最弱压力结果为{weakest['cohort_id']}/{labels[weakest['scenario']]}，年化差{gap*100:+.2f}个百分点。压力会改变后续持仓路径，不能将差值全解释成纯费用或纯延迟贡献。"]
    withdrawn=[r for r in rows if r['scenario'].startswith('withdrawal')]
    if withdrawn:
        bad=max(withdrawn,key=lambda r:r['unmet_withdrawal_cny'])
        lines+=['',f"提款账户中，最多未满足提款{bad['unmet_withdrawal_cny']:,.2f}元；储备不足日数范围{min(r['reserve_breaches'] for r in withdrawn)}—{max(r['reserve_breaches'] for r in withdrawn)}，被迫卖出次数范围{min(r['forced_sales'] for r in withdrawn)}—{max(r['forced_sales'] for r in withdrawn)}。逐格实际提款、现金比例、贡献和税费拆分均在对应机器复盘。"]
    lines+=['',main['analysis']['controls_and_qualification'],'',main['analysis']['decision'],
        '', '## cohort实际范围','', '| cohort | 实际首末交易日 | 交易日数 |','| --- | --- | ---: |']
    for r in sorted(normal,key=lambda x:(x['actual_start'],x['actual_end'])):
        lines.append(f"| {r['cohort_id']} | {r['actual_start']}—{r['actual_end']} | {r['metrics']['sessions']} |")
    lines+=['','## 全部已完成账户的收益风险','',
        '收益、波动均年化；回撤为净值最大回撤，Sharpe无单位。Base/国债差值为年化收益百分点，按原始精度相减后保留两位；不能用表格已经四舍五入的显示数反推。—表示同cohort原国债期初容量受阻，差值未知。',
        '', '| cohort / 情景 | 年化收益 | 年化波动 | 最大回撤 | Sharpe | Δ每日Base | Δ国债 |', '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for r in sorted(rows,key=lambda x:(x['cohort_id'],list(labels).index(x['scenario']))):
        m=r['metrics'];b=r['comparison']['base'];t=r['comparison']['treasury']
        bg=f"{b['annual_return_gap']*100:+.2f}" if 'annual_return_gap' in b else '—'
        tg=f"{t['annual_return_gap']*100:+.2f}" if 'annual_return_gap' in t else '—'
        lines.append(f"| {r['cohort_id']} / {labels[r['scenario']]} | {pct(m['annual_return'])} | {pct(m['annual_volatility'])} | {pct(m['max_drawdown'])} | {m['sharpe']:.3f} | {bg} | {tg} |")
    if blocked:
        lines+=['','## 保留的未完成格','','没有猜价、改容量或替换失败的时间窗口。']
        lines += [f"- {r['cell']}：{r['reason']}" for r in blocked]
    lines+=['','每格机器复盘保留真实六项经济解释、所有年度切片、持仓贡献、费用/股息追税、提款与风险、manifest和原件SHA；本页汇总机制与关键现象，避免逐格重复相同资格说明。','']
    return lines
