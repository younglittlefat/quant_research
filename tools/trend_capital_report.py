"""Read every completed capital cohort and describe, without selecting outcomes."""
from pathlib import Path

import pandas as pd

from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.contracts import require,verify_ref
from trend_capital_validation import ROOT,OLD,OUT,TRIAL,ref
from trend_review import attribute

REPORT=ROOT/'reports/trend-capital-v1'


def main():
    latest=read_json(OUT/'cohort-validation-latest.json')
    require(latest['finding']['execution_status']=='completed' and latest['finding']['accounts']==204,'need all completed accounts')
    root=Path(latest['root']);results=read_json(verify_ref(latest['finding']['results_ref'],ROOT))
    request=read_json(root/'request.json');capital=request['execution']['initial_cash']
    require(capital==100000. and len(results)==17,'capital or cohort inventory differs')
    runtime_ref=read_json(root/'execution-receipt.json')['runtime_ref']
    runtime=read_json(verify_ref(runtime_ref,ROOT))
    quotes=pd.read_parquet(verify_ref(runtime['sources']['quotes'],ROOT))
    quotes['trade_date']=pd.to_datetime(quotes.trade_date).dt.strftime('%Y-%m-%d')
    quotes=quotes.set_index(['trade_date','ts_code'])
    previous={r['window_id']:r for r in read_json(OLD/'reviews/TREND-COHORT-VALIDATION-19/cohort-summary.json')}
    rows=[];attributions={};lot_checks=[];qualifications={}
    for result in results:
        c=result['cohort'];normal=result['comparisons']['deployed']['normal'];a,b=normal['candidate'],normal['control']
        folder=root/c['window_id']/'evaluated';store=RunStore(folder)
        references=read_json(folder/'accounts.json')['accounts']
        books={role:store.load_account(references[role]['account_id'],references[role]['identity'],required=True)[0]
            for role in ['candidate:normal','deployed:normal','control:no_trend:normal']}
        require(all(float(book['execution_contract'].iloc[0].initial_cash)==capital for book in books.values()),'mixed-capital comparison')
        details={role:attribute(book)[0] for role,book in books.items()};attributions[c['window_id']]=details
        for role,book in books.items():
            details[role]['slippage_cny']=float(book['fills'].slippage_cost.sum())
            # The ledger also records zero-balance corporate-action/closed rows.
            details[role]['held_symbols']=sorted(set(book['positions'].loc[book['positions'].position_after.gt(0),'ts_code']))
            details[role]['filled_orders']=int(book['fills'].fill_quantity.ne(0).sum())
            if role!='deployed:normal':
                require(set(details[role]['held_symbols'])<=set(request['trial']['candidate']['config']['symbols']),
                    'reported candidate/control holdings leave the frozen seven-asset scope')
        require(abs(details['candidate:normal']['total_pnl_cny']-a['total_return']*capital)<1e-6,'attribution differs from paired return')
        qualifications[c['window_id']]=result['qualification']
        if c['cohort']=='recent':
            targets=books['candidate:normal']['targets'];first=targets.formation_date.min()
            for target in targets[targets.formation_date.eq(first)].itertuples():
                close=float(quotes.loc[(str(first),target.ts_code),'close']);shares=int(target.target_weight*capital/close//100)*100
                lot_checks.append({'cohort':c['window_id'],'formation_date':str(first),'ts_code':target.ts_code,
                    'target_weight':target.target_weight,'raw_close':close,'target_cash':target.target_weight*capital,
                    'one_lot_value':100*close,'whole_lot_target_shares':shares,'ticket_meets_500':shares*close>=500})
        normal_four=all(result['numeric_checks'][k] for k in ['normal:return','normal:volatility','normal:drawdown','normal:sharpe'])
        old=previous[c['window_id']]
        rows.append({'window_id':c['window_id'],'cohort':c['cohort'],'start':c['start_date'],'end':c['end_date'],
            'sessions':c['expected_return_sessions'],'initial_cash':capital,
            'candidate_total_return':a['total_return'],'base_total_return':b['total_return'],
            'candidate_annual_return':a['annual_return'],'base_annual_return':b['annual_return'],
            'annual_gap':normal['annual_return_gap'],'candidate_volatility':a['annual_volatility'],'base_volatility':b['annual_volatility'],
            'candidate_drawdown':abs(a['max_drawdown']),'base_drawdown':abs(b['max_drawdown']),
            'candidate_sharpe':a['sharpe'],'base_sharpe':b['sharpe'],
            'cost_annual_gap':result['comparisons']['deployed']['cost']['annual_return_gap'],
            'delay_annual_gap':result['comparisons']['deployed']['delay']['annual_return_gap'],
            'no_trend_annual_return':result['comparisons']['control:no_trend']['normal']['control']['annual_return'],
            'no_trend_annual_gap':result['comparisons']['control:no_trend']['normal']['annual_return_gap'],
            'raw_dominance':normal['annual_return_gap']>0 and normal['volatility_increment']<=0 and normal['drawdown_increment']<=0,
            'normal_four_gates':normal_four,'three_paths_and_controls':result['numeric_pass'],
            'es95_pass':result['qualification']['checks']['risk_exposure'],'power':result['qualification']['power']['power'],
            'replacement_eligible':result['qualification']['eligible'],
            'candidate_fees':sum(details['candidate:normal']['fees_cny'].values()),'base_fees':sum(details['deployed:normal']['fees_cny'].values()),
            'candidate_mean_gross':sum(details['candidate:normal']['average_nav_weight'].values()),
            'base_mean_gross':sum(details['deployed:normal']['average_nav_weight'].values()),
            'failed_checks':','.join(k for k,v in result['numeric_checks'].items() if not v),
            'previous_10000_candidate_annual_return':old['candidate_annual_return'],
            'previous_10000_base_annual_return':old['base_annual_return'],
            'previous_10000_annual_gap':old['annual_gap'],
            'previous_10000_three_paths_and_controls':old['three_paths_and_controls']})
    frame=pd.DataFrame(rows);folder=OUT/'reviews'/TRIAL;folder.mkdir(parents=True,exist_ok=True);REPORT.mkdir(exist_ok=True)
    groups=[{'cohort':group,'windows':len(f),'raw_dominance':int(f.raw_dominance.sum()),
        'normal_four_gates':int(f.normal_four_gates.sum()),'three_paths_and_controls':int(f.three_paths_and_controls.sum())}
        for group,f in frame.groupby('cohort',sort=False)]
    summary={'initial_cash':capital,'cohorts':17,'accounts':204,'groups':groups,
        'raw_dominance_windows':frame.loc[frame.raw_dominance,'window_id'].tolist(),
        'normal_four_gate_windows':frame.loc[frame.normal_four_gates,'window_id'].tolist(),
        'three_paths_and_controls_windows':frame.loc[frame.three_paths_and_controls,'window_id'].tolist(),
        'formal_replacement_qualified':int(frame.replacement_eligible.sum()),'source_results_ref':latest['finding']['results_ref'],
        'newly_passing_windows':frame.loc[frame.three_paths_and_controls & ~frame.previous_10000_three_paths_and_controls,'window_id'].tolist(),
        'newly_failing_windows':frame.loc[~frame.three_paths_and_controls & frame.previous_10000_three_paths_and_controls,'window_id'].tolist()}
    for name,value in [('cohort-summary',rows),('cohort-attribution',attributions),('initial-lot-feasibility',lot_checks),
        ('qualification',qualifications),('summary',summary)]:write_json(folder/(name+'.json'),value)
    frame.to_csv(folder/'cohort-metrics.csv',index=False,encoding='utf-8')
    frame.to_csv(REPORT/'cohort-metrics.csv',index=False,encoding='utf-8')
    pct=lambda x:f'{x*100:.2f}%'
    lines=['# 趋势跟踪：10万元同 cohort 收益风险比较','',
        f'2026-09-11。父候选 `TREND-CROSSASSET-18`；资金执行验收 `TREND-CAPITAL-ADMISSION-21`；同窗口验证 `{TRIAL}`。17个窗口、204个账户全部完成并归档。普通路径收益更高且波动/回撤不增加：{int(frame.raw_dominance.sum())}/17；普通四项门槛：{int(frame.normal_four_gates.sum())}/17；三路径及现金/去趋势对照：{int(frame.three_paths_and_controls.sum())}/17；正式替代资格：{int(frame.replacement_eligible.sum())}。','',
        '每个窗口中，实际每日部署策略、原七资产候选、去趋势对照与现金对照均从100,000元空仓独立起账；普通、双倍滑点及T+2三路径分别重新执行。部署策略使用冻结的实际每日原生函数和20只ETF；候选仍使用原七资产、252日正趋势、63日风险估计和全局20日调仓日历。新本金下候选及两对照的全部日目标权重已与原记录精确核对一致。','',
        '整手、500元最低订单额、至少5元佣金、数据版本和所有评价门槛保持不变。初次进入窗口时，在下一开盘执行当时已知目标；收益区间排除初始零收益形成行。没有继承持仓、截取已有净值或线性放大旧资金曲线。','',
        '| cohort组 | 窗口数 | 普通收益风险占优 | 普通四项门槛 | 三路径及对照 |',
        '| --- | ---: | ---: | ---: | ---: |']
    for g in groups:lines.append(f"| {g['cohort']} | {g['windows']} | {g['raw_dominance']} | {g['normal_four_gates']} | {g['three_paths_and_controls']} |")
    lines+=['','| 窗口 | 收益区间 | 累计：候选/Base | 年化：候选/Base | 波动：候选/Base | 最大回撤：候选/Base | 三路径及对照 |',
        '| --- | --- | ---: | ---: | ---: | ---: | --- |']
    for r in rows:lines.append(f"| {r['window_id']} | {r['start']}—{r['end']} | {pct(r['candidate_total_return'])}/{pct(r['base_total_return'])} | {pct(r['candidate_annual_return'])}/{pct(r['base_annual_return'])} | {pct(r['candidate_volatility'])}/{pct(r['base_volatility'])} | {pct(r['candidate_drawdown'])}/{pct(r['base_drawdown'])} | {'通过' if r['three_paths_and_controls'] else '未通过'} |")
    lines+=['','普通四项要求年化增益至少1个百分点、波动与回撤不增加、Sharpe增益至少0.1。三路径及对照进一步检查加压路径及相对现金和去趋势对照的收益。ES、统计功效、首发数据、容量、未来确认及影子切换仍属于正式资格。','',
        '| 窗口 | 旧1万元年化：候选/Base | 新10万元年化：候选/Base | 趋势相对去趋势年化增益 | 未通过的数值项 |',
        '| --- | ---: | ---: | ---: | --- |']
    def failure_labels(value):
        if not value:return '无'
        phases={'normal':'普通','cost':'双倍滑点','delay':'T+2'}
        metrics={'return':'收益增益','volatility':'波动','drawdown':'回撤','sharpe':'Sharpe增益'}
        labels=[]
        for key in value.split(','):
            if key=='control:cash':labels.append('未胜现金')
            elif key=='control:no_trend':labels.append('未胜去趋势')
            else:
                phase,metric=key.split(':');labels.append(phases[phase]+metrics[metric])
        return '、'.join(labels)
    for r in rows:lines.append(f"| {r['window_id']} | {pct(r['previous_10000_candidate_annual_return'])}/{pct(r['previous_10000_base_annual_return'])} | {pct(r['candidate_annual_return'])}/{pct(r['base_annual_return'])} | {r['no_trend_annual_gap']*100:.2f}个百分点 | {failure_labels(r['failed_checks'])} |")
    lines+=['','全部窗口包含重叠，且资金设置是在查看旧结果后由用户指定；本次为同机制的历史资金敏感性比较，不增加独立样本外证据。原1万元结果和失败预算保留。详细Sharpe、费用、仓位、功效及旧/新资金对照见同目录 `cohort-metrics.csv`。','']
    (REPORT/'cohort-review.md').write_text('\n'.join(lines),encoding='utf-8')
    print(frame[['window_id','candidate_annual_return','base_annual_return','candidate_volatility','base_volatility',
        'candidate_drawdown','base_drawdown','normal_four_gates','three_paths_and_controls']].to_string(index=False))
    print('SUMMARY',summary)
    print('FULL_ATTRIBUTION',attributions['full_supported'])
    for r in rows:
        if r['cohort']=='recent':print('RECENT',r['window_id'],attributions[r['window_id']])


if __name__=='__main__':main()
