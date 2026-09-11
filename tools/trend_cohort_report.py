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
    rows=[];attributions={}
    for result in results:
        c=result['cohort'];normal=result['comparisons']['deployed']['normal']
        a,b=normal['candidate'],normal['control']
        folder=Path(latest['root'])/c['window_id']/'evaluated'
        references=read_json(folder/'accounts.json')['accounts'];store=RunStore(folder)
        books={role:store.load_account(references[role]['account_id'],references[role]['identity'],required=True)[0]
               for role in ['candidate:normal','deployed:normal','control:no_trend:normal']}
        details={role:attribute(book)[0] for role,book in books.items()}
        attributions[c['window_id']]=details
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
        '', f"细项、成本和归因的 NAS 清单 SHA256：`{bundle['sha256']}`。",'']
    (REPORT/'cohort-review.md').write_text('\n'.join(lines),encoding='utf-8')
    frame.to_csv(REPORT/'cohort-metrics.csv',index=False,encoding='utf-8')
    write_json(REPORT/'cohort-evidence.json',{'source':latest,'review_bundle':bundle,'summary':summary})
    print(frame[['window_id','candidate_annual_return','base_annual_return','candidate_volatility','base_volatility',
                 'candidate_drawdown','base_drawdown','normal_four_gates','three_paths_and_controls']].to_string(index=False),flush=True)
    print('GROUPS',groups,flush=True)


if __name__=='__main__':main()
