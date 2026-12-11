"""Verify real archives and close only after the shared five-candidate gate."""
from pathlib import Path
import argparse
import json

from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require
from quant_research.continuity.session import reference,session_scope,task_progress,close_session,load_session
from quant_research.core.experiment import canonical_hash

RUN='research-e95c0f500c7c4071bcb04c102fc1939e'
MODELS=['class_budget','downside_budget','correlation_budget','strength_budget','phase_ensemble']
MECHANISMS={
 'class_budget':'沿用原七资产252日正趋势，股权3资产与黄金/商品4资产各半预算，组内逆63日波动；检验资产类别与基金数量造成的配置偏差。',
 'downside_budget':'沿用原七资产正趋势，把相对分配尺度由双向波动改为63日下行均方根；仍用原完整协方差风险上限，区别于旧I27协方差优化器。',
 'correlation_budget':'沿用原七资产正趋势，对逆波动权重除以63日非负相关行和，减少重叠风险；没有更换相关估计窗口或筛选优化器。',
 'strength_budget':'沿用252日趋势与63日风险，把正负门改为正趋势幅度参与分配；属于原动量配置变体，旧技术方法家族失败不因此消失。',
 'phase_ensemble':'沿用原七资产目标规则，将单一20日形成时点改为20个交错目标槽的均值，每日只更新一个槽；只跑一个真实账户，额外比较每日父策略。'}
ECONOMIC_NOTES={
 'class_budget':'固定类别预算减少了父策略的黄金/商品收益：黄金净贡献少3139元，日本股票多1054元仍不足弥补；对父策略年化落后约0.806个百分点，未证明分组改善。',
 'downside_budget':'相对父策略仅增加约342元区间净损益、0.044个百分点年化，波动和回撤略高；日本、黄金、有色的小幅改善被能源化工部分抵消，不能把微小历史差额视为稳健提升。',
 'correlation_budget':'相对父策略的收益增加主要来自黄金多1521元和日本股票多747元；正常年化最高，但T+2去趋势控制更好，因此相关性折扣的增量趋势价值不稳定。',
 'strength_budget':'豆粕与有色相对父策略少约5326元和3108元，抵消了香港股票约3131元的改善；趋势幅度加权未改善净收益，回撤反而高于父策略。',
 'phase_ensemble':'普通路径显式佣金7510元，高于20日父策略1484元；T+2佣金进一步达24935元、CAGR转为-0.618%，输同路径Base及现金。相对每日父策略虽少花佣金，普通和加倍滑点收益仍更低；平滑没有带来可靠的整体改善，且对延迟摩擦敏感。'}

def main(workspace,finish=False):
 root=Path(workspace).resolve();out=root/'artifacts/research-sessions'/RUN;report=root/'reports'/RUN
 ledger=MySQLResearchLedger('trend_following',workspace=root);state=ledger.status()['state'];receipts=[]
 with session_scope(ledger) as timer, timer.stage('candidate_archive_readback'):
  for model in MODELS:
   trial_id='TREND-R5-'+model.upper().replace('_','-');trial=state['trials'].get(trial_id)
   if not trial or trial['status']!='completed':continue
   b=trial['artifact_manifest_ref'];target=out/'readback'/model
   if not target.exists():ledger.store.restore_tree(b['sha256'],target)
   manifest=read_json(ledger.store.resolve(b['sha256']))
   require(all(file_hash(target/name)==row['sha256'] for name,row in manifest['files'].items()),'candidate archive readback differs')
   receipt={'trial_id':trial_id,'bundle':b,'restored':str(target),'members':len(manifest['files']),
    'all_hashes_passed':True,'manifests':len(list(target.glob('accounts/*/manifest.json'))),'central_status':trial['status']}
   path=report/'receipts'/(model+'-readback.json')
   if path.exists():require(read_json(path)==receipt,'preserve readback receipt')
   else:write_json(path,receipt)
   receipts.append(reference(path))
 progress=task_progress(ledger);write_json(report/'progress.json',progress)
 print(json.dumps({k:progress[k] for k in ('N','M','R','ready')},ensure_ascii=False),flush=True)
 if not finish:return
 require(progress['ready'] and progress['N']>=5 and progress['R']==progress['M'],'round has not delivered its required comparisons/reviews')
 require(len(receipts)==len(MODELS),'not all candidate archives restored')
 require(canonical_hash(ledger.mandate(state))==canonical_hash(read_json(out/'mandate-before.json')),'economic mandate changed')
 results=[read_json(out/'candidates'/model/'economic-analysis.json') for model in MODELS]
 summary=[]
 def pct(value):return f'{value*100:.3f}'
 for model,result in zip(MODELS,results):
  c=next(row for row in result['metrics'] if row['role']=='candidate:normal');b=next(row for row in result['metrics'] if row['role']=='deployed:normal')
  summary.append({'model':model,'trial_id':result['trial_id'],'name':result['name'],'cohort':result['cohort'],
   'mechanism':MECHANISMS[model],'economic_conclusion':ECONOMIC_NOTES[model],'lineage':'variant of existing trend-crossasset-absolute-risk seven-asset parent; not a new independent signal family',
   'candidate':c,'base':b,'comparisons':result['comparisons'],'qualification':result['qualification'],'failed_checks':result['failed_checks'],
   'review_ref':reference(report/'candidates'/model/'review.md'),'analysis_ref':reference(out/'candidates'/model/'economic-analysis.json')})
 account_count=sum(len(result['metrics']) for result in results)
 write_json(report/'results.json',{'run_id':RUN,'progress':{k:progress[k] for k in ('N','M','R','ready')},'account_count':account_count,'native_table_count':8*account_count,'candidates':summary,
  'new_independent_signal_families':0,'substantive_allocation_variants':5,'formal_replacements':0})
 text=f"# 趋势 Round5：五个配置变体完成，无正式替代\n\n任务 `{RUN}`，从`8d320213`独立研究；N={progress['N']}/5，M={progress['M']}，R={progress['R']}，经济复盘率100%。五个候选均完成真实同cohort比较、全部必要控制和三执行路径；原资格失败保留。正式替代0、未来确认0/2，没有生产变更。\n\n## 范围\n\n[收益前方案](plan.md)冻结五种不同经济含义的配置变体，全部是已有跨资产趋势的实质变体，并非五个新独立信号家族。真实部署Base为trend_current_default_family_mix，原七资产父策略只是控制。全部100000元、空仓、2020-08-13至2026-09-08的1473会话；普通T+1、双倍滑点、T+2。年份及126会话切片是同一账户描述，不是新起账cohort。\n\n## 普通路径结果\n\n所有收益/波动为年化百分比，最大回撤为区间幅度，差值为百分点，Sharpe无量纲。\n\n| 候选 | CAGR% | 波动% | 最大回撤% | Sharpe | 对Base收益差pp | 对父策略收益差pp | 原1pp功效% |\n|---|---:|---:|---:|---:|---:|---:|---:|\n"
 for s in summary:
  c=s['candidate'];q=s['qualification'];text+=f"| [{s['name']}](candidates/{s['model']}/review.md) | {pct(c['annual_return'])} | {pct(c['annual_volatility'])} | {pct(abs(c['max_drawdown']))} | {c['sharpe']:.3f} | {pct(c['base_annual_return_gap'])} | {pct(s['comparisons']['control:parent7']['normal']['annual_return_gap'])} | {pct(q['power']['power'])} |\n"
 b=summary[0]['base'];text+=f"\n同cohort部署Base：CAGR{pct(b['annual_return'])}%、波动{pct(b['annual_volatility'])}%、最大回撤{pct(abs(b['max_drawdown']))}%、Sharpe{b['sharpe']:.3f}。各候选页面与metrics.csv列全角色/全路径；results.json保存精确数值和引用。\n"
 text+='\n## 每项机制及历史谱系\n\n'
 for s in summary:text+=f"- {s['name']}：{s['mechanism']} 分类为已有跨资产趋势的实质配置变体；旧技术smoke、I27/I31、选池和防守侧仓相关失败保持约束，具体检索原件和收益前判别见plan.md。\n"
 text+='\n## 经济判断\n\n'
 text+=f'共{account_count}条角色/路径账户、{8*account_count}张原生账户表；共同控制和Base不重复计作不同候选。\n\n'
 for s in summary:
  q=s['qualification'];g=s['comparisons']['control:parent7']['normal']['annual_return_gap'];ng=s['comparisons']['control:no_trend']['normal']['annual_return_gap']
  text+=f"- {s['name']}：普通对父策略{pct(g)}个百分点，对去趋势{pct(ng)}个百分点；有效干预{q['effective_intervention_blocks']}区块，原功效{pct(q['power']['power'])}%。详细资产贡献、费用、现金、坏窗口和所有失败项见候选复盘。\n"
  text+='  '+s['economic_conclusion']+'\n'
  failed_controls=[f'{role}/{path}（候选年化差{pct(pair["annual_return_gap"])}个百分点）' for role,paths in s['comparisons'].items() if role.startswith('control:') for path,pair in paths.items() if pair['annual_return_gap']<0]
  text+=('  必要控制落后路径：'+'、'.join(failed_controls)+'。\n') if failed_controls else '  所有必要控制三路径净年化比较通过，其他资格仍逐项判断。\n'
 best=max(summary,key=lambda item:item['candidate']['annual_return'])
 text+=f"\n本轮普通路径年化最高为{best['name']}（{pct(best['candidate']['annual_return'])}%）。这只是五个固定候选的历史排名，不是全lane最佳Base认证；未满足原功效和正式资格，不升级部署Base。\n"
 text+='\n历史改善和研究完成分开判断。未认证的首发版本、开盘容量、正式切换/回滚、未来126日和配对影子保持缺口；不靠等待赋予资格，也不从本轮5项推断全lane最优。固定收益、风险和控制失败不调整阈值。\n'
 text+='\n## 实际流程、归档与限制\n\n父任务未提供候选或经济答案。中央仅从v46到v47绑定本工作区公共runtime，经济mandate哈希未变；代表Base经过准备/回放/独立审计/8表比较/报告/NAS/回读七步骤。候选全部沿原正式trial和独立worker执行，任务计数由真实账户和复盘派生。各原始试验包已恢复到新目录并逐成员验SHA，回执在receipts；正式publication和task closeout分别保留。一次性代码位于tools/research/<run>，详细分析在session对应candidate目录，账户沿原trial目录。\n\n10项中央主题查询及技术方法、I27/I31、选池、防守侧仓原文已保留；3份早期research_item_contracts.json没有找到原文，未假装完整历史或由未命中推断新颖。没有新市场数据调用。storage search的--out未写出查询且宽结果冗长，改由同一storage dispatch落盘并打印摘要；首次run返回完整handoff造成约9.3MB操作投影，后续只保存compact回执，旧投影保留。这两项应作为后续效率优化事实，不影响经济账户。\n\n任务建立前的初次技能/合同阅读未补造计时；根任务钟覆盖研究至最终归档，日志中未观测阶段保持未知。Git提交和父任务整合/清理在结案之后，不冒充研究运行时间。\n'
 text+='\n父任务另发现公共结案流程没有将最终closeout_ref字节登记为NAS对象。本轮保持公共runtime不变，在完成后按原SHA补存并回读，单独回执见receipts/closeout-object-readback.json；正式修复纳入Round6。这一步发生于公共结案计时完成之后，补存耗时不假称已被最终任务钟覆盖。\n'
 (report/'README.md').write_text(text,encoding='utf-8')
 ledger.decide({'mode':'paused','reason':'User-authorized Round5 trend round completed five distinct fixed comparisons and all economic reviews; no qualified replacement.',
  'next_action':'Read this complete round and live central state before a newly authorized round; retain deployed Base.',
  'resume_condition':'A new user research objective; historical results and time passage do not authorize production or prospective confirmation.'})
 write_json(report/'handoff.json',ledger.handoff(compact=True))
 refs=[reference(report/'plan.md'),reference(report/'results.json'),reference(report/'progress.json'),reference(report/'handoff.json'),reference(out/'source-before-design.json'),reference(out/'runtime-binding.json'),*receipts]
 refs += [reference(p) for p in sorted((root/'tools/research'/RUN).glob('*.py'))]
 refs += [reference(p) for p in sorted((out/'history').glob('*.json')) if not p.name.endswith('-summary.json')]
 refs += [reference(report/'candidates'/model/'evidence.json') for model in MODELS]
 refs += [reference(out/name) for name in ('mandate-before.json','handoff-before.json','trial-index-before.json','representative-ref.json')]
 refs += [reference(out/'candidates'/model/name) for model in MODELS for name in ('plan.json','registered.json','execution-receipt.json','economic-review.json')]
 receipt=close_session(ledger,evidence_refs=refs,conclusion='Five substantive seven-asset trend allocation variants completed every fixed role/path comparison and all economic reviews; retained true deployed Base, zero formal replacements, frozen qualification and historical failures unchanged.')
 write_json(report/'receipts/closeout.json',receipt)
 body,_,_=load_session(ledger)
 final_ref=body['closeout_ref'];obj=ledger.store.stage_object(final_ref['path'],final_ref['sha256'])
 ledger.store.register_objects([obj]);resolved=ledger.store.resolve(final_ref['sha256'])
 require(file_hash(resolved)==final_ref['sha256'],'final closeout object readback differs')
 write_json(report/'receipts/closeout-object-readback.json',{'run_id':RUN,'closeout_ref':final_ref,'object':obj,
  'resolved_path':str(resolved),'sha256_passed':True,'scope':'Supplement the original final receipt object without rewriting economic accounts or frozen evidence.'})
 print(json.dumps({'run_id':RUN,'task_status':receipt.get('task_status'),'archive':receipt.get('archive'),'report':str(report/'README.md')},ensure_ascii=False))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);p.add_argument('--finish',action='store_true');a=p.parse_args();main(a.workspace,a.finish)
