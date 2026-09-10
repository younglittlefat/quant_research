"""Render reviewed FSTA conclusions and register them with refreshed memory."""
from collections import Counter
from pathlib import Path
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.lanes.fsta_definitions import LANE,POLICY
from publish_research import publish

ROOT=Path(__file__).resolve().parents[1];REPORT=ROOT/'reports/fsta-round02'


def pct(x):return f'{x*100:.4f}%'


def main():
    draft=read_json(REPORT/'review_results.json');rows=draft['results']
    editorial=read_json(REPORT/'primary_review.json')['items']
    contract=read_json(REPORT/'research_contract.json');specs={s['item_id']:s for s in contract['experiments']}
    details={d['item_id']:d for d in read_json(REPORT/'deep_evidence.json')['items']}
    verification=read_json(REPORT/'evidence_verification.json')
    assert verification['status']=='passed' and len(rows)==15 and {r['item_id'] for r in rows}==set(editorial)==set(specs)
    decisions=[]
    (REPORT/'items').mkdir(exist_ok=True)
    for r in rows:
        item=r['item_id'];d=details[item];s=specs[item];e=editorial[item]
        windows=read_json(ROOT/d['trace']['windows'])
        r['deep_review_completed']=True
        r['expert_judgment']=e['judgment']
        lines=[f'# {item} · {r["mechanism"]}', '',f'结论：`{r["decision"]}`。{e["judgment"]}', '',
               '## 假设与比较', '', s['hypothesis'], '', '`'+s['formula']+'`', '',
               '比较固定为1亿元、历史非银成员、月末调仓、20bps单边费用、2017-01-03至2026-06-09。Base已修正停牌/退市估值；没有用未修正旧指标抬高超额收益。', '',
               '| 指标 | 候选 | 修正Base或增量 |','| --- | ---: | ---: |',
               f'| 年化收益 | {pct(r["annual_return"])} | Base {pct(r["control_annual_return"])}；差 {r["annual_return_gap"]*100:+.4f}pp |',
               f'| 年化波动 | {pct(r["annual_volatility"])} | 差 {r["volatility_increment"]*100:+.4f}pp |',
               f'| 最大回撤幅度 | {pct(abs(r["max_drawdown"]))} | 差 {r["drawdown_increment"]*100:+.4f}pp |',
               f'| Sharpe | {r["sharpe"]:.5f} | 差 {r["sharpe_gap"]:+.5f} |',
               f'| 累计净主动损益 | {d["net_active_pnl_cny"]:,.2f}元 | 固定成交毛主动 {d["fixed_fill_gross_active_pnl_cny"]:,.2f}元 |',
               f'| 费用节约 | {d["fee_tax_saving_cny"]:,.2f}元 | 负数表示额外费用；无单独分红税模型 |', '',
               '固定成交毛收益只用于归因，不能当作重新运行的零成本账户。Sharpe无风险利率设为0，所有候选同口径。', '',
               '## 压力、稳定性与容量', '',
               '| 检查 | 候选相对比较的年化收益差 |','| --- | ---: |']
        for cost,cm in d['cost_ladder'].items():lines.append(f'| 同条件 {cost}bps | {cm["annual_return_gap"]*100:+.4f}pp |')
        for label,key in [('额外延迟一天','delay_return_gap'),('相对反向信号','reverse_return_gap'),('相对随机排名','random_return_gap')]:
            lines.append(f'| {label} | {r[key]*100:+.4f}pp |')
        for label,cm in d['cohorts'].items():lines.append(f'| {label} | {cm["annual_return_gap"]*100:+.4f}pp |')
        lines+=['',f'15项Holm校正p={r["p_holm_15"]:.6f}；同样本20日块bootstrap并不产生独立样本外证据。',
                f'平均投资比例 {pct(r["average_invested_weight"])}，最大单名权重 {pct(r["max_single_weight"])}，已成交订单ADV覆盖 {pct(r["adv_coverage"])}，最大可计算ADV参与率 {pct(r["max_adv_participation"])}。',
                'ADV缺失/零不记为通过；日频连续份额模型允许此类成交，因此本轮不能授予实际执行资格。',
                f'未通过条件：{", ".join(r["failed_gates"])}。经济门槛通过={r["economic_pass"]}，科学/部署晋级=False。', '',
                '## 收益来源与五类微观窗口', '',
                f'对Base回归beta={d["factor_attribution"]["control"]["beta"]:.5f}，年化截距={pct(d["factor_attribution"]["control"]["annual_intercept"])}；这是事后诊断，不是中性alpha。', '',
                '| 场景（按20日相对日收益和选取） | 范围 | 主动金额 | 最大贡献差异股票 | 最近实际调仓及目标 |',
                '| --- | --- | ---: | --- | --- |']
        for w in windows:
            if w['status']!='reconstructed':lines.append(f'| {w["label"]} | 无符合案例 | — | — | — |');continue
            t=w['candidate_entry'];latest=t.get('latest_filled_order',{});target=t.get('latest_filled_target',[])
            weight=pct(target[0]['target_weight']) if target else '无候选目标'
            lines.append(f'| {w["label"]} | {w["start"][:10]}—{w["end"][:10]} | {w["active_pnl_cny"]:,.0f}元 | {w["largest_instrument"]} | {str(latest.get("trade_date","无成交"))[:10]} / {weight} |')
        lines+=['','场景可能重叠，不当作独立样本。相对收益最好不保证同金额损益为正，因为两账户历史净值不同。完整证据同时保存首次实际入场、最近调仓、形成特征、窗口订单、来源价格和1/5/20/60日后续收盘路径；后续价格仅供诊断，不能回流信号。', '',
                f'全样本逐日金额核算最大残差 {r["max_pnl_reconciliation_error_cny"]:.3g}元。日线不能恢复盘中MAE/MFE。', '',
                '## 来源与后续预算', '',
                '市场/宏观信息至少延迟一个交易日；财务按可用公告时点加一个交易日，过旧年报不入信号。历史成员和财报是当前提供方版本，无法恢复所有首发修订历史。', '',
                e['next_step'], '',
                f'详细账簿与窗口：`{d["trace"]["windows"]}`；速查 `python tools/research_status.py --item {item}`。']
        path=REPORT/'items'/f'{item}.md';path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
        result=read_json(ROOT/'artifacts/runs/fsta-round02'/LANE/'items'/item/'result.json')
        detail=ROOT/'artifacts/review/fsta-round02'/item/'summary.json'
        decisions.append({'item_id':item,'lane':LANE,'round':2,'decision':r['decision'],'formula':s['formula'],'formula_key':s['formula_key'],
            'source_identities':contract['source_identities'],'account_id':result['accounts']['candidate']['account_id'],
            'evidence':path.relative_to(ROOT).as_posix(),'detail':detail.relative_to(ROOT).as_posix(),'detail_sha256':file_hash(detail),
            'expert_judgment':e['judgment'],'next_step':e['next_step'],'failure_reasons':r['failed_gates'],
            'reopen_rule':'Materially different economic mechanism, independently new prospective evidence, or verified source/accounting correction; no relabeling or threshold-only tuning.',
            'review_depth':'full_economic_and_micro_diagnostic','historical_execution_qualified':False,'deployment_allowed':False})
    counts=dict(Counter(r['decision'] for r in rows))
    summary={'release':'fsta-round02','effective_run':'fsta-round02','completed':15,'results':rows,
        'review_depth':'full_economic_and_micro_diagnostic','full_deep_review_completed':True,
        'lanes':{LANE:{'round':2,'planned':15,'completed':15,'deep_review_completed':15,'economic_pass':sum(r['economic_pass'] for r in rows),
                      'scientific_pass':0,'deployment_pass':0,'decision_counts':counts}},
        'scope':POLICY['evidence_scope'],'evidence_verification_sha256':file_hash(REPORT/'evidence_verification.json')}
    write_json(REPORT/'research_summary.json',summary)
    write_json(REPORT/'decision_index.json',{'decisions':decisions,'reviewer':'primary agent','round':2})
    write_json(REPORT/'publication_receipt.json',publish(LANE,'fsta-round02'))
    print({'completed':15,'decisions':counts,'published_memory':75})


if __name__=='__main__':main()
