"""Format native evidence and bind researcher-written economic analysis."""
from pathlib import Path
import json,sys
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT=Path.cwd();RUN='research-64b679907d8e4af49b0eaa4af5e28a16';LANE='adaptive_etf_rotation'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
def pct(value):return f'{value*100:.3f}%'
def main(index):
    d=read_json(ART/('expanded-designs.json' if (ART/'expanded-designs.json').exists() else 'frozen-designs.json'))['definitions'][int(index)-1];folder=ART/'candidates'/d['item_id'];out=folder/'evaluation'
    review=read_json(out/'development-review.json');result=read_json(out/'result.json');report=REPORT/'candidates'/d['item_id']
    analysis=read_json(report/'analysis.json')
    lines=['# '+d['name']+'：经济复盘','',analysis['decision'],'',
      'cohort：2021-07-01—2023-12-29，共609个正式交易日；5万元空仓起账。这是已暴露开发窗口，前三年片段包含2021下半年、2022和2023，不能称未来样本外。真实部署Base为当前每日函数的冻结前缀；中心没有认证的research champion。',
      '', '9个真实账户均以同资金/日期/原生100股整手、最低费用和开盘执行规则运行；普通5bps/T+1、成本20bps/T+1、延迟5bps/T+2。原功效只用4项普通/成本比较，延迟为描述性压力。年化收益/波动为百分数，最大回撤为负百分数，Sharpe无量纲，费用为CNY。原生commission_cny字段包含券商佣金及约定不利滑点，不是纯券商佣金；未伪造额外税项。全部ETF都是预先声明的可选目标，整手/费用/风险缩放可能使小目标无法持有，逐项核对实际持仓，不能声称连续权重精确实现。实际前63日回退Base，首候选规则日2021-09-30，输入就绪差异见收益前补充。','',
      '|情景/角色|年化收益|累计收益|年化波动|最大回撤|Sharpe|账户费用合计|平均现金|成交订单|',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for variant in ['normal','cost','delay']:
        for role in ['information','deployed','matched']:
            r=review['roles'][role+':'+variant];m=r['metrics']
            lines.append(f"|{variant}/{role}|{pct(m['annual_return'])}|{pct(m['total_return'])}|{pct(m['annual_volatility'])}|{pct(m['max_drawdown'])}|{m['sharpe']:.3f}|{r['fees_cny']:.2f}|{pct(r['mean_cash_weight'])}|{r['filled_orders']}|")
    lines+=['','|候选相对参照|年化收益差(pp)|波动增量(pp)|回撤幅度增量(pp)|','|---|---:|---:|---:|']
    for key,v in review['comparisons'].items():
        lines.append(f"|{key}|{v['annual_return_gap']*100:.3f}|{v['volatility_increment']*100:.3f}|{v['drawdown_increment']*100:.3f}|")
    labels={'hypothesis':'假设与历史关系','pnl_drivers':'盈亏来源','risk_and_regimes':'风险与阶段','cost_and_exposure':'费用与实际暴露','controls_and_qualification':'控制与原资格','decision':'研究决策'}
    for key,label in labels.items():lines+=['',label+'：'+analysis[key]]
    lines+=['','普通账户逐年收益（2021只是半年，未年化）：','', '|角色|2021|2022|2023|','|---|---:|---:|---:|']
    for role in ['information','deployed','matched']:
        annual=review['roles'][role+':normal']['annual_regimes'];lines.append('|'+role+'|'+'|'.join(pct(annual[y]) for y in ['2021','2022','2023'])+'|')
    lines+=['','普通候选归因（原生持仓与现金损益闭合，金额CNY）：','']
    r=review['roles']['information:normal'];assets=sorted(r['asset_pnl_cny'].items(),key=lambda x:x[1])
    lines.append('主要亏损：'+'；'.join(f'{k} {v:.2f}' for k,v in assets[:3])+'。主要正贡献：'+'；'.join(f'{k} {v:.2f}' for k,v in assets[-3:][::-1])+'。')
    lines.append('平均持仓权重：'+'；'.join(f'{k} {pct(v)}' for k,v in sorted(r['mean_asset_weights'].items(),key=lambda x:-x[1])[:5])+'。')
    lines+=['','|原资格比较|目标干预|有效成交干预|活动收益日|1pp功效|80%功效所需年化MDE|通过|','|---|---:|---:|---:|---:|---:|---|']
    for key,gate in result['gates'].items():
        e=gate['evidence'];power=e['power_planning']
        power_text=pct(power['power_for_1pp']) if power['power_for_1pp'] is not None else '不可估'
        mde_text=pct(power['mde_at_80pct_power']) if power['mde_at_80pct_power'] is not None else '不可估'
        lines.append(f"|{key}|{e['interventions']}|{e['effective_interventions']}|{e['active_days']}|{power_text}|{mde_text}|{gate['passed']}|")
    lines+=['','不把目标、成交干预、活动日互换；所有历史首发版本、精确开盘深度、未来确认、影子切换缺口保持原状，生产未变。','',
      '完整结果与机器归因保留原账户目录，以本候选 economic-review.json/result-reference.json 的原路径和SHA追溯，归档后可由NAS内容对象恢复。']
    (report/'review.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    l=MySQLResearchLedger(LANE,workspace=ROOT)
    with session.session_scope(l) as timer,timer.stage('economic_review'):
        refs=[session.reference(out/'development-review.json'),session.reference(out/'result.json'),session.reference(out/'comparisons.json')]
        if (report/'mechanism-audit.json').exists():refs.append(session.reference(report/'mechanism-audit.json'))
        if d['item_id']=='AER220-06':
            refs.extend([session.reference(report/'numerical-receipt.json'),session.reference(report/'pre-execution-capital.json'),session.reference(REPORT/'receipts/economic-mechanism-acceptance.json')])
        ref=session.economic_review(l,trial_id=d['trial_id'],report_ref=session.reference(report/'review.md'),analysis=analysis,
              evidence_refs=refs,output=report/'economic-review.json')
        session.record_delivery(l,item_id=d['item_id']+'-review',trial_id=d['trial_id'],classification='variant',status='completed',result_ref=refs[1],economic_review_ref=ref)
        write_json(report/'result-reference.json',read_json(folder/'evaluation-receipt.json'))
        progress=session.task_progress(l);write_json(ART/'progress.json',progress)
        print(json.dumps({k:progress[k] for k in ['N','M','R','ready','economic_review_rate']},ensure_ascii=False))
def inspect(index):
    d=read_json(ART/('expanded-designs.json' if (ART/'expanded-designs.json').exists() else 'frozen-designs.json'))['definitions'][int(index)-1];out=ART/'candidates'/d['item_id']/'evaluation'
    review=read_json(out/'development-review.json');result=read_json(out/'result.json')
    for key,r in review['roles'].items():
        print(key,{**r['metrics'],'fees':r['fees_cny'],'cash':r['mean_cash_weight'],'orders':r['filled_orders'],'turnover':r['gross_turnover']})
        if key.endswith(':normal'):print('pnl/year',r['asset_pnl_cny'],r['annual_regimes'])
    print('gates',{k: {'checks':v['checks'],'evidence':v['evidence']} for k,v in result['gates'].items()})
    print('target',result['target_activity']);print('bad',review['bad_windows'])
if __name__=='__main__':inspect(sys.argv[2]) if sys.argv[1]=='inspect' else main(sys.argv[1])
