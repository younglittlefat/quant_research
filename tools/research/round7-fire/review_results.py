"""Review every completed real account without replay; human prose + bound metrics."""
from pathlib import Path
import argparse
import json
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.core.evaluation import metrics
from quant_research.continuity.session import reference
from hypotheses import HYPOTHESES
from render_review import compact_review

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round7-fire'
REPORT=ROOT/'reports/round7-fire'
R6=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
SCID='2019-01-02__2025-12-31'
LABELS={'normal':'正常','cost':'双倍费用','delay':'延迟两日','withdrawal':'提款','withdrawal_cost':'提款及双倍费用','withdrawal_delay':'提款及延迟'}
NAMES={
 'I12A5_c5_visible_dividend_order_protection':'已公告分红保护卖单',
 'I11C5_one_month_defense_expiry_dual_signal_renewal':'防守到期后双信号续期',
 'I12A2_c5_min_trade_band_netting':'小额交易合并与净额调仓',
 'I13C4_bank_sleeve_residual_trend_budget':'银行仓位按剩余趋势分配',
 'I12A3_c5_adv_participation_staged_execution':'按成交额分阶段调仓',
 'I12B4_duration_drawdown_budget_router':'债券久期与回撤预算切换',
 'I12C2_margin_northbound_dual_pressure_renewal':'融资与北向双压力续期',
 'I13D5_sequence_risk_guardrail_re_risk_condition':'提款顺序风险约束后的再加仓',
 'I13C2_margin_northbound_dual_pressure_expiry_budget':'融资与北向压力到期预算',
 'I13D2_cash_buffer_opportunity_cost_deployment':'按现金闲置代价部署缓冲金',
 'bank_fire_i9a3_exdiv_reentry_margin_veto':'当前每日部署Base',
 '511010_initial_buy_hold':'511010国债ETF期初买持（原容量合同）'}
DESCRIPTIONS={
 'I12A5_c5_visible_dividend_order_protection':'卖出前检查已公告、尚未除息或到账的分红；分红足以覆盖来回费用且坏信号不广泛时，暂缓一个月卖出。',
 'I11C5_one_month_defense_expiry_dual_signal_renewal':'防守信号只维持一个月，到期后必须再次得到两类风险信号支持才续期，避免长期空耗。',
 'I12A2_c5_min_trade_band_netting':'沿用防守到期规则，将过小调仓留待净额足够时成交，以降低小单费用。',
 'I13C4_bank_sleeve_residual_trend_budget':'在原银行仓位之上按剩余趋势强弱分配风险预算，检验能否用较平滑持仓改善回撤。',
 'I12A3_c5_adv_participation_staged_execution':'依据此前平均成交额，把目标变化分阶段展开；实际账户仍再次执行1%容量上限。',
 'I12B4_duration_drawdown_budget_router':'依据债券久期和回撤状态切换债券仓位预算，减少利率不利阶段的暴露。',
 'I12C2_margin_northbound_dual_pressure_renewal':'防守续期需要融资与北向压力共同支持，检验双重压力过滤的效果。',
 'I13D5_sequence_risk_guardrail_re_risk_condition':'在提款顺序风险约束下，只有风险状态改善才重新增加仓位。',
 'I13C2_margin_northbound_dual_pressure_expiry_budget':'给融资与北向压力设有效期，到期后恢复或更新预算，减少陈旧信号的影响。',
 'I13D2_cash_buffer_opportunity_cost_deployment':'比较现金缓冲的闲置代价与风险，决定可投入比例，检验现金准备是否过多。'}
NAMES.update({sid:item[0] for sid,item in HYPOTHESES.items()})
DESCRIPTIONS.update({sid:item[1] for sid,item in HYPOTHESES.items()})
DESCRIPTIONS.update({
 'bank_fire_i9a3_exdiv_reentry_margin_veto':'以原I9A3每日部署目标为固定对照，保留除息再入场与融资压力否决的原有目标序列，并在真实原价现金账户中按此前已知目标每日调仓。',
 '511010_initial_buy_hold':'期初用允许的资金尽量一次买入511010国债ETF，整手与费用剩余留现金，分红现金不再投资；提款情景另保留原8%现金准备并按需卖出。继续遵守原1%ADV20，初日不能全额成交的格子仍失败。'})


def pct(x):return f'{x*100:.2f}%'
BASE_COST_PARTS={}


def inspect(row,root,sid,cid,scenario,maps,definition,selected):
    aid=row.get('account_id') or row['account']['account_id']
    tables,manifest=RunStore(root).load_account(aid,required=True)
    d=tables['daily_equity'];o=tables['orders'];p=tables['positions'];m=metrics(d.daily_return)
    original=row['metrics']
    assert all(abs(m[k]-original[k])<1e-10 for k in m)
    attrib=p.groupby('ts_code').pnl_contribution_cny.sum().sort_values().to_dict()
    years=[{'year':int(y),**metrics(g.daily_return)} for y,g in d.groupby(pd.to_datetime(d.trade_date).dt.year)]
    worst=min(years,key=lambda x:x['total_return'])
    start,end=str(pd.Timestamp(d.trade_date.iloc[0]).date()),str(pd.Timestamp(d.trade_date.iloc[-1]).date())
    comparison={};comparison_text=[]
    for name in ('base','treasury'):
        other=maps[name][(cid,scenario)]
        label='每日Base' if name=='base' else '国债买持'
        if other['status']=='completed':
            om=other['metrics'];delta={'annual_return_gap':m['annual_return']-om['annual_return'],
                'volatility_increment':m['annual_volatility']-om['annual_volatility'],
                'drawdown_magnitude_increment':abs(m['max_drawdown'])-abs(om['max_drawdown'])}
            comparison[name]=delta
            comparison_text.append(f"相对{label}：年化收益差{delta['annual_return_gap']*100:+.2f}个百分点、波动增{delta['volatility_increment']*100:+.2f}个百分点、回撤幅度增{delta['drawdown_magnitude_increment']*100:+.2f}个百分点。")
        else:
            comparison[name]={'status':'unavailable','reason':other['reason']}
            comparison_text.append(f'{label}在此cohort因原期初容量不足无完整账户，相对差值未知。')
    gross=float(d.exposure.mean());cash=float((d.cash_cny/d.nav_cny).mean())
    fills=int(o.fill_quantity.ne(0).sum());fees=float(d.cost_cny.sum())
    trading_fee=float(o.fee_cny.sum());dividend_tax=float(o.dividend_tax_cny.sum())
    assert abs(fees-trading_fee-dividend_tax)<1e-6
    withdrawn=float(d.withdrawal_cny.sum());unmet=float(d.unmet_withdrawal_cny.sum())
    breaches=int(d.reserve_breach.sum());forced=int(d.forced_sale_count.sum())
    base=maps['base'][(cid,scenario)]
    base_fees=base['cost_cny'];base_fills=base['account']['audit']['filled_orders']
    base_aid=base['account']['account_id']
    if base_aid not in BASE_COST_PARTS:
        bo=pd.read_parquet(R6/'base-matrix/accounts'/base_aid/'orders.parquet',columns=['fee_cny','dividend_tax_cny'])
        BASE_COST_PARTS[base_aid]=(float(bo.fee_cny.sum()),float(bo.dividend_tax_cny.sum()))
    bf,bt=BASE_COST_PARTS[base_aid]
    fee_comparison=f'相对每日Base，账户总成本差{fees-base_fees:+,.2f}元（交易费差{trading_fee-bf:+,.2f}元、股息追税差{dividend_tax-bt:+,.2f}元），成交笔数差{fills-base_fills:+d}笔。'
    fee_comparison+=('成交更多且交易费用较高，是实际费用拖累；股息追税还与持有期相关。' if trading_fee>bf+.01 and fills>base_fills else '交易费用和股息追税按实际发生从账户扣减。')
    fee_comparison+='该费用差不是完整的超额收益因果分解，持仓和后续成交路径也会改变。'
    spec=definition.get('spec',{})
    hypothesis=DESCRIPTIONS.get(sid) or ('按已恢复的历史固定配置执行；原假设：'+spec.get('hypothesis','冻结政策作为同条件参考。'))
    contribution='；'.join(f'{k} {v:+,.0f}元' for k,v in attrib.items())
    analysis={
      'hypothesis':hypothesis+f' 本账户{start}至{end}共{len(d)}交易日，独立100万元空仓起账；{LABELS[scenario]}情景。',
      'pnl_drivers':f"累计净收益{pct(m['total_return'])}、年化收益{pct(m['annual_return'])}。实际持仓损益贡献：{contribution}。贡献是账面分解，不能单独证明因果超额收益。"+' '.join(comparison_text),
      'risk_and_regimes':f"年化波动{pct(m['annual_volatility'])}，最大回撤{pct(m['max_drawdown'])}，Sharpe {m['sharpe']:.3f}。最差账户年度切片{worst['year']}累计{pct(worst['total_return'])}；年度切片没有重新起账，不增加独立样本数。",
      'cost_and_exposure':f'账户成本合计{fees:,.2f}元，其中交易费用{trading_fee:,.2f}元、股息追税{dividend_tax:,.2f}元；实际成交{fills}笔，平均仓位{pct(gross)}、现金{pct(cash)}。'+fee_comparison+f'期末账户{float(d.nav_cny.iloc[-1]):,.2f}元，含累计提款财富{float(d.total_wealth_cny.iloc[-1]):,.2f}元；提款{withdrawn:,.2f}元、未满足{unmet:,.2f}元、储备不足{breaches}日、被迫卖出{forced}次。提款情景沿用初始8%储备、首年4万元并每年加2%。',
      'controls_and_qualification':'比较绑定相同cohort、本金、真实原价、整手、10bps基础费用（加费情景20bps）、T+1或T+2及1%此前ADV20容量。早期历史目标配方沿用原5bps计划参数，它影响目标选择；本次账户实际扣10bps/20bps，两者用途不同，不改配方迎合本轮收益。已暴露历史和当前版本输入只能作描述性比较；本次49项排序不是独立样本外检验，未计算新的统计功效或未来确认，也没有因此获得正式替代资格。',
      'decision':('按冻结Calmar/Sharpe/费用顺序入选历史Top10；正式矩阵即使落后也保留，不改名单。' if sid in selected else '保留完整账户和复盘，不在本次固定Top10之内；排名落后不等于来源失败。')+'本账户是长期对照材料，不增加新研究五候选计数，不修改生产。'}
    if sid in ('bank_fire_i9a3_exdiv_reentry_margin_veto','511010_initial_buy_hold'):
        analysis['decision']='复用Round6同身份参考账户，补公共结束门所需的目标与经济解释绑定；没有重跑，也不计新候选。'
    extra_evidence=[]
    if sid=='I12A2_c5_min_trade_band_netting' and cid==SCID and scenario=='normal':
        parent=read_json(OUT/'screen/cells/I11C5_one_month_defense_expiry_dual_signal_renewal.json')
        parent_fees=parent['cost_cny'];parent_fills=parent['account']['audit']['filled_orders']
        po=pd.read_parquet(OUT/'screen/accounts'/parent['account']['account_id']/'orders.parquet',columns=['fee_cny','dividend_tax_cny'])
        analysis['cost_and_exposure']+=f'其直接父策略C5在完全相同筛选cohort成本{parent_fees:,.2f}元、成交{parent_fills}笔；本策略总成本反而多{fees-parent_fees:.2f}元（交易费多{trading_fee-float(po.fee_cny.sum()):.2f}元、股息追税差{dividend_tax-float(po.dividend_tax_cny.sum()):+.2f}元），成交多{fills-parent_fills}笔，本窗口未观察到“小额净额规则节约费用”的预期效果。成本差不能只归因于成交笔数。'
        extra_evidence.append(reference(OUT/'screen/accounts'/parent['account']['account_id']/'manifest.json'))
    mref=reference(Path(root)/'accounts'/aid/'manifest.json')
    return {'account_id':aid,'manifest_sha256':mref['sha256'],'manifest_ref':mref,'metrics':m,
        'analysis':analysis,'comparison':comparison,'cohort_id':cid,'scenario':scenario,'actual_start':start,'actual_end':end,
        'attribution_cny':attrib,'yearly_slices':years,'cost_cny':fees,'transaction_fee_cny':trading_fee,'dividend_tax_cny':dividend_tax,'fills':fills,'exposure_mean':gross,
        'cash_fraction_mean':cash,'withdrawn_cny':withdrawn,'unmet_withdrawal_cny':unmet,
        'reserve_breaches':breaches,'forced_sales':forced,'terminal_nav_cny':float(d.nav_cny.iloc[-1]),
        'total_wealth_cny':float(d.total_wealth_cny.iloc[-1]),'evidence_refs':[mref,reference(Path(root)/'accounts'/aid/'positions.parquet'),reference(Path(root)/'accounts'/aid/'orders.parquet'),*extra_evidence]}


def main(phase):
    maps={k:{(r['cohort']['cohort_id'],r['scenario']):r for r in read_json(R6/(k+'-matrix')/'results.json')} for k in ('base','treasury')}
    ranked=read_json(OUT/'top10-matrix/ranking.json')['ranked'];selected={r['strategy_id'] for r in ranked[:10]}
    if phase=='screen':
        source=read_json(OUT/'screen/results-resumed.json');groups={r['strategy_id']:[r] for r in source};root=OUT/'screen'
    elif phase=='matrix':
        result_path=OUT/'top10-matrix/results.json'
        source=read_json(result_path) if result_path.exists() else [read_json(p) for p in (OUT/'top10-matrix/cells').glob('*/*/*.json')]
        groups={sid:[r for r in source if r['strategy_id']==sid] for sid in selected}
        groups={sid:rows for sid,rows in groups.items() if len(rows)==156 and len({(r['cohort_id'],r['scenario']) for r in rows})==156}
        root=OUT/'top10-matrix'
    else:
        groups={'bank_fire_i9a3_exdiv_reentry_margin_veto':list(maps['base'].values()),'511010_initial_buy_hold':list(maps['treasury'].values())};root=None
    summary=[]
    for sid,rows in sorted(groups.items()):
        definition_path=OUT/'definitions'/sid/'definition.json'
        definition=read_json(definition_path) if definition_path.exists() else {}
        folder=REPORT/'candidates'/sid;folder.mkdir(parents=True,exist_ok=True)
        report=folder/(phase+'.md');reviewed={};blocked=[]
        lines=[f'# {NAMES.get(sid,sid)}','',f'策略身份：`{sid}`。本报告为{phase}阶段的真实账户复盘。','']
        for row in rows:
            cid=SCID if phase=='screen' else row.get('cohort_id',row.get('cohort',{}).get('cohort_id'))
            scenario='normal' if phase=='screen' else row['scenario'];key=cid+'/'+scenario
            if row['status']!='completed':
                blocked.append({'cell':key,'reason':row['reason']});continue
            actual_root=root or R6/('base-matrix' if sid.startswith('bank_fire_') else 'treasury-matrix')
            item=inspect(row,actual_root,sid,cid,scenario,maps,definition,selected);reviewed[key]=item
            lines += [f'## {cid} / {LABELS[scenario]}','']
            for text in item['analysis'].values():lines += [text,'']
        if blocked:
            lines += ['## 保留的未完成记录','','该项没有通过完整回测，未用猜价、补零或换时间窗口补齐。']
            lines += [f"- {r['cell']}：{r['reason']}" for r in blocked]
        lines += ['',f'本报告完整账户{len(reviewed)}，经济复盘{len(reviewed)}；未完成格{len(blocked)}。机器复盘及原件通过同策略索引取回。','']
        if phase!='screen':lines=compact_review(sid,NAMES.get(sid,sid),phase,reviewed,blocked,LABELS)
        report.write_text('\n'.join(lines),encoding='utf-8')
        for item in reviewed.values():item['report_ref']=reference(report)
        rp=OUT/'reviews'/phase/(sid+'.json')
        write_json(rp,{'schema':'reference_economic_review_v1','strategy_id':sid,'phase':phase,'cells':reviewed,'blocked':blocked})
        summary.append({'strategy_id':sid,'name':NAMES.get(sid,sid),'completed':len(reviewed),'reviewed':len(reviewed),'blocked':len(blocked),
            'review_ref':reference(rp),'report_ref':reference(report)})
        print(sid,len(reviewed),len(blocked),flush=True)
    write_json(REPORT/'receipts'/(phase+'-review-summary.json'),{'phase':phase,'strategies':summary,
        'planned_accounts':1560 if phase=='matrix' else 68 if phase=='screen' else 312,
        'completed':sum(x['completed'] for x in summary),'reviewed':sum(x['reviewed'] for x in summary),'blocked':sum(x['blocked'] for x in summary)})
    if phase=='screen':
        lines=['# FIRE Round7：历史同条件筛选与长期对照','','筛选池在查看本轮收益前冻结：Iter09–15和BFI33/34的68条不同真实目标策略；其中49条完成原生回测和经济复盘，19条因511270持仓日期原价缺失未完成、不参与排序。这不是全lane历史最佳证明。',
            '', '共同cohort：2019-01-02至2025-12-31，1699个交易日；各账户100万元独立空仓起账、原价/整手/10bps/T+1/1%前序ADV20，不提款。排序规则为Calmar、Sharpe、实际账户成本（交易费用加股息追税）、同分时策略ID。',
            '', '相对Base/国债差值按未四舍五入的原始指标计算，表格保留两位；因此显示10.37%与10.52%时，原始差值四舍五入仍可能为-0.14个百分点。金额差同样用原数计算。',
            '', '## 已冻结Top10','','| 策略 | 年化收益 | 年化波动 | 最大回撤 | 相对每日Base年化差 | Calmar |', '| --- | ---: | ---: | ---: | ---: | ---: |']
        base=maps['base'][(SCID,'normal')]['metrics'];treasury=maps['treasury'][(SCID,'normal')]['metrics']
        lines += [f"| 每日Base | {pct(base['annual_return'])} | {pct(base['annual_volatility'])} | {pct(base['max_drawdown'])} | — | — |", f"| 国债买持 | {pct(treasury['annual_return'])} | {pct(treasury['annual_volatility'])} | {pct(treasury['max_drawdown'])} | {(treasury['annual_return']-base['annual_return'])*100:+.2f}pp | — |"]
        for r in ranked[:10]:
            sid=r['strategy_id'];m=r['metrics'];lines += [f"| [{NAMES.get(sid,sid)}](candidates/{sid}/screen.md) | {pct(m['annual_return'])} | {pct(m['annual_volatility'])} | {pct(m['max_drawdown'])} | {(m['annual_return']-base['annual_return'])*100:+.2f}pp | {r['calmar']:.3f} |"]
        lines += ['', '## 全部已回测筛选策略','','未入选的结果同样100%复盘，不删除亏损或弱结果。下表是收益风险描述，不是正式替代资格。','','| 排名/策略 | 年化收益 | 波动 | 回撤 | 相对Base收益差 |', '| --- | ---: | ---: | ---: | ---: |']
        for r in ranked:
            sid=r['strategy_id'];m=r['metrics'];lines += [f"| {r['rank']}. [{NAMES.get(sid,sid)} / {sid}](candidates/{sid}/screen.md) | {pct(m['annual_return'])} | {pct(m['annual_volatility'])} | {pct(m['max_drawdown'])} | {(m['annual_return']-base['annual_return'])*100:+.2f}pp |"]
        lines += ['', '## 原失败及整改','','上次8进程执行发生1项MemoryError并中断末尾12项；原异常和未完成账户文件保留到artifacts/round7-fire/screen/failed-attempts。恢复时仅补13项、改为2进程，已有成功账户复用。',
            '', '19条511270失败在旧market快照、Round6 SQL原件、直接fund_daily原件均查无相应日期记录，且缺可用于合法估值的停牌/无成交证明。原失败保留，不凭下一日pre_close猜造日行情。准确策略名单及原因见ranking.json的unranked和对应候选screen.md。',
            '', '后续按这10个固定身份执行26个cohort×6情景，共1560格；另复用每日Base156格和旧国债96格。国债余60格仍待口径确定，当前整体任务不能结案。',
            '', '股票/其他lane没有在此子任务重开研究；FIRE原任务的5候选交付维持5/5/5，筛选和参考矩阵不凑新候选。所有结果仍受已暴露历史、当前输入版本、未独立未来确认限制，生产不变。','']
        (REPORT/'README.md').write_text('\n'.join(lines),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['screen','matrix','references']);args=parser.parse_args();main(args.phase)
