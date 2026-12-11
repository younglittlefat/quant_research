"""Summarize only completed native accounts and exact event origins; no new computation."""
from operations import *
from collections import Counter

def events(paths):
 rows=[]
 for path in paths:
  for line in path.read_text(encoding='utf-8-sig').splitlines():
   e=json.loads(line)
   if e.get('phase')=='account_result':rows.append({'source_path':str(path),**e})
 return {'events':len(rows),'new':sum(e.get('new_accounts',0) for e in rows),'reused':sum(e.get('reused_accounts',0) for e in rows),'origins':dict(Counter(e.get('cache_origin') for e in rows)),'unique_ids':len(set(e['account_id'] for e in rows)),'rows':rows}

def main():
 definitions=read_json(ART/'frozen-designs.json')['definitions'];summaries=[];ids=set();role_paths=0
 for d in definitions:
  folder=ART/'candidates'/d['item_id']/'evaluation';r=read_json(folder/'development-review.json');result=read_json(folder/'result.json');a=read_json(folder/'accounts.json');role_paths+=len(a);ids.update(v['account_id'] for v in a.values())
  report=REPORT/'candidates'/d['item_id'];review_path=report/('review-correction.md' if d['item_id']=='AER221-01' else 'review.md')
  analysis=read_json(report/('analysis-correction.json' if d['item_id']=='AER221-01' else 'analysis.json'))
  summaries.append({'candidate_id':d['item_id'],'name':d['name'],'kind':d['kind'],'classification':'variant','cohort':['2021-07-01','2023-12-29'],'sessions':609,'initial_cash_cny':50000,'roles':r['roles'],'comparisons':r['comparisons'],'gates':result['gates'],'stop_stage':result['stop_stage'],'economic_review':ref(review_path),'decision':analysis['decision'],'mechanism_audit':ref(report/'mechanism-audit.json'),'strict_control_new_buy_check_passed':d['item_id']!='AER221-03','archive':read_json(folder.parent/'evaluation-receipt.json')['bundle']})
 research=events(sorted((ART/'candidates').glob('*/evaluation/run/events-*.jsonl')));representative=events(sorted((ART/'representative/delivery/evidence').glob('events-*.jsonl')))
 consumption={'run_id':RUN,'research':research,'representative':representative,'research_role_paths':role_paths,'research_unique_account_ids':len(ids),'shared_base_role_paths':15,'shared_base_unique_ids':3,'verified_checkpoint_reuse':research['origins'].get('verified_checkpoint',0)+representative['origins'].get('verified_checkpoint',0),'actual_savings_claimed':False,'explanation':'The existing AER evaluator creates an output-specific RunStore and passes it as both local and cache stores. All recorded computed events are actual new work; repeated Base identity is not execution reuse. NAS readback/native load_account and delivery checkpoint verification are not replay savings. No new cache framework or public change.'}
 write_json(REPORT/'receipts/account-consumption.json',consumption)
 write_json(REPORT/'summary.json',{'run_id':RUN,'round':221,'N':5,'M':5,'R':5,'candidate_count_semantics':'five distinct implemented mechanisms; control/scenario roles and representative excluded','qualified_replacements':0,'certified_research_base_changes':0,'summaries':summaries,'consumption_ref':ref(REPORT/'receipts/account-consumption.json')})
 pct=lambda x:f'{100*x:.3f}%'
 lines=['# AER221：五项独立研究与 Round10 实机验收','',f'中央任务 `{RUN}`。5万元，2021-07-01—2023-12-29共609个交易日，已暴露开发窗口。5个不同候选全部实际实现并完成9账户描述性比较，N/5=5/5，R/M=5/5；零合格替代，零认证研究Base变更，生产未变。中央ready及全部账户异目录回读见 [acceptance-progress.json](acceptance-progress.json) 和 [account-readback.json](receipts/account-readback.json)。','',
 '冻结方案是2项已有改进、2项独立探索、1项灵活候选，全部按保守variant登记。每项收益前冻结经济假设、实际输入窗口/单位/时点、必要载体、简单强控制、失效边界和最小补证。完整 [计划](plan.md) 和 [历史读取](history-screen.json)。前63日共同Base预热；新规则信号2021-09-30开始，普通/成本首执行2021-10-08，T+2首执行2021-10-11。必需载体参与只取新规则信号买单和随后真实持仓，不用预热充数。','',
 '当前每日Base三情景均同cohort、同5万元空仓起账。每个候选及控制分别只向下缩到Base63日预测方差与BaseGross上限，不放大、不强制等风险；因此实际现金/风险差不能当作纯信号因果。普通5bps/T+1、成本20bps/T+1、延迟5bps/T+2均用原生100股整手、最低5元佣金及容量/开盘规则。','',
 '|候选/普通情景|年化收益|年化波动|最大回撤|对每日Base年化差(pp)|必要控制年化收益|对控制年化差(pp)|当前复盘|','|---|---:|---:|---:|---:|---:|---:|---|']
 for s in summaries:
  m=s['roles']['information:normal']['metrics'];c=s['roles']['matched:normal']['metrics'];name=s['candidate_id'];review='review-correction.md' if name=='AER221-01' else 'review.md'
  lines.append(f"|{name} {s['name']}|{pct(m['annual_return'])}|{pct(m['annual_volatility'])}|{pct(m['max_drawdown'])}|{s['comparisons']['deployed:normal']['annual_return_gap']*100:+.3f}|{pct(c['annual_return'])}|{s['comparisons']['matched:normal']['annual_return_gap']*100:+.3f}|[完整复盘](candidates/{name}/{review})|")
 b=summaries[0]['roles']['deployed:normal']['metrics'];lines+=['',f"普通每日Base：年化{pct(b['annual_return'])}、波动{pct(b['annual_volatility'])}、回撤{pct(b['max_drawdown'])}。强控制分别为对称方差倒数、绝对正趋势、固定511260、无成交额加权方向广度、固定4/21权益+17/21国债。没有弱化Base或用高风险Base单独证明防御配置有效。",'','|候选|成本年化|成本对控制差(pp)|T+2年化|T+2对控制差(pp)|原停止阶段|','|---|---:|---:|---:|---:|---|']
 for s in summaries:
  lines.append(f"|{s['candidate_id']}|{pct(s['roles']['information:cost']['metrics']['annual_return'])}|{s['comparisons']['matched:cost']['annual_return_gap']*100:+.3f}|{pct(s['roles']['information:delay']['metrics']['annual_return'])}|{s['comparisons']['matched:delay']['annual_return_gap']*100:+.3f}|{s['stop_stage']}|")
 lines+=['','经济判断：01普通仅多赚4.98元，成本后输强控制；02提高趋势门槛错失黄金收益，权益少亏不足补偿；03国债轮动增加换手并持续输固定债；04成交额加权增加权益损失，普通强控制功效虽够但独立事件仅5个；05普通比固定占时控制高1.932pp，但真实现金差19.349pp、波动和回撤更差，20bps成本后优势反转且T+2低于Base。五项中低波动收益主要来自国债与现金，并非自动证明择时。目标干预、实际成交干预、活动收益日和独立功效分别列在各复盘；原12事件、42活动日、1pp/80%功效、收益风险、历史PIT、开盘容量及未来确认门槛均未放宽。','',
 'Round10真实实现检查：五个候选三情景的事前必需资产都有新规则买入和持仓。03固定511260控制是明确例外：546次新规则目标均为100%该债，普通/成本545日、延迟544日实际持仓，但新买均0，来自仍被目标要求的预热存量。冻结计划要求控制新买证据，因此该严格控制审计失败；它仍可作完整描述性比较。未改变原计划或强制卖买，未宣称所有计划必要腿通过。候选双债实现与控制科学/审计资格分列，详见 [审计说明](candidates/AER221-03/audit-scope-note.json)。','',
 '与AER220比较：本轮通过新history入口，按SHA实际读取上轮六项结果、六项复盘及04控制澄清原件；上轮中央6/6/6但三类预算05新规则无国债，只有5个经济实现机制。AER221将必需参与约束放入收益前provider，五项候选均实际满足；控制03的严格审计缺口仍公开保留。上轮04绝对趋势年化1.261%、对Base+0.637pp、对去趋势控制+1.549pp但T+2输Base，本轮02更高债门槛没有改善；上轮06全协方差最小方差年化1.998%对对角控制2.607%，本轮01改损失矩阵仍几乎无增量。本轮候选/控制独立风险缩放与旧220共同缩放不同，因此跨轮数字不是严格配对实验，只能用本轮重新计算的强控制判断增量。','',
 '更早历史精确检索15组关键词并读取五轮75公式及I29/I36/I125/I146/I147/I193原MySQL正文。下行风险、量价、双动量、国债配置及ERC均有相关既有研究，未把检索未命中或历史NAS原件缺失当作新颖性。旧正文恢复与旧序列化SHA原件缺失分列；旧缺证不在本轮补为合格。','',
 '更正与失败均保留：provider.py原件保留，provider_v2在任何候选目标/注册/收益前修复tuple列选择及月末前缀日历识别，冻结经济定义未变，见 [事前更正](receipts/preparation-correction.json)。01父核读发现全期/新规则权益口径混淆；原review.md和economic-review.json原路径字节不变，README指向新更正稿，最新中央delivery也引用更正机器复盘。更正后全cohort权益1.821%、新规则0.759%，无账户重跑。03收益后的私有audit对控制新买断言失败，原脚本/输出及后来分列脚本保留；额外持仓日内部草稿从手写日期改成原账户交易日历，旧稿也保留。没有公共源代码更改。','',
 f"实际计算：研究45角色路径，{research['new']}次new、{research['reused']}次reused，{len(ids)}个唯一账户身份；代表验证{representative['new']}次new、{representative['reused']}次reused。15条Base角色路径只有3种身份，但公共AER入口的逐候选RunStore仍真实重算，不能宣称省了12次。checkpoint重验、NAS异目录回读和load_account均是验证，不冒充计算复用。计数详见 [原生事件消费](receipts/account-consumption.json)。",'',
 '逐候选账户bundle及代码/输入/失败/历史原件在NAS按SHA归档，并异目录逐SHA验证、原生load_account；路径和清单见 [账户回读](receipts/account-readback.json)、[支持原件归档](receipts/support-archive.json)。七步代表验证绑定当前运行代码见 [回执](receipts/representative.json)。task最终closeout及计时在 [结案回执](receipts/closeout.json)，未分类或缺失计时保持未知，不作速度改进归因。','',
 '本轮有效执行脚本为 runner.py（1至5顺序）、provider_v2.py、audit.py及03例外说明、review.py/更正脚本/review_v2.py；study.py只用于收益前冻结，历史旧run辅助路径不作为恢复入口。冻结计划和完成账户不重复运行；中央已结案后下一轮应新建task并先读handoff。Git仅提交本run报告/脚本，账户保持原路径待父核验后保全清理。']
 (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 print(json.dumps({'research_new':research['new'],'research_reused':research['reused'],'role_paths':role_paths,'unique_ids':len(ids),'representative_new':representative['new'],'representative_reused':representative['reused']}))
if __name__=='__main__':main()

