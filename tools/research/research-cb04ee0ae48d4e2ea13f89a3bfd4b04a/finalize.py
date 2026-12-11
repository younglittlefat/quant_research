from common import *
import sys,json,shutil
from quant_research.adapters.storage import RunStore

def definitions():return read_json(ART/'active-designs.json')['definitions']
def own_files():return [p for p in CODE.iterdir() if p.is_file()]
def pending(s):return {k:t['status'] for k,t in s['trials'].items() if t['status'] in ('planned','retryable','running')}
def summary():
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('economic_summary'):
  progress=session.task_progress(l);rows=[];ids=set();new=reused=0
  for d in definitions():
   f=ART/'candidates'/d['item_id'];e=f/'evaluation';v=read_json(e/'development-review.json');acc=read_json(e/'accounts.json');j=read_json(REPORT/'candidates'/d['item_id']/'current-judgment.json');r=read_json(e/'result.json')
   assert len(acc)==len(read_json(f/'providers-final.json'))*3
   for a in acc.values():ids.add(a['account_id']);new+=int(not a['reused']);reused+=int(a['reused'])
   rows.append({'item_id':d['item_id'],'name':d['name'],'judgment':j,'result_ref':ref(e/'result.json'),'review_ref':ref(REPORT/'candidates'/d['item_id']/'review.md'),'bundle':read_json(f/'evaluation-receipt.json')['bundle'],'accounts':{k:{z:a[z] for z in ('account_id','manifest_sha256','reused','cache_origin')} for k,a in acc.items()},'metrics':v['roles'],'comparisons':v['comparisons'],'scientific_gates':r['gates'],'complete':r['descriptive_comparison_complete']})
  matrix={'run_id':RUN,'round_number':247,'batch_round':'3/10','comparisons':len(rows),'formal_role_paths':sum(len(x['accounts']) for x in rows),'formal_unique_account_ids':len(ids),'actual_new_role_paths':new,'actual_reused_role_paths':reused,'rows':rows};write_json(REPORT/'receipts/economic-matrix.json',matrix);write_json(REPORT/'acceptance-progress.json',progress)
  lines=['# 自适应ETF第247轮：第3/10轮交付','',f"{len(rows)}个不同完整候选，共{matrix['formal_role_paths']}角色路径、{len(ids)}唯一账户ID；实际new/reused={new}/{reused}。中央N/M/R={progress['N']}/{progress['M']}/{progress['R']}，ready={progress['ready']}，有账复盘率{progress['economic_review_rate']}。真实609日2021-07-01—2023-12-29、5万元空仓、44收益资产部署Base、100份整手/最低5元。普通5bps/T+1，成本20bps/T+1，延迟5bps/T+2；窗口已曝光，合法描述性完成不等于科学资格。",'', '|候选|情景|年化收益|年化波动|最大回撤|对Base差pp|对matched差pp|对fixed差pp|','|---|---|---:|---:|---:|---:|---:|---:|']
  for row in rows:
   for s in ('normal','cost','delay'):
    m=row['metrics']['information:'+s]['metrics'];g=row['comparisons'];lines.append(f"|{row['item_id']}|{s}|{m['annual_return']*100:.3f}%|{m['annual_volatility']*100:.3f}%|{m['max_drawdown']*100:.3f}%|{g['deployed:'+s]['annual_return_gap']*100:+.3f}|{g['matched:'+s]['annual_return_gap']*100:+.3f}|{g['fixed:'+s]['annual_return_gap']*100:+.3f}|")
  for row in rows:
   lines+=['',row['item_id']+' '+row['name']+'：'+row['judgment']['decision']+' 见[正式六项复盘](candidates/'+row['item_id']+'/review.md)。']
  lines+=['','04条件损失与无条件控制、05一手启发式与连续20/80控制，盲目标均609×44差0，保留为零账户预筛，不计N/M；失败登记及原目标全部保留。补项各自收益前独立草案、精确历史SHA、父方向反馈后冻结，不修改旧04/05字节。01虚拟收益重投是目标比例代理，不称实际不交易或份额买持；matched为本轮同来源每日各半去机制控制，自比不证明旧目标文件身份。','', '公共约束是maxgross1、完整44列63Cov预测方差不超过当日真实Base以及实现风险和原科学门。原Base609日gross全1；取消历史私有G断言没有带来新增名义资本。raw1为本轮事前设计、最终各角色独立风险下封顶，现金与实仓不同，不按全期收益后匹配实现风险。原12目标/有效事件、42活动日、1pp/80%功效、PIT/容量/未来252新日确认保持。内部状态、目标差异日、event_blocks_v2、实际买卖/持有/主导切换及统计功效分开。','', '报价全表42码，与44收益列交集36；8收益无当前报价与6报价不在合同各列在source-audit，28全窗预核只是来源子集。初始五式直接并集13而非14，511010原仅来源预查，补项07已实际使用511010，有效五项直接输入并集14；原计数错误及更正都保留。513500唯一2022-03-29中段缺口，其方案共同63观察/当日eligible回退Base；三商品observed与eligible不同，能化前62日和豆粕2021-12-21失格保持，不填值。来源是当前留存ETF总收益/T收盘原报价，不是真实carry、CPI、实体利润、首发PIT或精确开盘深度。','', '工程原失败完整保留：probe第44行括号缺失，扫描/编译和错误继续执行均在0账户前失败；原脚本字节及两份日志保全，局部修复后新QA通过才独立执行。随后04、05真实零差异导致盲预筛停止，未改公式凑数；补项两组目标均已通过，但最终摘要引用旧文件名失败，仅新增completion读取已有目标并补存摘要，没有重算或改旧目标。analysis缩写的引号及completion追加缺换行各一次编译失败，原错误源码字节/QA日志保留，新名QA成功后才执行；经济provider不受影响。01事件精度补注明确仅普通/成本有效均3，未声称延迟有效事件计算；02补注明确63暖机与中段缺口63日、全期成交费与新规则现金分母。pandas fillna FutureWarning原日志保留，不称零警告。首项经济复盘完成再执行下一项；全部有账尝试100%六项正式复盘，不删除失败尝试。','', '验证与归档：公共未改版本28passed/1skipped复用，初始私有7项边界测试passed、补项独立2项passed，实际命令/返回码/stdout/stderr及每次独立basetemp和编译目录全部保存。前缀和整手盲检查只是可实施必要条件，不替代科学资格。每项原生NAS bundle异目录逐member SHA、manifest与609日账表回读；支持来源/历史/草案/错误/目标/QA/报告另NAS归档回读。当前活流不被声明为不可变证据，结束后快照回读。计时只记录真实阶段，task前未知不倒填。','', '隔离branch codex/aer-ten-20261002-03，worktree D:/git/quant-research-aer-ten-20261002-03；只提交本轮reports/tools。临时源码、pytest/compile和NAS独立回读在本run ART；不清理/merge/搬迁，交父验收保全后才由父派下一代理。']
  (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n');print(json.dumps({k:matrix[k] for k in ('comparisons','formal_role_paths','formal_unique_account_ids','actual_new_role_paths','actual_reused_role_paths')}))
def readback():
 l=MySQLResearchLedger(LANE,workspace=ROOT);rows=[];ids=set();paths=0
 with session.session_scope(l) as timer,timer.stage('account_nas_readback'):
  for d in definitions():
   item=d['item_id'];f=ART/'candidates'/item;bundle=read_json(f/'evaluation-receipt.json')['bundle'];dest=ART/'independent-readback'/item;restored=l.store.restore_tree(bundle['sha256'],dest);members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(dest/n)==x['sha256'] for n,x in members.items());acc=read_json(dest/'accounts.json');assert len(acc)==len(read_json(f/'providers-final.json'))*3;store=RunStore(dest/'run');checked=[]
   for k,a in acc.items():
    tables,manifest=store.load_account(a['account_id'],a['identity'],required=True);assert len(tables['daily_equity'])==609 and manifest['audit']==a['audit'];mp=dest/'run/accounts'/a['account_id']/'manifest.json';assert file_hash(mp)==a['manifest_sha256'];ids.add(a['account_id']);checked.append({'role':k,'account_id':a['account_id'],'manifest_sha256':file_hash(mp),'sessions':609,'reused':a['reused']})
   paths+=len(acc);rows.append({'item_id':item,'bundle':bundle,'restore':restored,'files_verified':len(members),'accounts':checked})
  p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];matrix=read_json(REPORT/'receipts/economic-matrix.json');assert matrix['formal_role_paths']==paths and matrix['formal_unique_account_ids']==len(ids);write_json(REPORT/'acceptance-progress.json',p);write_json(REPORT/'receipts/account-readback.json',{'rows':rows,'formal_role_paths':paths,'formal_unique_account_ids':len(ids),'all_native_members_hash_checked':True,'all_native_accounts_loaded':True});print(json.dumps({'role_paths':paths,'unique_ids':len(ids),'N':p['N'],'M':p['M'],'R':p['R'],'ready':p['ready']}))
def support():
 l=MySQLResearchLedger(LANE,workspace=ROOT);label='support-archive';dest=ART/label;assert not dest.exists();active={'session.json','timing.jsonl','timing-links.jsonl','support.started.json','support.stdout.txt','support.stderr.txt'}
 paths=own_files()+[p for p in REPORT.rglob('*') if p.is_file()]+[p for p in ART.iterdir() if p.is_file() and p.name not in active]
 for sub in ('restored-originals','representative'):
  paths += [p for p in (ART/sub).rglob('*') if p.is_file()]
 for sub in ART.iterdir():
  if sub.is_dir() and (sub.name.startswith('compile-') or sub.name.startswith('pytest-')):paths += [p for p in sub.rglob('*') if p.is_file()]
 for sub in (ART/'candidates').iterdir():paths += [p for p in sub.iterdir() if p.is_file()]
 paths=list(dict.fromkeys(paths));mapping=[]
 with session.session_scope(l) as timer,timer.stage('support_nas_readback'):
  for src in paths:
   rel=src.relative_to(ROOT);target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target);mapping.append({'path':str(src),'bundle_member':rel.as_posix(),'sha256':file_hash(src)})
  write_json(dest/'path-map.json',mapping);bundle=l.store.freeze_tree(dest);restored=l.store.restore_tree(bundle['sha256'],ART/'independent-readback/support');members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(Path(restored['path'])/n)==a['sha256'] for n,a in members.items());deps={}
  def collect(x):
   if isinstance(x,dict):
    if isinstance(x.get('path'),str) and isinstance(x.get('sha256'),str):
     p=Path(x['path'])
     if p.is_file():assert file_hash(p)==x['sha256'],p;deps[(str(p),x['sha256'])]=x
    for z in x.values():collect(z)
   elif isinstance(x,list):
    for z in x:collect(z)
  for n in ('source-audit.json','history-readback.json','history-supplement.json','replacement-history.json'):collect(read_json(ART/n))
  for d in definitions():
   f=ART/'candidates'/d['item_id'];collect(read_json(f/'registered-plan.json'));collect(read_json(f/'providers-final.json'))
  staged=[l.store.stage_object(Path(x['path']),x['sha256']) for x in deps.values()];l.store.register_objects(staged);l.store.resolve_many(x['sha256'] for x in deps.values());write_json(REPORT/'receipts/support-archive.json',{'bundle':bundle,'restore':restored,'files':len(mapping),'dependencies_verified':list(deps.values()),'excluded_current_active_streams':sorted(active),'all_old_failed_logs_retained':True});print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(mapping),'dependencies':len(deps)}))
def close():
 l=MySQLResearchLedger(LANE,workspace=ROOT);p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];s=l.status()['state'];assert not s['lease'] and not pending(s);active={'session.json','timing.jsonl','timing-links.jsonl','final-close.started.json','final-close.stdout.txt','final-close.stderr.txt'};refs=[ref(x) for x in REPORT.rglob('*') if x.is_file()]+[ref(x) for x in own_files()]+[ref(x) for x in ART.iterdir() if x.is_file() and x.name not in active]+[ref(ART/'candidates'/d['item_id']/'evaluation-receipt.json') for d in definitions()];refs=list({(x['path'],x['sha256']):x for x in refs}.values());metadata={x.relative_to(ROOT).as_posix():{'status':'historical','purpose':'AER247第3/10轮曝光研究：'+x.name,'retention_reason':'保留计划/来源/完整账/复盘/错误/科学资格边界'} for x in REPORT.rglob('*.md')};receipt=session.close_session(l,evidence_refs=refs,conclusion=f"AER247第3/10轮五个不同经济候选全三情景和全部有账尝试100%正式复盘，N/M/R={p['N']}/{p['M']}/{p['R']} ready={p['ready']}；原风险/科学门/PIT/容量/未来确认保持，原04/05零账户失效不计N。原生与支持NAS逐SHA异目录回读及私有QA完成，0lease/0pending，不部署。仅交父验收合main保全，不开启下一轮。",document_metadata=metadata);write_json(REPORT/'receipts/closeout.json',receipt);s=l.status()['state'];assert not s['lease'] and not pending(s);write_json(REPORT/'receipts/final-central-status.json',{'lease':s['lease'],'pending_trials':pending(s),'task':RUN,'closed':True,'final_clock':receipt.get('final_clock')});print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))
if __name__=='__main__':{'summary':summary,'readback':readback,'support':support,'close':close}[sys.argv[1]]()