"""FIRE78 human economic review from existing account tables and explicit judgment."""
from common import *
from paths import result_path
from review_prepare import KEY_BY_ITEM,PARENT_ROLES,pct
from study import TITLES,CLASS
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference,economic_review,record_delivery,task_progress
from datetime import datetime,timezone
import argparse

def register(item,revision=''):
 folder=REPORT/'candidates'/item;detail=OUT/'analysis'/item
 m=read_json(detail/'metrics.json');n=read_json(folder/('judgment-v2-preserved.json' if (folder/'judgment-v2-preserved.json').exists() else 'judgment.json'));r=read_json(result_path(item));key=KEY_BY_ITEM[item];suffix='-'+revision if revision else ''
 by={x['role']:x for x in m['roles']};c=by['candidate'];b=by['base:candidate'];w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost']
 cash={x['role']:x for x in m['cash_bridges']};cb=cash['candidate_withdrawal'];cc=cash['candidate_withdrawal_cost'];att=m['attribution']['candidate'];win=read_json(detail/'active-window.json');execs=read_json(detail/'mechanism-diagnostics.json');reserve=read_json(detail/'reserve-semantics.json')
 fail=[k for k,v in m['qualification']['checks'].items() if not v];worst=min(m['yearly']['base:candidate'],key=lambda x:x['annual_return_gap'])
 ca=read_json(detail/'company-action-note-v2.json');affected=ca['affected_native_roles']
 quantity=execs['actual_execution_by_role']['candidate']
 analysis={
 'hypothesis':n['mechanism'],
 'pnl_drivers':f"普通净财富变化 {c['total_wealth_cny']-1e6:,.2f} 元，其中股票净贡献 {att['stocks_pnl_cny']:,.2f}、两债 {att['government_pnl_cny']:,.2f} 元。净贡献已包括实际费用与已发生股息税，合计与含提款财富变动核平。最高五项 {att['top5']}；最低五项 {att['bottom5']}，最高排序不代表全为正。"+n['findings'],
 'risk_and_regimes':f"普通候选/真实每日Base年化 {pct(c['annual_return'])}/{pct(b['annual_return'])}，波动 {pct(c['annual_volatility'])}/{pct(b['annual_volatility'])}，回撤幅度 {pct(-c['max_drawdown'])}/{pct(-b['max_drawdown'])}。相对Base最差年度 {worst['year']} 年化差 {100*worst['annual_return_gap']:+.3f}pp；普通最大回撤峰/谷 {m['drawdown_window']}。"+n['risk']+f" 全期969会话；新机制普通从 {win['roles']['candidate']['first_execution']} 实际执行起 {win['roles']['candidate']['new_rule_sessions']} 会话，T+2从 {win['roles']['candidate_delay']['first_execution']} 起 {win['roles']['candidate_delay']['new_rule_sessions']} 会话。年段及新规则均复用原账切片，预热持仓带入，不是新起账或独立样本外。",
 'cost_and_exposure':f"普通费用 {c['cost_cny']:,.2f}=交易费 {c['trade_fee_cny']:,.2f}+已发生税 {c['dividend_tax_cny']:,.2f} 元；{c['filled_orders']} 笔成交，{quantity['actual_trade_sessions']} 个成交日，{quantity['positive_quantity_active_sessions']} 个正数量持仓日，最大正数量槽 {quantity['max_positive_quantity_slots']}。实际均值市值/NAV分类 {m['exposures']}；该分类为研究者依据实际载体补充，原生摘要unknown仍保留。普通提款末NAV/含已付财富 {w['terminal_nav_cny']:,.2f}/{w['total_wealth_cny']:,.2f} 元，双费提款 {wc['terminal_nav_cny']:,.2f}/{wc['total_wealth_cny']:,.2f} 元。普通/双费已付提款 {w['withdrawal_cny']:,.2f}/{wc['withdrawal_cny']:,.2f}，未付 {w['unmet_withdrawal_cny']:,.2f}/{wc['unmet_withdrawal_cny']:,.2f} 元。普通实付分配 {cb['cash_paid_cny']:,.2f}、发生税 {cb['tax_paid_cny']:,.2f} 元，净实付覆盖提款 {pct(cb['net_paid_coverage'])}；双费 {pct(cc['net_paid_coverage'])}。现金桥误差 {cb['bridge_residual_cny']:.6f}/{cc['bridge_residual_cny']:.6f} 元。应收不当已付，卖出本金不当分配；已入NAV的费用不重复扣。原生储备不足 {w['reserve_breaches']}/{wc['reserve_breaches']} 日，强卖 {w['forced_sales']}/{wc['forced_sales']} 次。阈值为max(0,80000-monthly_due)-1e-6，固定80000现金观察另存，储备余额未独立持久化。目标现金为10%当时NAV。"+n['execution'],
 'controls_and_qualification':n['controls']+f" 同池目标差 {r['interventions']}；原12次目标门通过={r['qualification']['target_interventions_passed']}。来源席位、形成差、真实成交日与独立功效分列；独立功效评价未运行。原资格函数失败项 {fail}。首次发布PIT未认证，实际财报修订版及已暴露窗口保持；五项同一统计family预注册，单项原生family=1不授科学资格，五项Holm只作描述。理论期初国债普通年化/波动/回撤 {pct(m['treasury']['metrics']['annual_return'])}/{pct(m['treasury']['metrics']['annual_volatility'])}/{pct(-m['treasury']['metrics']['max_drawdown'])}，保留其理论容量例外，仅作机会成本。",
 'decision':n['decision']+' 未排除解释：'+n['unresolved']+' 改变判断所需最小证据：'+n['minimum_evidence']+' 不构成正式替代或新增认证Base，生产不变。'}
 if item=='FIRE78-04':
  analysis['risk_and_regimes']=analysis['risk_and_regimes'].replace('预热持仓带入，不是新起账或独立样本外。','本项无共同预热、同cohort空仓起账；新规则切片只去掉首个尚未执行日。切片不是新起账或独立样本外。')
 analysis['cost_and_exposure']=analysis['cost_and_exposure'].replace('目标现金为10%当时NAV。','50/25/15是可投资基数的目标权重：普通基数为前一NAV；提款基数max(0,前一NAV−80000)。NAV足够时，提款名义现金余量为80000+10%*(前一NAV−80000)=10%前一NAV+72000，尚未计整手、开盘价、费用、冻结目标之间漂移及当日提款；实际现金仍按原账。固定储备80000与当日reserve_breach阈值不是同一量。')
 lines=[f'# {item}：{m["name"]}','','100万元空仓，2022-01-04—2025-12-31，969会话。候选及必要控制每60会话形成；8股各6.25%（股票50%）、国债511010/511260为25%/15%，权重作用于原生可投资基数。普通基数为前一NAV，提款基数max(0,前一NAV−80000)；NAV足够时提款名义现金余量为10%前一NAV+72000，整手/开盘价/费用/漂移及当天提款另由原账确定。行业最多2股，14原生正数量持仓槽。真实每日Base作为经济和正式资格强制比较。冻结计划原字节保持，现金口径关联更正见根allocation-note.md。',f'`parent`含义：{PARENT_ROLES[key]}；`reverse`反向主目标、同分仍代码升序。','','| 角色情景 | 净年化 | 波动 | 回撤幅度 | 末NAV/元 | 含已付财富/元 | 费税/元 |','|---|---:|---:|---:|---:|---:|---:|']
 for x in m['roles']:lines.append(f"| {x['role']} | {pct(x['annual_return'])} | {pct(x['annual_volatility'])} | {pct(-x['max_drawdown'])} | {x['terminal_nav_cny']:,.2f} | {x['total_wealth_cny']:,.2f} | {x['cost_cny']:,.2f} |")
 titles=['经济机制与历史定位','盈亏来自哪里','风险与坏阶段','成交、仓位和家庭现金','强控制与资格','研究决定与重开条件']
 for title,body in zip(titles,analysis.values()):lines+=['',f'## {title}','',body]
 lines+=['','| 对照 | 普通收益差/pp | 波动增量/pp | 回撤幅度增量/pp | 双费收益差/pp | T+2收益差/pp | 提款收益差/pp | 双费提款差/pp |','|---|---:|---:|---:|---:|---:|---:|---:|']
 for role,pairs in m['comparisons'].items():
  z=pairs['normal'];lines.append(f"| {role} | {100*z['annual_return_gap']:+.3f} | {100*z['volatility_increment']:+.3f} | {100*z['drawdown_increment']:+.3f} | {100*pairs['_cost']['annual_return_gap']:+.3f} | {100*pairs['_delay']['annual_return_gap']:+.3f} | {100*pairs['_withdrawal']['annual_return_gap']:+.3f} | {100*pairs['_withdrawal_cost']['annual_return_gap']:+.3f} |")
 lines+=['','相对控制的净贡献差与固定原账费税加回如下。毛加回不是重新求解的零成本反事实；毛差加有符号费用节省等于净差。','', '| 对照 | 净差/元 | 费税节省/元 | 原账毛加回差/元 |','|---|---:|---:|---:|']
 for role,x in m['contribution_differences'].items():lines.append(f"| {role} | {x['net_pnl_difference_cny']:,.2f} | {x['cost_saving_cny']:,.2f} | {x['fixed_book_gross_addback_difference_cny']:,.2f} |")
 lines+=['','实际公司行动缺口按本轮账户列于`company-action-note-v2.json`，正数量零估值继续占槽；没有删除、行权假设或回加。'+n['company_actions'],'','active-window中的Base first_execution只是依据候选信号起点和Base各自延迟划定的共同比较切片界线。Base真实首次交易在全期开始附近，持续每日策略一直生效；该切片不是Base的新起账或首次实施，公共v2摘要的Base原语义保留。','原账双期v2经济摘要由公共economic_review生成，详细矩阵、目标/成交/公司行动及现金桥置于artifacts/NAS；报告只引用摘要。',f"结果SHA `{reference(result_path(item))['sha256']}`；经济明细SHA `{reference(detail/'metrics.json')['sha256']}`；[指标摘要](metrics-summary.json)、[冻结计划](../../plan.md)。"]
 path=folder/('review'+suffix+'.md');assert not path.exists(),'Preserve existing review; corrections must use an explicit new filename and linked receipt';path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
 evid=[reference(p) for p in sorted(detail.glob('*.json'))]+[reference(folder/'judgment.json'),reference(folder/'metrics-summary.json'),reference(detail/'first-targets.csv'),reference(detail/'first-orders.csv'),reference(result_path(item))]
 if (REPORT/'allocation-note.md').exists():evid.append(reference(REPORT/'allocation-note.md'))
 if revision:evid+=[reference(folder/'review.md'),reference(OUT/'reviews'/item/'economic-review.json'),reference(REPORT/'receipts/allocation-correction.json')]
 correction=REPORT/'receipts'/(item+'-interpretation-correction.json')
 if correction.exists():evid.append(reference(correction))
 l=ledger();er=economic_review(l,comparison_id=r['delivery_comparison_id'],report_ref=reference(path),analysis=analysis,evidence_refs=evid,output=OUT/'reviews'/item/('economic-review'+suffix+'.json'))
 record_delivery(l,item_id=r['delivery_comparison_id']+':economic-review'+suffix,comparison_id=r['delivery_comparison_id'],classification=CLASS[key],status='completed',result_ref=reference(result_path(item)),economic_review_ref=er)
 p=task_progress(l);write_json(REPORT/'receipts'/(item+'-review-order'+suffix+'.json'),{'reviewed_at_utc':datetime.now(timezone.utc).isoformat(),'comparison_id':r['delivery_comparison_id'],'review_ref':er,'human_ref':reference(path),'N':p['N'],'M':p['M'],'R':p['R'],'ready':p['ready'],'completed_items_at_review':[x.parent.name for x in (OUT/'campaign').glob('*/bank_fire_cashflow/items/*/result.json')]})
 write_json(OUT/('task-progress-'+item+suffix+'.json'),p)
 print(item,{k:p[k] for k in ['N','M','R','ready']},flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('item');p.add_argument('--revision',default='');x=p.parse_args();register(x.item,x.revision)
