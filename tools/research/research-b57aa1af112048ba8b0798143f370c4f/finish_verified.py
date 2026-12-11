"""FIRE48 closeout, truthful inventory and native NAS readback."""
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
import argparse,json
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import reference,task_progress,load_session,task_logs,close_session
from quant_research.continuity.contracts import verify_ref
from study import ROOT,RUN,OUT,REPORT,ledger
ITEMS=[f'FIRE48-{n:02}' for n in range(1,6)]

def progress():
 p=task_progress(ledger());assert p['ready'] and p['reference_matrix_ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
 assert len(p['candidates'])==5 and all(x['comparable'] and x['economic_review'] for x in p['candidates'])
 assert not p['unbound_results'] and p['reference_matrix']['completed']==p['reference_matrix']['reviewed']==1872
 write_json(REPORT/'receipts/task-progress-final.json',p);print({k:p[k] for k in ['N','M','R','ready']},flush=True)

def inventory():
 l=ledger();body,path,_=load_session(l);s=summarize(task_logs(body,path));export(s,OUT/'efficiency-inventory-repaired')
 events=[e for e in s['outcomes'] if e.get('event',e.get('phase'))=='account_result'];rows=[];physical=[]
 cache=RunStore(OUT/'campaign/_accounts');audits={}
 for rp in sorted((OUT/'campaign/bank_fire_cashflow/items').glob('*/result.json')):
  result=read_json(rp)
  for role,ref in {**result['accounts'],**result['base_accounts']}.items():
   assert ref['audit']['status']=='passed'
   rows.append({'item':rp.parent.name,'role':role,'account_id':ref['account_id'],'reused':ref['reused'],'cache_origin':ref.get('cache_origin')})
  from quant_research.continuity.implementation import inspect_participation
  from study import JOBS
  frozen_checks=read_json(OUT/'target-preflight.json')[rp.parent.name]['implementation']
  role_checks={}
  for role,target_key,cost,delay,withdrawal in JOBS:
   ref=result['accounts'][role]
   book,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
   check=ref['identity'].get('implementation_check',frozen_checks[target_key])
   actual=inspect_participation(book,check,delay)
   assert actual['status']=='passed',(rp.parent.name,role,actual)
   if role.startswith('candidate'):
    assert ref['audit']['implementation']==actual
    actual['validation_origin']='original candidate audit, independently repeated read-only'
   else:
    actual['validation_origin']='supplementary read-only native book check against preregistered prepare_check; original audit had no implementation field'
   role_checks[role]=actual
  audits[rp.parent.name]=role_checks
 for mp in sorted((OUT/'campaign/_accounts/accounts').glob('*/manifest.json')):
  cache.load_account(mp.parent.name,read_json(mp)['identity'],required=True);physical.append({'account_id':mp.parent.name,'manifest_sha256':file_hash(mp)})
 assert len(rows)==105 and len(audits)==5 and all(v['status']=='passed' for d in audits.values() for v in d.values())
 result={'run_id':RUN,'mechanisms':5,'actual_attempts':5,'reviewed_attempts':5,'role_paths':len(rows),'physical_manifests':len(physical),'unique_account_identities':len({r['account_id'] for r in rows}),
 'role_declared_new':sum(not x['reused'] for x in rows),'role_declared_reused':sum(x['reused'] for x in rows),'actual_account_result_events':len(events),'actual_new_events':sum(e['new_accounts'] for e in events),'actual_reused_events':sum(e['reused_accounts'] for e in events),'events_by_cache_origin':dict(Counter(e.get('cache_origin') for e in events)),
 'method':'shared native campaign root; new/reused flags are actual role executions, verified_checkpoint events separately disclosed; representative excluded from105roles','reference_cells_inherited':1872,'reference_cells_recomputed':0,'roles':rows,'physical':physical,'implementation_audits':audits}
 write_json(REPORT/'receipts/account-inventory.json',result);print({k:v for k,v in result.items() if k not in ['roles','physical','implementation_audits']},flush=True)

def summary():
 values=[read_json(REPORT/'candidates'/i/'metrics.json') for i in ITEMS];inv=read_json(REPORT/'receipts/account-inventory.json')
 write_json(REPORT/'candidate-summary.json',{'candidates':values,'N':5,'M':5,'R':5,'attempts':5,'reference_recomputed':0})
 lines=['# FIRE48：风险预算、现金兑现与独立选股比较','',
 f'任务 `{RUN}`，研究48。五个不同机制均完成21角色同cohort比较及六项复盘；真实每日Base与原科学门保持，正式替代0，生产变化0。中央N/M/R=5/5/5，1872长期参考自动继承、重算0。','',
 '100万元空仓，2022-01-04—2025-12-31、969会话、17次60会话形成。费用10bps最低5元、整手/容量，双费/T+2、8万元储备、首年4万元提款逐年增长2%。当前旧窗不是独立样本；新规则期为同账户968会话切片。','',
 '| 候选 | 年化收益 | 年化波动 | 回撤幅度 | 对控制/pp | 对父/pp | 对真实Base/pp |','|---|---:|---:|---:|---:|---:|---:|']
 for m in values:
  c=next(r for r in m['roles'] if r['role']=='candidate');pairs=m['comparisons'];i=m['item_id']
  lines.append(f"| [{i} {m['name']}](candidates/{i}/review.md) | {c['annual_return']:.3%} | {c['annual_volatility']:.3%} | {-c['max_drawdown']:.3%} | {100*pairs['control']['normal']['annual_return_gap']:+.3f} | {100*pairs['parent']['normal']['annual_return_gap']:+.3f} | {100*pairs['base:candidate']['normal']['annual_return_gap']:+.3f} |")
 lines+=['','真实每日Base普通年化16.643%、波动6.953%、回撤幅度4.632%。03的parent只是必要控制别名，不是强历史父；04的parent是收益前冻结的同池低波简单参照。', '']
 for m in values:
  n=read_json(REPORT/'candidates'/m['item_id']/'judgment.json')
  lines += [f"**{m['item_id']}**：{n['decision']} {n['unresolved']} 最小证伪或重开条件：{n['minimum_evidence']}",'']
 lines+=['| 候选 | 控制普通/pp | 双费/pp | T+2/pp | 提款/pp | 提款双费/pp |','|---|---:|---:|---:|---:|---:|']
 for m in values:
  p=m['comparisons']['control'];lines.append('| '+m['item_id']+' | '+' | '.join(f"{100*p[k]['annual_return_gap']:+.3f}" for k in ['normal','_cost','_delay','_withdrawal','_withdrawal_cost'])+' |')
 lines+=['','| 候选 | 提款末NAV/元 | 含提款财富/元 | 实付分配/元 | 已发生税/元 | 净分配覆盖 | 储备不足日 | 强卖次数 |','|---|---:|---:|---:|---:|---:|---:|---:|']
 for m in values:
  w=next(r for r in m['roles'] if r['role']=='candidate_withdrawal');cash=m['cash_bridges'][0]
  lines.append(f"| {m['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {cash['cash_paid_cny']:,.2f} | {cash['tax_paid_cny']:,.2f} | {cash['net_paid_coverage']:.2%} | {w['reserve_breaches']} | {w['forced_sales']} |")
 lines+=['','各路径累计实付提款164,864.32元。含提款财富=NAV+累计提款；本金变化=末NAV−100万元。净分配覆盖=(实际付款−已发生股息税)/实付提款；未付应收与资产变现不是分红，覆盖率不证明永续。交易费和已发生税已进NAV，不重复扣费。', '',
 '| 候选 | 股票均值 | 国债均值 | 现金均值 | 新规则现金 | 对控制现金差 | 最大绝对贡献占比 |','|---|---:|---:|---:|---:|---:|---:|']
 for m in values:
  er=read_json(REPORT/'candidates'/m['item_id']/'economic-review.json')['account_summary'];assert er['version']==2
  full=er['roles']['candidate']['periods']['full_cohort'];new=er['roles']['candidate']['periods']['new_rule'];assert full['sessions']==969 and new['sessions']==968
  ex=m['exposures']['candidate'];diff=er['differences']['control']['full_cohort']
  lines.append(f"| {m['item_id']} | {ex.get('stocks',0):.2%} | {ex.get('government',0):.2%} | {full['mean_cash_weight']:.2%} | {new['mean_cash_weight']:.2%} | {diff['mean_cash_weight_gap']:+.2%} | {full['largest_absolute_contribution_share']:.2%} |")
 lines+=['','真实Base股票均值38.86%、黄金20.29%、国债24.66%、现金16.19%。75%股票是历史选择而非用户硬约束；03/04采用40%目标也不等于实际风险完全相同。各角色v2原生摘要保留全期/新规则期的真实分母、持仓、现金、费用、贡献和差额。', '',
 '五项按原资格函数逐项判断；缺独立样本、首发PIT、完整2019起点和未来确认，均不能替代。runner的20会话块bootstrap是已暴露样本的描述性统计，未执行另一个独立功效评价器；17目标差异日不冒充17个独立发布或有效成交事件。具体布尔门见各qualification.json。', '',
 f"105研究角色：new/reused={inv['role_declared_new']}/{inv['role_declared_reused']}，{inv['physical_manifests']}物理manifest，{inv['unique_account_identities']}唯一身份；account_result事件new/reused={inv['actual_new_events']}/{inv['actual_reused_events']}。checkpoint属于复核，不能全部称缓存节省。代表另行计数；旧参考零重算。", '',
 '04提款末NAV较初始100万元减少342,825元，其中包含已付提款164,864元；含提款财富822,039元对应净财富损失177,961元，不能把提款本身当作投资损失。02仅在营业利润大于100万元时计算经营现金÷营业利润，金额门不作用于比率。', '', '[术语补注](clarifications.md)、[收益前计划](plan.md)、[全池与实际目标独立核验](receipts/source-acceptance-20.json)、[完整原生指标](candidate-summary.json)、[账户清单](receipts/account-inventory.json)、[中央进度](receipts/task-progress-final.json)、[异常及验证](validation-and-incidents.md)。', '',
 'NAS原件及全部角色异目录SHA/原生加载、completed最终时钟和无lease/pending详receipts/archive.json；归档与本地Git交付为同一轮，工作区由父后续验收保全。']
 p=REPORT/'README.md';assert not p.exists();p.write_text('\n'.join(lines)+'\n',encoding='utf-8')
 print('final economic summary written',flush=True)

def close():
 l=ledger();conclusion=read_json(REPORT/'conclusion.json')['conclusion']
 l.decide({'mode':'broad_search','reason':conclusion,'next_action':'FIRE48结案；后续授权新一轮须新task49，保留真实Base、原科学资格与1872长期参考，不continue已结案task。','resume_condition':None})
 refs=[reference(p) for p in sorted(REPORT.rglob('*')) if p.is_file() and p.name!='artifact_bundle.json']
 refs += [reference(p) for p in sorted((ROOT/'tools/research'/RUN).glob('*.py'))]
 refs += [reference(p) for p in sorted(OUT.glob('*.json')) if p.name not in ('session.json','artifact_bundle.json')]
 rec=close_session(l,evidence_refs=refs,conclusion=conclusion,document_metadata={});write_json(REPORT/'receipts/closeout.json',rec);print('closed',rec['task_status'],flush=True)

def archive():
 l=ledger();body,path,_=load_session(l);assert body['status']=='completed'
 rec=read_json(verify_ref(body['closeout_ref'],ROOT));p=read_json(verify_ref(rec['result_ref'],ROOT))['delivery_progress'];assert p['ready']
 export(summarize(task_logs(body,path)),OUT/'efficiency-final')
 destroot=ROOT/'artifacts/research-sessions'/(RUN+'-readback');bundles={};backs={}
 for name,src in [('artifacts',OUT),('reports',REPORT),('code',ROOT/'tools/research'/RUN)]:
  bundle=l.store.freeze_tree(src);dst=destroot/(name+'-'+bundle['sha256'][:16]);manifest=read_json(l.store.resolve(bundle['sha256']))
  if not dst.exists():l.store.restore_tree(bundle['sha256'],dst)
  assert all(file_hash(dst/k)==v['sha256'] for k,v in manifest['files'].items())
  bundles[name]=bundle;backs[name]={'path':str(dst),'files':len(manifest['files'])};print(name,len(manifest['files']),'SHA readback passed',flush=True)
 restored=Path(backs['artifacts']['path']);seen=set();copies=0;rep=set()
 for mp in restored.rglob('manifest.json'):
  if mp.parent.parent.name!='accounts':continue
  m=read_json(mp)
  if 'identity' not in m:continue
  RunStore(mp.parent.parent.parent).load_account(mp.parent.name,m['identity'],required=True)
  if 'representative' in mp.parts:rep.add(mp.parent.name)
  else:seen.add(mp.parent.name);copies+=1
 inv=read_json(REPORT/'receipts/account-inventory.json');assert len(seen)==inv['unique_account_identities'] and copies==inv['physical_manifests']
 # Load every declared role from the restored native store, including aliases.
 cache=RunStore(restored/'campaign/_accounts');roles=0
 for rp in (restored/'campaign/bank_fire_cashflow/items').glob('*/result.json'):
  result=read_json(rp)
  for r in {**result['accounts'],**result['base_accounts']}.values():cache.load_account(r['account_id'],r['identity'],required=True);roles+=1
 assert roles==105
 state=l.status()['state'];pending=[k for k,v in state['trials'].items() if v['status'] in ('planned','retryable','running')];assert not pending and not state['lease']
 proof={'run_id':RUN,'round':48,'status':'completed','N':5,'M':5,'R':5,'actual_attempts':5,'attempt_reviews':5,'ready':True,'reference_matrix':p['reference_matrix'],'inherited_reference_replays':0,'roles_native_readback':roles,'unique_campaign_account_ids_readback':len(seen),'campaign_manifests_readback':copies,'representative_unique_ids_readback':len(rep),'bundles':bundles,'readbacks':backs,'closeout_ref':body['closeout_ref'],'storage_measurements':rec['storage_measurements'],'evidence_archive':rec['evidence_archive'],'lease':state['lease'],'pending':pending,'production_changes':0,'observed_at_utc':datetime.now(timezone.utc).isoformat(),'writer_handoff':'completed; parent owns acceptance merge and preservation'}
 revision=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback',proof);assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/independent-readback')==(proof,revision)
 proof['mysql_revision']=revision;write_json(REPORT/'receipts/archive.json',proof);obj=l.store.stage_object(REPORT/'receipts/archive.json');l.store.register_objects([obj]);assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
 print({'roles':roles,'unique':len(seen),'archive_receipt_sha':obj['sha256']},flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['progress','inventory','summary','close','archive']);args=p.parse_args();globals()[args.action]()
