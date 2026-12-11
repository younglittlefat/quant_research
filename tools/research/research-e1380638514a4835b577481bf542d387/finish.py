"""Finalize only after all fixed comparisons/reviews; restore native accounts by SHA."""
from pathlib import Path
import argparse,json,shutil
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.contracts import require
from quant_research.continuity.session import reference,load_session,task_progress,close_session,session_scope
from quant_research.core.experiment import canonical_hash
from workflow import context,RUN,MODELS,SLOTS,trial_name
from review import CAUSES

def main(workspace):
 root,out,report,ledger=context(workspace);task,session_path,_=load_session(ledger)
 require(task['status']=='active','task already ended')
 progress=task_progress(ledger)
 require(progress['ready'] and progress['N']>=5 and progress['R']==progress['M']==5,'incomplete comparisons/reviews')
 state=ledger.status()['state'];require(canonical_hash(ledger.mandate(state))==canonical_hash(read_json(out/'mandate-before.json')),'economic mandate changed')
 first=read_json(out/'candidates/volume_corr/review-order.json')
 require(first['completed_candidate_trials_at_review']==[trial_name('volume_corr')],'first review gate missed')
 notes=read_json(report/'economic-conclusions.json');summaries=[];receipts=[];unique_accounts=set()
 with session_scope(ledger) as timer,timer.stage('archive_readback'):
  for model in MODELS:
   t=state['trials'][trial_name(model)];require(t['status']=='completed','trial incomplete')
   bundle=t['artifact_manifest_ref'];dest=out/'readback'/model
   if not dest.exists():ledger.store.restore_tree(bundle['sha256'],dest)
   manifest=read_json(ledger.store.resolve(bundle['sha256']))
   require(all(file_hash(dest/name)==item['sha256'] for name,item in manifest['files'].items()),'archive hash mismatch')
   books=read_json(dest/'accounts.json')['accounts'];native=RunStore(dest);unique_accounts.update(v['account_id'] for v in books.values())
   for role,row in books.items():native.load_account(row['account_id'],row['identity'],required=True)
   receipt={'trial_id':t['trial_id'],'bundle':bundle,'restored':str(dest),'members':len(manifest['files']),'all_hashes_passed':True,'role_paths':len(books),'native_account_readbacks':len(books),'unique_account_ids':sorted({v['account_id'] for v in books.values()})}
   rp=report/'receipts'/(model+'-readback.json');write_json(rp,receipt);receipts.append(reference(rp))
   a=read_json(out/'candidates'/model/'economic-analysis.json');pick=lambda role:next(x for x in a['metrics'] if x['role']==role)
   summaries.append({'model':model,'name':MODELS[model][0],'slot':SLOTS[model],'classification':'variant','trial_id':t['trial_id'],'round_number':58,'round_key':task['round_key'],'mechanism':CAUSES[model],'cohort':a['cohort'],'candidate':pick('candidate:normal'),'base':pick('deployed:normal'),'parent7':pick('control:parent7:normal'),'parent_corr':pick('control:parent_corr:normal'),'all_roles':a['metrics'],'comparisons':a['comparisons'],'failed_checks':a['failed_checks'],'qualification':a['qualification'],'economic_conclusion':notes[model],'review_ref':reference(report/'candidates'/model/'review.md'),'analysis_ref':reference(out/'candidates'/model/'economic-analysis.json'),'target_precheck_ref':reference(out/'candidates'/model/'target-precheck.json'),'evaluation_ref':t['evaluation_ref'],'artifact_manifest_ref':bundle})
 result={'run_id':RUN,'round_number':58,'round_key':task['round_key'],'progress':{k:progress[k] for k in ('N','M','R','ready')},'formal_replacements':0,'role_path_count':sum(len(s['all_roles']) for s in summaries),'unique_comparison_accounts':len(unique_accounts),'representative_accounts':1,'candidates':summaries,'first_review_ref':reference(out/'candidates/volume_corr/review-order.json'),'economic_mandate_unchanged':True,'zero_account_infrastructure_failure':'TREND58-VOLUME-CORR'}
 write_json(report/'results.json',result);write_json(report/'progress.json',progress)
 pct=lambda v:f'{100*v:.3f}'
 text=f'# 趋势研究58：五项完整比较与经济复盘\n\n任务`{RUN}`，N/M/R=5/5/5，正式替代0；候选收益、风险与科学资格分别判断。所有回测串行、BLAS单线程，父任务未并行回测。\n\n[收益前方案](plan.md)固定2已有改进/2独立探索/1灵活探索，分类均variant，不宣称新家族。[首候选错误及更正](implementation-error.md)发生于账户前，原代码及基础设施失败保留，修复只改receipt赋值。\n\n每角色100000元独立空仓，2020-08-13—2026-09-08共1473会话。候选七宏观ETF，真实每日Base使用自己的20资产与原生状态式决策；全部为已暴露、当前保留版本历史，不是新样本外。普通T+1、滑点加倍、T+2；100股整手、500元最低调仓、3bps佣金最低5元、普通5bps滑点，压力只翻倍滑点。\n\n| 候选 | 名额 | 年化收益% | 年化波动% | 最大回撤幅度% | 对Base收益差pp | 对强父收益差pp |\n|---|---|---:|---:|---:|---:|---:|\n'
 for s in summaries:
  c=s['candidate'];text+=f'| [{s["name"]}](candidates/{s["model"]}/review.md) | {s["slot"]} | {pct(c["annual_return"])} | {pct(c["annual_volatility"])} | {pct(abs(c["max_drawdown"]))} | {pct(c["base_annual_return_gap"])} | {pct(s["comparisons"]["control:parent_corr"]["normal"]["annual_return_gap"])} |\n'
 b=summaries[0]['base'];p=summaries[0]['parent_corr']
 text+=f'\n真实Base年化{pct(b["annual_return"])}%、波动{pct(b["annual_volatility"])}%、最大回撤幅度{pct(abs(b["max_drawdown"]))}%；历史强父parent_corr为{pct(p["annual_return"])}%/{pct(p["annual_volatility"])}%/{pct(abs(p["max_drawdown"]))}%。研究参照身份不等于正式部署。\n'
 for s in summaries:text+=f'\n## {s["name"]}\n\n{CAUSES[s["model"]]}\n\n{s["economic_conclusion"]}\n\n失败门槛：'+', '.join(s['failed_checks'])+'。\n'
 text+='\n## 必要对照与执行敏感性\n\n候选减控制，单位百分点；回撤列用幅度，负数代表风险降低。\n\n| 候选 | 控制 | 情景 | 年化收益差 | 波动差 | 回撤幅度差 |\n|---|---|---|---:|---:|---:|\n'
 for s in summaries:
  controls=['control:volume_parent'] if SLOTS[s['model']]=='existing_improvement' else ['control:no_trend']
  controls += [k for k in ('control:unweighted','control:reverse') if k in s['comparisons']]
  for role in controls:
   for path in ('normal','cost','delay'):
    q=s['comparisons'][role][path];text+=f'| {s["name"]} | {role} | {path} | {pct(q["annual_return_gap"])} | {pct(q["volatility_increment"])} | {pct(q["drawdown_increment"])} |\n'
 text+='\n## 与第57轮相比学到了什么\n\n本轮直接由中央history_ref读前驱trial的真实交付/复盘，并逐SHA回读；主动排除56轮隔夜均值重复草案。未把57轮反向领先控制或其较好结果改成新候选，也未重开已失败余量/复杂ERC/相对落后交集。两改进直接对旧成交方向起账，另保留更强相关预算参照，使“较弱父改善”和“更佳研究Base”分开。独立的波动状态/时段关系不需要复制Base正252门，收盘位置亦与昨收方向分开。具体结果及未排除解释见上文与逐候选复盘。\n\n合同/实现错误：一次私有receipt输出错误在首账户之前发现，按原链修复、零账户；修复登记的首个反思尝试缺经济字段被公共接口拒绝，改用零执行abandon入口保留失败后再repair，未放行跳过检查。没有父任务提供公式或纠正经济解释。这个单轮只能证明此案例使用了跨轮证据及提前预检，不能保证长期效率改进。\n\n全部真实候选first signal=2020-08-13，无Base预热。各ETF都是条件可选资产，没有某一必需腿，空required_instruments有冻结经济解释；实际目标/决策日历与完整原生订单持仓仍通过公共检查并在经济证据核对。共同预算控制的保留项、实际零信号次数及15情景参与审计见[补充说明](control-and-implementation.md)，第四项历史负证据见[执行前补读](history-application-addendum.md)。代表验证重新绑定本runtime，原始trial包均NAS异目录恢复、逐SHA及全部native load_account核验。计数只含五个不同完整候选，原零账户故障不凑数；首候选完整比较后已立即复盘。\n\n所有原功效/容量/首发PIT/切换/未来126日/影子门槛保持。1473行情日、目标坐标、成交笔数和有效20日干预区块不同；旧曝光不转新样本外。若无正式资格，保留每日Base，完整研究不意味着自动替代。归档与最终状态见receipts/final-verification.json；Git提交与父整合在研究closeout之后单列。\n'
 (report/'README.md').write_text(text,encoding='utf-8')
 ledger.decide({'mode':'broad_search','reason':'Round58 five complete substantive candidates, all reviews; no qualified replacement.','next_action':'Read Round58 originals in next authorized task, preserve strong parents and specific failures; no promotion from old exposed windows.'})
 write_json(report/'handoff.json',ledger.handoff(compact=True));shutil.copyfile(session_path,out/'session-before-closeout.json')
 additional=[]
 for name,source in [('code',root/'tools/research'/RUN),('reports',report),('zero-account-failure',root/'artifacts/continuous-research/trend_following/runs/TREND58-VOLUME-CORR')]:
  bundle=ledger.store.freeze_tree(source);dest=out/'durable-readback'/name
  ledger.store.restore_tree(bundle['sha256'],dest);manifest=read_json(ledger.store.resolve(bundle['sha256']))
  require(all(file_hash(dest/rel)==v['sha256'] for rel,v in manifest['files'].items()),'code/report/failure restoration mismatch')
  additional.append({'kind':name,'bundle':bundle,'restored':str(dest),'members':len(manifest['files']),'all_hashes_passed':True})
 write_json(report/'receipts/code-report-failure-readback.json',{'snapshots':additional,'scope':'Report snapshot precedes this receipt and final closeout; those final objects are archived separately.'})
 paths=[p for p in report.rglob('*') if p.is_file()]+list((root/'tools/research'/RUN).glob('*.py'))
 paths += [p for p in out.glob('*') if p.is_file() and p.name not in ('session.json',) and p.suffix!='.jsonl']
 for directory in ('history','candidates','representative','representative-reference'):
  paths += [p for p in (out/directory).rglob('*') if p.is_file() and p.suffix!='.jsonl']
 paths += [p for p in (root/'artifacts/continuous-research/trend_following/runs/TREND58-VOLUME-CORR').rglob('*') if p.is_file()]
 receipt=close_session(ledger,evidence_refs=[reference(p) for p in sorted(set(paths))],conclusion='Round58 five distinct complete same-cohort comparisons, all five backtested reviewed; zero-account output failure preserved and repaired, no qualified replacement or production change.')
 write_json(report/'receipts/closeout.json',receipt)
 body,_,_=load_session(ledger);ref=body['closeout_ref'];dest=out/'final-readback/closeout.json';dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ledger.store.resolve(ref['sha256']),dest);require(file_hash(dest)==ref['sha256'],'closeout readback mismatch')
 state=ledger.status()['state'];pending=[k for k,t in state['trials'].items() if t['status'] in ('planned','running','retryable')]
 final={'run_id':RUN,'round_number':58,'round_key':body['round_key'],'task_status':body['status'],'closeout_ref':ref,'archive':receipt['archive'],'progress':result['progress'],'lease':state['lease'],'pending_trials':pending,'mode':state['mode'],'closeout_restored':str(dest),'trial_readback_refs':receipts,'code_report_failure_readback_ref':reference(report/'receipts/code-report-failure-readback.json'),'economic_mandate_unchanged':True,'production_changed':False}
 require(body['status']=='completed' and not pending and state['lease'] is None,'final central state incomplete')
 path=report/'receipts/final-verification.json';write_json(path,final);ledger.store.register_objects([ledger.store.stage_object(path,file_hash(path))]);require(file_hash(ledger.store.resolve(file_hash(path)))==file_hash(path),'final receipt archive mismatch')
 print(json.dumps({'run_id':RUN,'status':body['status'],'closeout_ref':ref,'final_verification_ref':reference(path)}))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);main(p.parse_args().workspace)
