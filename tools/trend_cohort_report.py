"""Describe every completed historical cohort, with full account attribution."""
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity.contracts import verify_ref
from trend_review import attribute

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-continuous-v1'
REPORT=ROOT/'reports/trend-continuous-v1'


def ref(path):
    return {'path':str(Path(path).resolve()),'sha256':file_hash(path)}


def main():
    latest=read_json(OUT/'cohort-validation-latest.json')
    results=read_json(verify_ref(latest['finding']['results_ref'],ROOT))
    require_count=len(results)
    assert require_count==17 and latest['finding']['execution_status']=='completed'
    rows=[];attributions={};lot_checks=[]
    runtime=read_json(verify_ref(read_json(Path(latest['root'])/'request.json')['runtime_ref'],ROOT))
    quotes=pd.read_parquet(verify_ref(runtime['sources']['quotes'],ROOT))
    quotes['trade_date']=pd.to_datetime(quotes.trade_date).dt.strftime('%Y-%m-%d')
    quotes=quotes.set_index(['trade_date','ts_code'])
    for result in results:
        c=result['cohort'];normal=result['comparisons']['deployed']['normal']
        a,b=normal['candidate'],normal['control']
        folder=Path(latest['root'])/c['window_id']/'evaluated'
        references=read_json(folder/'accounts.json')['accounts'];store=RunStore(folder)
        books={role:store.load_account(references[role]['account_id'],references[role]['identity'],required=True)[0]
               for role in ['candidate:normal','deployed:normal','control:no_trend:normal']}
        details={role:attribute(book)[0] for role,book in books.items()}
        attributions[c['window_id']]=details
        if c['cohort']=='recent':
            targets=books['candidate:normal']['targets'];first=targets.formation_date.min()
            for target in targets[targets.formation_date.eq(first)].itertuples():
                close=float(quotes.loc[(str(first),target.ts_code),'close'])
                shares=int(target.target_weight*10000/close//100)*100
                lot_checks.append({'cohort':c['window_id'],'formation_date':str(first),'ts_code':target.ts_code,
                    'target_weight':target.target_weight,'raw_close':close,'target_cash':target.target_weight*10000,
                    'one_lot_value':100*close,'whole_lot_target_shares':shares,'ticket_meets_500':shares*close>=500})
        normal_four=all(result['numeric_checks'][k] for k in ['normal:return','normal:volatility','normal:drawdown','normal:sharpe'])
        raw_dominance=normal['annual_return_gap']>0 and normal['volatility_increment']<=0 and normal['drawdown_increment']<=0
        rows.append({'window_id':c['window_id'],'cohort':c['cohort'],'start':c['start_date'],'end':c['end_date'],
            'sessions':c['expected_return_sessions'],'candidate_total_return':a['total_return'],'base_total_return':b['total_return'],
            'candidate_annual_return':a['annual_return'],'base_annual_return':b['annual_return'],
            'annual_gap':normal['annual_return_gap'],'candidate_volatility':a['annual_volatility'],'base_volatility':b['annual_volatility'],
            'candidate_drawdown':abs(a['max_drawdown']),'base_drawdown':abs(b['max_drawdown']),
            'candidate_sharpe':a['sharpe'],'base_sharpe':b['sharpe'],
            'cost_annual_gap':result['comparisons']['deployed']['cost']['annual_return_gap'],
            'delay_annual_gap':result['comparisons']['deployed']['delay']['annual_return_gap'],
            'no_trend_annual_gap':result['comparisons']['control:no_trend']['normal']['annual_return_gap'],
            'raw_dominance':raw_dominance,'normal_four_gates':normal_four,
            'three_paths_and_controls':result['numeric_pass'],
            'es95_pass':result['qualification']['checks']['risk_exposure'],
            'power':result['qualification']['power']['power'],
            'candidate_fees':sum(details['candidate:normal']['fees_cny'].values()),
            'base_fees':sum(details['deployed:normal']['fees_cny'].values()),
            'candidate_mean_gross':sum(details['candidate:normal']['average_nav_weight'].values()),
            'base_mean_gross':sum(details['deployed:normal']['average_nav_weight'].values()),
            'failed_checks':','.join(k for k,v in result['numeric_checks'].items() if not v)})
    frame=pd.DataFrame(rows)
    review_root=OUT/'reviews/TREND-COHORT-VALIDATION-19';review_root.mkdir(parents=True,exist_ok=True)
    write_json(review_root/'cohort-attribution.json',attributions)
    write_json(review_root/'cohort-summary.json',rows)
    write_json(review_root/'initial-lot-feasibility.json',lot_checks)
    frame.to_csv(review_root/'cohort-metrics.csv',index=False,encoding='utf-8')
    groups=[]
    for group,f in frame.groupby('cohort',sort=False):
        groups.append({'cohort':group,'windows':len(f),'raw_dominance':int(f.raw_dominance.sum()),
            'normal_four_gates':int(f.normal_four_gates.sum()),
            'three_paths_and_controls':int(f.three_paths_and_controls.sum())})
    summary={'groups':groups,'raw_dominance_windows':frame.loc[frame.raw_dominance,'window_id'].tolist(),
        'normal_four_gate_windows':frame.loc[frame.normal_four_gates,'window_id'].tolist(),
        'three_paths_and_controls_windows':frame.loc[frame.three_paths_and_controls,'window_id'].tolist(),
        'formal_replacement_qualified':0,'source_results_ref':latest['finding']['results_ref']}
    write_json(review_root/'summary.json',summary)
    bundle=CentralStore().freeze_tree(review_root)
    pct=lambda x:f'{x*100:.2f}%'
    lines=['# 首个趋势候选：17个独立起账 cohort','',
        '2026-09-11，父候选 `TREND-CROSSASSET-18`，验证 `TREND-COHORT-VALIDATION-19`。每个窗口从 10000 元空仓开始，重新产生实际订单、现金、持仓和 NAV；每组含候选、实际每日 Base、去趋势对照、现金四角色，及普通／双倍滑点／T+2三路径，共204账户。',
        '', '所有17窗口沿用原 Base 合同，未根据新结果筛选。保持原候选的全局20日形成日历；初次进入窗口时在次日开盘建立当时已知目标，后续按原日历运行。下面收益从各窗口首个收益日计算，排除初始零收益形成行。年化值仅用于同窗口比较。',
        '', '| cohort组 | 窗口数 | 普通路径收益更高且波动/回撤不增 | 普通四项门槛 | 三路径及对照筛选 |',
        '| --- | ---: | ---: | ---: | ---: |']
    for g in groups:lines.append(f"| {g['cohort']} | {g['windows']} | {g['raw_dominance']} | {g['normal_four_gates']} | {g['three_paths_and_controls']} |")
    lines += ['', '普通四项门槛为年化增益至少1个百分点、波动和回撤不增加、Sharpe增益至少0.1。三路径及对照筛选另要求加压路径的原收益风险门槛、现金和去趋势对照胜出。ES、功效、首发数据、容量及未来确认仍单独列入正式资格，不能把此表筛选通过称为完整替代通过。',
        '', '| 窗口 | 收益区间 | 候选累计 | Base累计 | 候选年化 | Base年化 | 波动：候选/Base | 回撤：候选/Base | 三路径及对照 |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |']
    for r in rows:
        lines.append(f"| {r['window_id']} | {r['start']}—{r['end']} | {pct(r['candidate_total_return'])} | {pct(r['base_total_return'])} | {pct(r['candidate_annual_return'])} | {pct(r['base_annual_return'])} | {pct(r['candidate_volatility'])}/{pct(r['base_volatility'])} | {pct(r['candidate_drawdown'])}/{pct(r['base_drawdown'])} | {'通过' if r['three_paths_and_controls'] else '未通过'} |")
    lines += ['', '这些是选择候选后进行的历史稳健性验证，窗口之间存在重叠，不是17个独立经济机制，也不是未来样本外。完整替代资格仍为0。全窗口优势、某一 cohort 优势与通过完整替代合同是不同结论，均分别保存。',
        '', '普通四项通过的10个窗口：full_supported；official_four 的02／03／04；nonoverlap 的06／07／09／10；recent_bridge 和 v1_recent。加入成本、延后及对照后，仅剩6个：full_supported；official_four 的02／03；nonoverlap 的06／09／10。',
        '', '不能省略的失败：wf_01 及 nonoverlap_01／02／03 的普通波动高于 Base；nonoverlap_04 虽然少亏且波动/回撤更低，但亏于现金且 Sharpe 改善不足；nonoverlap_05 收益落后；nonoverlap_08 收益和回撤同时落后。wf_04、nonoverlap_07 及两个近期窗口虽胜过 Base，却不能胜过去掉趋势的对照。',
        '', '全历史窗口的原因分解（均为净账户结果，不能解释为完整因果分解）：',
        '', '| 账户 | 年化收益 | 平均实际仓位 | 佣金 |',
        '| --- | ---: | ---: | ---: |',
        '| 实际每日 Base | -4.05% | 16.46% | 1805元 |',
        '| 七资产去趋势对照 | 2.88% | 39.71% | 165元 |',
        '| 七资产长期趋势候选 | 4.69% | 37.70% | 460元 |',
        '', '去趋势对照已经形成了相对 Base 的大部分差额；在相同资产、风险规则和执行粒度下，加上趋势条件再增加约1.81个百分点年化。趋势候选的佣金比去趋势对照高，不能把趋势增量解释成进一步降低交易费用。候选比 Base 少付1345元佣金，而其净利润差额为4531.46元；两者是账目描述，不能把佣金差直接视为独立的可交易策略。',
        '', '候选全历史净利润2632.29元，其中黄金974.42元、日经675.16元，合计62.67%；有色372.68元、豆粕222.91元、沪深300为203.84元、能源化工155.80元、恒生27.48元。候选实际仓位高于 Base，但其资产组合的实际波动和回撤更低；不能将优势归为“比 Base 更轻仓”。',
        '', '胜出阶段的驱动也不同：2022年度窗口净利润345.82元，豆粕贡献466.06元并抵消其他损失；2023年度窗口净利润285.95元，日经和黄金合计465.12元。nonoverlap_08 的亏损集中在豆粕、能源化工及有色，分别为-138.46／-108.06／-58.88元。该阶段不能用全历史黄金盈利掩盖。',
        '', '近期独立起账暴露实际配置门槛。2025-12-01 黄金目标497.08元，但一手916.10元；日经取整后的200股只有365.60元，低于500元最低订单额。2026-04-09 首次形成时，七只目标按整手取整后都达不到最低订单条件；之后才有部分资产形成实际持仓。两个近期窗口候选均只持有过恒生、有色和豆粕。该限制已真实进入账户，不能用名义七资产权重解释为实际七资产分散，也不能将早期账户继承的持仓当作近期空仓可买入。',
        '', 'recent_bridge 候选累计2.30%，去趋势对照4.75%；主要差额来自对照的能源化工盈利177.00元及更少的恒生损失。v1_recent 候选累计1.6502%，去趋势对照1.6630%，趋势条件没有提供正增量。全历史1个百分点年化效果的规划功效约9.13%，仍低于80%；这些历史窗口不会补成未来确认。',
        '', f"细项、成本和归因的 NAS 清单 SHA256：`{bundle['sha256']}`。",'']
    (REPORT/'cohort-review.md').write_text('\n'.join(lines),encoding='utf-8')
    frame.to_csv(REPORT/'cohort-metrics.csv',index=False,encoding='utf-8')
    write_json(REPORT/'cohort-evidence.json',{'source':latest,'review_bundle':bundle,'summary':summary})
    print(frame[['window_id','candidate_annual_return','base_annual_return','candidate_volatility','base_volatility',
                 'candidate_drawdown','base_drawdown','normal_four_gates','three_paths_and_controls']].to_string(index=False),flush=True)
    print('GROUPS',groups,flush=True)


if __name__=='__main__':main()
