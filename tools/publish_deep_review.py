"""Project human judgments and verified diagnostics into durable handoff cards."""
from pathlib import Path
import json
from collections import Counter
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,file_hash
from review_editorial import EDITORIAL

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/second-pass-v1';DETAIL=ROOT/'artifacts/review/second-pass-v1'
LABEL={'watch_insufficient_evidence':'观察，证据不足','blocked_execution_contract':'待修执行合同','close_exact_design':'关闭精确定义'}
NAMES={'adaptive_etf_rotation':'自适应ETF iter196','bank_fire_cashflow':'FIRE fire_iter40','trend_following':'趋势跟踪 iter42','equity_market_neutral':'中大盘 EMN53'}
WATCH={'A196-01','A196-02','A196-12'};BLOCKED={'F40-04','F40-13'}


def fmt(v,percent=False):
    if v is None or pd.isna(v):return '不可观察'
    return f'{v:.2%}' if percent else f'{v:.5g}'


def micro_case(item,episode):
    folder=DETAIL/item/episode['kind'];role='candidate'
    life=pd.read_parquet(folder/(role+'_lifecycles.parquet'))
    path=pd.read_parquet(folder/(role+'_path.parquet'))
    bycode=path.groupby('ts_code').pnl_contribution_cny.sum()
    code=bycode.idxmax() if episode['kind']=='best_active' else bycode.idxmin()
    subset=life[life.ts_code.eq(code)]
    if subset.empty:return {'status':'no held lifecycle for attribution-only event','instrument':code}
    lc=subset.sort_values('pnl_cny',ascending=episode['kind']!='best_active').iloc[0]
    boundary=pd.read_parquet(folder/(role+'_boundary_orders.parquet'))
    buys=boundary[boundary.ts_code.eq(code)&boundary.trade_date.eq(lc.entry)&boundary.fill_quantity.gt(0)]
    if buys.empty:return {'status':'no entry fill (source action or boundary); inspect archived chain','instrument':code}
    buy=buys.iloc[0];trace=pd.read_parquet(DETAIL/item/'decision_trace.parquet')
    selected=trace[trace.ts_code.eq(code)&trace.formation_date.eq(buy.formation)]
    if selected.empty:return {'status':'source unavailable in qualified decision cohort; inspect archived fill','instrument':code}
    signal=selected.iloc[0]
    assert signal.candidate_weight>0
    sell=boundary[boundary.ts_code.eq(code)&boundary.trade_date.eq(lc['exit'])&boundary.fill_quantity.lt(0)]
    rank=signal.get('rank_before_industry_cap',signal.get('rank_before_family_cap'))
    return {'status':'complete','instrument':code,'formation':buy.formation,'feature':signal.feature,'rank_before_caps':rank,
            'available_at':signal.get('available_at',str(pd.Timestamp(buy.formation).date())+' 23:59:00+08:00'),'fiscal_period':signal.get('end_date'),
            'target_weight':signal.candidate_weight,'control_weight_same_instrument':signal.control_weight,'entry':buy.trade_date,'entry_quantity':int(buy.fill_quantity),'entry_price':buy.execution_price,
            'entry_status':buy.status,'window_pnl_cny':float(bycode.loc[code]),'whole_holding_pnl_cny':lc.pnl_cny,'close_mfe':lc.close_mfe,'close_mae':lc.close_mae,
            'exit':lc['exit'],'exit_quantity':int(sell.fill_quantity.sum()) if len(sell) else None,'exit_price':float(sell.execution_price.iloc[-1]) if len(sell) else None,
            'exit_reason':lc.exit_reason,**{f'exit_forward_{h}':lc[f'exit_forward_{h}'] for h in [1,5,20,60]},'sample_end_open':pd.isna(lc['exit'])}


def main():
    historical=read_json(ROOT/'reports/initial-v1/research_summary.json');old={d['item_id']:d for d in read_json(ROOT/'reports/initial-v1/decision_index.json')['decisions']}
    summaries={p.parent.name:read_json(p) for p in DETAIL.glob('*/summary.json')};assert len(summaries)==60
    rows=[];decisions=[];micro=[]
    (OUT/'items').mkdir(exist_ok=True)
    for m in historical['results']:
        item=m['item_id'];s=summaries[item];editor=EDITORIAL[item]
        status='watch_insufficient_evidence' if item in WATCH else 'blocked_execution_contract' if item in BLOCKED else 'close_exact_design'
        cases=[{'kind':ep['kind'],**micro_case(item,ep)} for ep in s['episodes']];micro.extend({'item':item,**c} for c in cases)
        decision={**old[item],'previous_decision':old[item]['decision'],'decision':status,'expert_judgment':editor['expert_judgment'],'next_step':editor['next_step'],
                  'evidence':f'reports/second-pass-v1/items/{item}.md','detail':f'artifacts/review/second-pass-v1/{item}/summary.json','detail_sha256':file_hash(DETAIL/item/'summary.json'),
                  'historical_execution_qualified':m['lane']!='bank_fire_cashflow','deployment_allowed':False,'review_depth':'full_economic_and_micro_diagnostic'}
        decisions.append(decision);rows.append({**m,'previous_decision':m['decision'],'decision':status,'economic_pass':item in WATCH,'historical_economic_pass':m['economic_pass'],'scientific_pass':False,'deep_review_completed':True})
        a=s['candidate'];b=s['control']
        support=[f'{label}{m[field]*100:.2f}pp' for field,label in [('annual_return_gap','正常净增益'),('cost_return_gap','高成本增益'),('delay_return_gap','额外延迟增益'),('reverse_return_gap','相对反向信息增益')] if m[field]>0]
        support_text='可观察支持：'+'；'.join(support)+'。这些历史相对改善不能识别因果或替代完整门槛。' if support else '本轮在正常、高成本、额外延迟和反向比较中均没有正净增益支持；经济解释本身只是待证伪的假设。'
        lines=[f'# {item} · {m["mechanism"]}','',f'深度复盘结论：**{LABEL[status]}**。原机器结论：{m["decision"]}。研究轮次继承，不新增一轮，不是样本外确认。','',
               editor['economic_mechanism'],'',editor['expert_judgment'],'',
               '## 支持、反证与机制辨识','',f"原账户年化 {m['annual_return']:.2%}，控制 {m['control_annual_return']:.2%}，增益 {m['annual_return_gap']*100:.2f}pp；最大回撤 {m['max_drawdown']:.2%}；15项Holm p={m['p_holm_15']:.3f}。原风险/年度/反向/成本失败门槛：{m['failed_gates']}。",'',
               f"固定成交的净主动损益 {s['net_active_pnl_cny']:.2f}元 = 加回费用和已实现股息税后的毛主动 {s['fixed_fill_gross_active_pnl_cny']:.2f}元 + 摩擦节省 {s['fee_tax_saving_cny']:.2f}元。这条等式逐日闭合，不能当作零成本重新回测；省下费用还会影响未来可买数量，毛加回未模拟该反事实。",'',
               f"实际平均投入 {a['mean_invested_weight']:.1%}/{b['mean_invested_weight']:.1%}，中位持有观察日 {a['median_holding_sessions']:.0f}/{b['median_holding_sessions']:.0f}，成交 {a['filled_orders']}/{b['filled_orders']}笔。候选低于最低佣金金额门槛的成交 {a['orders_under_minimum_commission_notional']}笔。同为行业匹配或同族目标不等于持仓路径和风险相同。",'',
               support_text+f" 最强反证同时包括绝对收益、风险、年度不稳和上面的经济反解释。没有任何项目获得独立样本外或部署资格。入选原始特征中位数 {fmt(s.get('selected_feature',{}).get('median'))}，其中零值比例 {fmt(s.get('selected_feature',{}).get('zero_fraction'),True)}；不能用因子名字替代实际公式符号。",'',
               '## 五类窗口的买卖与持仓链路','',
               '窗口按冻结规则事后选择：主动最差/最好、主动收益中位附近、最大回撤谷底附近损伤、对照上涨时的错失。它们是诊断样本，可以重叠；“最好”仍可能亏损。每窗候选与对照的全部订单、状态、逐日持仓和完整生命周期另存，不只保留下面这一笔。', '',
               '| 情景 | 时间 | 候选/对照收益 | 主要案例 |', '| --- | --- | --- | --- |']
        for ep,c in zip(s['episodes'],cases):
            text=f"{c.get('instrument')}：{c['status']}"
            if c['status']=='complete':text=f"{c['instrument']} 窗口损益{c['window_pnl_cny']:.0f}元，形成排名{fmt(c['rank_before_caps'])}"
            lines.append(f"| {ep['kind']} | {str(ep['start'])[:10]}—{str(ep['end'])[:10]} | {ep['candidate_return']:.2%}/{ep['control_return']:.2%} | {text} |")
        for c in cases:
            if c['status']!='complete':continue
            lines += ['',f"**{c['kind']} · {c['instrument']}**：形成日{str(c['formation'])[:10]}，当时特征{fmt(c['feature'])}、上限筛选前排名{fmt(c['rank_before_caps'])}、目标{c['target_weight']:.2%}（对照同证券{c['control_weight_same_instrument']:.2%}）。可知时点{c['available_at']}"+(f"，财报期{str(c['fiscal_period'])[:10]}。" if c.get('fiscal_period') is not None else '。'),
                      f"{str(c['entry'])[:10]}实际买入{c['entry_quantity']}股，开盘价{c['entry_price']:.4f}，状态{c['entry_status']}；整段持仓净贡献{c['whole_holding_pnl_cny']:.2f}元。退出{str(c['exit'])[:10] if pd.notna(c['exit']) else '样本末仍持有'}，原因{c['exit_reason']}，卖出价{fmt(c['exit_price'])}。",
                      f"收盘资产路径最大有利/不利变化{fmt(c['close_mfe'],True)}/{fmt(c['close_mae'],True)}；退出收盘后1/5/20/60交易日路径依次为"+'/'.join(fmt(c[f'exit_forward_{h}'],True) for h in [1,5,20,60])+'。']
        lines += ['', '上述路径使用分红/送转调整后的标的收盘，不是逐笔交易MFE/MAE：入口从买入当日收盘起，出口收盘已晚于开盘卖出；没有盘中高低价、可卖份额和税费的反事实账户。实际净损益以账簿为准。退出后路径不能反推当时应该预知的买卖点；样本尾端/缺价/未裁决行动显示不可观察。', '',
                  '## 下一步与重开条件','',editor['next_step'],'',
                  '公开可知且违反既定规则才属于可避免错误；未来价格回撤本身不是当时已有的信息。对年度财务因素，数据是当前供应商修订版本，公告日滞后和550天过期检查无法恢复首发历史。任何新假设需预冻结来源、控制、风险/成本阈值及停止规则；不根据这五段窗口寻优。','',
                  f"完整证据：[summary](../../../artifacts/review/second-pass-v1/{item}/summary.json)、[事前排名](../../../artifacts/review/second-pass-v1/{item}/decision_trace.parquet)、[候选生命周期](../../../artifacts/review/second-pass-v1/{item}/candidate_lifecycles.parquet)、[对照生命周期](../../../artifacts/review/second-pass-v1/{item}/control_lifecycles.parquet)。原生账户身份：{old[item]['account_id']}。"]
        if 'cashflow' in s:
            h=s['cashflow']['candidate_withdrawal'];lines+=['','## 家庭现金桥接','',f"初始现金{h['opening_cash']:.0f} + 卖出{h['gross_sale_cny']:.2f} − 买入{h['gross_buy_cny']:.2f} + 已付分红{h['paid_dividends']:.2f} − 费用{h['fees']:.2f} − 股息税{h['dividend_tax']:.2f} − 提款{h['withdrawals']:.2f} = 期末现金{h['closing_cash']:.2f}元；期末应收{h['closing_receivables']:.2f}元未当可支用现金。",
               f"税后已付股息/提款为{h['paid_dividends_after_realized_tax_over_spending']:.1%}，平均现金权重{h['mean_cash_weight']:.1%}，最低现金{h['minimum_cash']:.2f}元。国债ETF实际最大市值为0。现金可互换，不能把每一元支出机械归给某笔卖出；本桥接只能证明资金守恒，无法证明永续退休能力。"]
        (OUT/'items'/f'{item}.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    write_json(OUT/'decision_index.json',{'schema':'research_memory.v2','review':'second-pass-v1','decisions':decisions})
    lane_summary={}
    for lane,old_stats in historical['lanes'].items():
        chosen=[r for r in rows if r['lane']==lane];counts=Counter(r['decision'] for r in chosen)
        lane_summary[lane]={**old_stats,'economic_pass':sum(r['economic_pass'] for r in chosen),'decision_counts':dict(counts),'deep_review_completed':15,'scientific_pass':0,'deployment_pass':0}
        lines=[f'# {NAMES[lane]} · 深度复盘索引','','完整经济判断见各子项卡；lane复盘正文见[总报告](README.md)。15项全部完成五类窗口、候选/对照、实际成交与退出路径诊断。','','| 子项 | 年化 | 相对增益 | 回撤 | 本次决策 | 核心判断 |','| --- | ---: | ---: | ---: | --- | --- |']
        for r in chosen:lines.append(f"| [{r['item_id']}](items/{r['item_id']}.md) | {r['annual_return']:.2%} | {r['annual_return_gap']*100:.2f}pp | {r['max_drawdown']:.2%} | {LABEL[r['decision']]} | {EDITORIAL[r['item_id']]['expert_judgment']} |")
        (OUT/(lane+'.md')).write_text('\n'.join(lines)+'\n',encoding='utf-8')
    write_json(OUT/'research_summary.json',{'release':'second-pass-v1','effective_run':'initial-v2','completed':60,'full_deep_review_completed':True,'review_depth':'economic_cards_and_five_micro_windows_per_item','lanes':lane_summary,'results':rows})
    write_json(OUT/'micro_cases.json',{'cases':micro,'completed_chains':sum(m['status']=='complete' for m in micro),'selection':'representative instrument per window; full both-account path retained','path_limit':'close-only diagnostic asset paths, not intraday executable MFE/MAE'})
    print('60 cards published',dict(Counter(d['decision'] for d in decisions)),'complete representative chains',sum(m['status']=='complete' for m in micro))


if __name__=='__main__':main()
