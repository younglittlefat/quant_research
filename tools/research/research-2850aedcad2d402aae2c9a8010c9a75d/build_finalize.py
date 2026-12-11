from common import *
old=(ROOT/'tools/research/research-fa91d164b6894a8398922c288d751f17/finalize.py').read_text(encoding='utf8');tail=old[old.index('def readback():'):];tail=tail.replace('AER252','AER253').replace("'round_number':252","'round_number':253").replace('第8/10轮','第9/10轮').replace('不开第9轮','不开第10轮')
tail=tail.replace("('restored-originals','history-originals','representative')","('restored-originals','semiconductor-originals','history-originals','representative','qa-source-v1','pre-mode-correction')")
a=tail.index("  for n in ('source-audit.json'");b=tail.index('  for d in definitions():',a)
tail=tail[:a]+'''  for n in ('source-restoration.json','history-readback.json','history-predecessor-links.json','draft-source-audit.json','base-carrier-source-audit.json','semiconductor-source-audit.json','current-source-bindings.json','frozen-designs.json'):
   collect(read_json(ART/n))
  for qa in (REPORT/'receipts').glob('qa-*.json'):collect(read_json(qa))
'''+tail[b:]
header='''from common import *
import sys,json,shutil
from quant_research.adapters.storage import RunStore,Snapshot

def definitions():return read_json(ART/'frozen-designs.json')['definitions']
def own_files():return [p for p in CODE.iterdir() if p.is_file()]
def pending(s):return {k:t['status'] for k,t in s['trials'].items() if t['status'] in ('planned','retryable','running')}

def summary():
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('economic_summary'):
  progress=session.task_progress(l);assert progress['N']>=5 and progress['M']==progress['R'] and progress['ready'];rows=[];ids=set();new=reused=0
  for d in definitions():
   f=ART/'candidates'/d['item_id'];rp=REPORT/'candidates'/d['item_id'];v=read_json(f/'evaluation/development-review.json');r=read_json(f/'evaluation/result.json');acc=read_json(f/'evaluation/accounts.json')
   for a in acc.values():ids.add(a['account_id']);reused+=int(a['reused']);new+=int(not a['reused'])
   rows.append({'item_id':d['item_id'],'name':d['name'],'judgment':read_json(rp/'current-judgment.json'),'detailed_decision':read_json(rp/'analysis-detailed.json')['decision'],'review_ref':ref(rp/'review.md'),'bundle':read_json(f/'evaluation-receipt.json')['bundle'],'accounts':{k:{z:a[z] for z in ('account_id','manifest_sha256','reused','cache_origin')} for k,a in acc.items()},'metrics':v['roles'],'comparisons':v['comparisons'],'scientific_gates':r['gates'],'full_candidate_replay_allowed':r['full_candidate_replay_allowed'],'complete':r['descriptive_comparison_complete']})
  matrix={'run_id':RUN,'round_number':253,'batch_round':'9/10','comparisons':len(rows),'formal_role_paths':sum(len(x['accounts']) for x in rows),'formal_unique_account_ids':len(ids),'actual_new_role_paths':new,'actual_reused_role_paths':reused,'rows':rows};write_json(REPORT/'receipts/economic-matrix.json',matrix);write_json(REPORT/'acceptance-progress.json',progress)
  lines=['# 自适应ETF AER253：第9/10轮交付','',f"五项经济问题完整三情景，N/M/R={progress['N']}/{progress['M']}/{progress['R']}，ready={progress['ready']}，六项复盘率{progress['economic_review_rate']}。正式{matrix['formal_role_paths']}角色路径、{len(ids)}唯一native ID，按实际回执new/reused={new}/{reused}；A196-02历史代表七步另列，不计候选或真实部署Base。",'', '609已曝光会话2021-07-01—2023-12-29；50000元空仓，44合同ETF，100份整手、最低5元、真实每日部署Base。普通5bpsT+1、成本20bpsT+1（3bps比例与最低5元取高+17bps不利滑点）、延迟5bpsT+2；原500小额/2000反转/最近3真实成交日冷却保持。每形成日完整44Cov63对最终组合独立向下cap<=当日Base风险/gross1；原门无放宽，净贡献不再重复扣费。','', '|候选|情景|年化收益|年化波动|最大回撤|对Base差pp|对matched差pp|对TEN差pp|','|---|---|---:|---:|---:|---:|---:|---:|']
  for row in rows:
   for s in ('normal','cost','delay'):
    z=row['metrics']['information:'+s]['metrics'];g=row['comparisons'];lines.append(f"|{row['item_id']}|{s}|{z['annual_return']*100:.3f}%|{z['annual_volatility']*100:.3f}%|{z['max_drawdown']*100:.3f}%|{g['deployed:'+s]['annual_return_gap']*100:+.3f}|{g['matched:'+s]['annual_return_gap']*100:+.3f}|{g['ten:'+s]['annual_return_gap']*100:+.3f}|")
  for row in rows:lines+=['',row['item_id']+' '+row['name']+'：'+row['detailed_decision']+' 见[完整经济复盘](candidates/'+row['item_id']+'/review.md)、[原账机制审计](candidates/'+row['item_id']+'/mechanism-audit.json)。']
  lines += ['', '固定20/60完整Base时钟草案01经I77/A197历史原件审读撤回，零目标/零账户，不计N；原草案和源码保留，统一v2改为半导体地区份额后父收益前放行。Decimal精度判地区份额交叉乘积正差，全球增减同原Decimal。01同月China/worldwide比相邻变化是名义3MMA销售地区构成，不等销量/终端需求/中国上市公司收入；SOURCE11465records/602源可用形成日/29消费报告月份非独立事件，条件保留版本max元数据available，不认证firstvintage。当前/前月available后年龄及报告月末年龄分列。02同20底层NAV/rawclose基差自身偏离不是即时套利；03近期21和前42报价差分sample std不重叠，净变化是另一统计量简单竞争规则；04TEN坏日GOLD均值相对同63无条件均值，样本各min8；05三商品最弱20经济价格相对momentum，不观察库存/carry。','', '直接父代码公式、同ready数值目标、原完整ready/目标及完整provider身份分别报告；数值微差不冒充exact/provider等价。Source114/原A210与249-03原SHA见sourceaudit/parent replay。冻结参与模式保持：new_trade必要腿首正目标资本硬门；holding原私有所有腿首正一手不足诊断仍False，实际由公共v2延迟对齐正目标实持裁决。target-audit first_lots_passed仅new_trade，原TEN11224.09<11504.493诊断不改passed；无资本/风险/整手改动。','', '活动门12目标/12有效、42活动日、1pp80%设计功效保持；来源更新/采用网格/目标事件/有效成交/活动日/实际主导或存在切换分别列。return_gap为原最大绝对单日差门，年化+1pp/Sharpe+.1/风险不增另映射；T2未算额外功效。即使描述性完整，PIT首发/开盘容量/部署历史等价性与未来独立252日缺口保留，无正式每日部署替代。所有账户/代码/来源/失败/QA/正式六项review按SHA NAS异目录回读；support source/pathmap/member/excluded同名manifest计数按真实清单；活日志关闭后另核。','', 'QA公共28passed/1skipped只在公共经济代码未改/同环境可复用；私有Decimal8边界、模式诊断、报告全kind/roles引用检查与控制字符/编译/定向pytest见receipts。曾bootstrap误新task、probe先于冻结结束和holding首正误筛失败保留，未重开任务时钟；等待早期转入工作细分时点未知不回填。原失败/旧版本/追加说明不覆盖，原有效账户不重跑。','', '仅本run reports/tools提交，交父验收后合main及D盘保全；不merge/迁移/清理自身worktree，不启动第10轮。导航：[冻结计划](plan.md)、[实际矩阵](receipts/economic-matrix.json)、[账户NAS回读](receipts/account-readback.json)、[支持归档](receipts/support-archive.json)、[QA与失败](receipts/final-quality-and-failure-inventory.json)、[结案时钟](receipts/closeout.json)、[末回执](receipts/final-receipts-readback.json)。']
  (REPORT/'README.md').write_text(chr(10).join(lines)+chr(10),encoding='utf8',newline=chr(10));print(json.dumps({k:matrix[k] for k in ('comparisons','formal_role_paths','formal_unique_account_ids','actual_new_role_paths','actual_reused_role_paths')}))

'''
(CODE/'finalize.py').write_text(header+tail,encoding='utf8',newline='\n');print('own finalize created using existing native/readback/closeout workflow')
for n in ('completed_log_readback.py','final_receipts_readback.py','archive_completion.py'):
 s=(ROOT/'tools/research/research-fa91d164b6894a8398922c288d751f17'/n).read_text(encoding='utf8').replace('research-fa91d164b6894a8398922c288d751f17',RUN).replace('AER252','AER253');(CODE/n).write_text(s,encoding='utf8',newline='\n')
