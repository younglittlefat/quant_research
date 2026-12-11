from common import *
import sys,json,shutil
from quant_research.adapters.storage import RunStore,Snapshot

def definitions():return read_json(ART/'frozen-designs.json')['definitions'][1:]+read_json(ART/'frozen-designs06.json')['definitions']
def own_files():return [p for p in CODE.iterdir() if p.is_file()]
def pending(s):return {k:t['status'] for k,t in s['trials'].items() if t['status'] in ('planned','retryable','running')}

def summary():
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('economic_summary'):
  p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];rows=[];ids=set();new=reused=0
  for d in definitions():
   f=ART/'candidates'/d['item_id'];rp=REPORT/'candidates'/d['item_id'];v=read_json(f/'evaluation/development-review.json');r=read_json(f/'evaluation/result.json');acc=read_json(f/'evaluation/accounts.json')
   for z in acc.values():ids.add(z['account_id']);new+=int(not z['reused']);reused+=int(z['reused'])
   rows.append({'item_id':d['item_id'],'name':d['name'],'judgment':read_json(rp/'current-judgment.json'),'detailed_decision':read_json(rp/'analysis-full.json')['decision'],'review_ref':ref(rp/'review.md'),'economic_review_ref':ref(rp/'economic-review.json'),'bundle':read_json(f/'evaluation-receipt.json')['bundle'],'accounts':{k:{q:z[q] for q in ('account_id','manifest_sha256','reused','cache_origin')} for k,z in acc.items()},'metrics':v['roles'],'comparisons':v['comparisons'],'scientific_gates':r['gates'],'full_candidate_replay_allowed':r['full_candidate_replay_allowed'],'complete':r['descriptive_comparison_complete']})
  matrix={'run_id':RUN,'round_number':254,'batch_round':'10/10','comparisons':len(rows),'formal_role_paths':sum(len(x['accounts']) for x in rows),'formal_unique_account_ids':len(ids),'actual_new_role_paths':new,'actual_reused_role_paths':reused,'zero_account_prechecks':['AER254-01'],'rows':rows};write_json(REPORT/'receipts/economic-matrix.json',matrix);write_json(REPORT/'acceptance-progress.json',p)
  lines=['# 自适应ETF AER254：第10/10轮交付','',f"五项不同经济问题02/03/04/05/06完整三情景，N/M/R={p['N']}/{p['M']}/{p['R']}、ready={p['ready']}、六项复盘率{p['economic_review_rate']}。正式{matrix['formal_role_paths']}角色路径、{len(ids)}唯一native ID，actual new/reused={new}/{reused}；A196-02历史七步代表另列，不计候选或真实部署Base。",'', '真实44ETF每日Base，50000元空仓同609已曝光会话2021-07-01—2023-12-29；100份整手、最低5元，普通5bps T+1、成本20bps T+1（3bps比例佣金与最低5元取高+17bps不利滑点）、延迟5bps T+2。最终完整44维Cov63独立向下cap<=当日Base风险/gross<=1，cap后不补债；原500小额/2000反转/3真实成交日冷却保持。','', '|候选|情景|年化收益|年化波动|最大回撤|相对Base pp|相对matched pp|相对TEN pp|','|---|---|---:|---:|---:|---:|---:|---:|']
  for row in rows:
   for sc in ('normal','cost','delay'):
    m=row['metrics']['information:'+sc]['metrics'];c=row['comparisons'];lines.append(f"|{row['item_id']}|{sc}|{m['annual_return']*100:.3f}%|{m['annual_volatility']*100:.3f}%|{m['max_drawdown']*100:.3f}%|{c['deployed:'+sc]['annual_return_gap']*100:+.3f}|{c['matched:'+sc]['annual_return_gap']*100:+.3f}|{c['ten:'+sc]['annual_return_gap']*100:+.3f}|")
  for row in rows:lines+=['',row['item_id']+' '+row['name']+'：'+row['detailed_decision']+' [完整六项复盘](candidates/'+row['item_id']+'/review.md)，[真实机制审计](candidates/'+row['item_id']+'/mechanism-audit.json)。']
  lines+=['','01黄金二阶规则information准备/资本通过，但冻结matched首正GOLD资本248.93<359.30元，正式账户0、不计N；没有改变new_trade/本金/权重/风险门救门，也不把家族概括为不可实施。其失败原件、原草案与冻结源码SHA保留。[预检解释](candidates/AER254-01/precheck.md)。06为独立新编号经济问题，父收益前审读后追加冻结；既有02–05规则/源码不变。','', '02前63训练与后20残差不重叠；旧24802实际同63窗内最后20残差/std，分段63/20近邻为24505。旧25305“失败”范围消歧见[补注](candidates/AER254-02/history-scope-note.md)，本轮02三景输全部非Base对照，已真实实施且省matched费用仍输，不称仅费用或未成交。03名义报价1/2位Decimal精确坡度/水平差，真实等值TEN，无容忍带；三景黄金8新买/300映射持有日/14实际有无转换，单黄金组主导标签切换0不代表未实施。原24904三景输当时fixed/TEN且无资格，非旧三景收益为负或输Base，详见[历史及实施补注](candidates/AER254-03/history-and-presence-note.md)。04动态信息/AR/price每日采用，静态固定；T收盘nextclose-to-close只排序代理，T+1不能捕获已发生隔夜，T+2原延迟压力。05融资借还循环单位相消，不称收入/短贷，净流控制非完整19606复刻。06报价上/下平方变差pp²、等平方/全零TEN，不称融资冲击或已观察真实久期。','', '融资原表2840行与Treasury3422行是记录数，原10日融资source83全1222判定会话/1207 ready，同cohort609/600；额外7日599旧审计保留但不采用。SHIBOR3393原表记录，国内当日20:00原可知时点/age7，06新source-ready609日不等独立发布或干预。来源更新/重叠窗口/采用日/目标/有效成交/活动日/新买/实持/真实切换与功效分别按原定义报告；形成预热和中途回退各项分列。TEN是本项shared-ready角色，含Base回退，不能称全期纯债或跨候选搬收益。','', '原12目标/12有效、42活动、1pp80%功效、普通年化+1pp/Sharpe+.1/风险不增、压力/PIT首发/开盘容量/部署历史等价与未来252新日门未改。活动return_gap为最大绝对单日差，不是年化+1pp；T2未额外计算功效即明示。描述性账户完整不自动获得替代资格，0正式推进/0生产切换。贡献、现金和费用的全609与延迟后新段均是同一原账户描述切片；费用已含最低费/滑点，不重复扣除。holding按延迟实持判断，所有腿首正一手不足保留诊断但硬门只跟冻结new_trade一致。','', '首完整02六项复盘父全文验收后才03，其后03→04→05→06逐项完整账和复盘严格串行。QA及失败命令按真实时钟记录，读/等待不回填；bootstrap SHA同名恢复冲突、私有语法修复和01资本失败均保存，未重算有效旧历史账、不隐藏曝光。公共AER经济代码保持原基线；私有5边界+06三边界及控制字符/编译回执见QA。','', '全部原账bundle、支持来源/代码/QA/失败、正式复盘NAS异目录SHA回读后才closeout。研究终止时钟与结束后回执操作分开。本run只提交自己的reports/tools；STOP所有写入交父审读、原账验收和main/D盘保全，不自行merge/迁移/删除，不启动11轮。','', '入口：[原冻结计划](plan.md)、[06独立计划](plan06.md)、[实际矩阵](receipts/economic-matrix.json)、[账户回读](receipts/account-readback.json)、[支持归档](receipts/support-archive.json)、[QA/失败](receipts/final-quality-and-failure-inventory.json)、[结案时钟](receipts/closeout.json)、[末回执](receipts/final-receipts-readback.json)。']
  (REPORT/'README.md').write_text(chr(10).join(lines)+chr(10),encoding='utf8',newline=chr(10));print(json.dumps({k:matrix[k] for k in ('comparisons','formal_role_paths','formal_unique_account_ids','actual_new_role_paths','actual_reused_role_paths')}))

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
 l=MySQLResearchLedger(LANE,workspace=ROOT);dest=ART/'support-archive';assert not dest.exists();active={'session.json','timing.jsonl','timing-links.jsonl','support.started.json','support.command.json','support.stdout.txt','support.stderr.txt'}
 paths=own_files()+[p for p in REPORT.rglob('*') if p.is_file()]+[p for p in ART.iterdir() if p.is_file() and p.name not in active]
 for sub in ('restored-originals','prior-dependencies','history-originals','history-corrections-v2','predecessor-objects','representative'):paths += [p for p in (ART/sub).rglob('*') if p.is_file()]
 for sub in ART.iterdir():
  if sub.is_dir() and (sub.name.startswith('compile-') or sub.name.startswith('pytest-') or sub.name.startswith('qa-') or sub.name.startswith('report-qa-') or sub.name.startswith('probe-mode-')):paths += [p for p in sub.rglob('*') if p.is_file()]
 for sub in (ART/'candidates').iterdir():paths += [p for p in sub.rglob('*') if p.is_file() and 'evaluation' not in p.relative_to(sub).parts]
 paths=list(dict.fromkeys(paths));mapping=[];excluded=[]
 with session.session_scope(l) as timer,timer.stage('support_nas_readback'):
  for src in paths:
   rel=src.relative_to(ROOT);target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target);mapping.append({'path':str(src),'bundle_member':rel.as_posix(),'sha256':file_hash(src)})
   if src.name=='artifact_bundle.json':excluded.append({'original_ref':ref(src),'excluded_bundle_path':rel.as_posix()})
  write_json(dest/'path-map.json',mapping);bundle=l.store.freeze_tree(dest);restored=l.store.restore_tree(bundle['sha256'],ART/'independent-readback/support');members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(Path(restored['path'])/n)==a['sha256'] for n,a in members.items());assert len(members)==len(mapping)-len(excluded)+1
  for i,z in enumerate(excluded):
   r=z['original_ref'];obj=l.store.stage_object(Path(r['path']),r['sha256']);l.store.register_objects([obj]);out=ART/'independent-readback/excluded-manifests'/str(i)/'artifact_bundle.json';out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(l.store.resolve(r['sha256']),out);assert file_hash(out)==r['sha256'];z['independent_readback_ref']=ref(out)
  deps={}
  def collect(x):
   if isinstance(x,dict):
    if isinstance(x.get('path'),str) and isinstance(x.get('sha256'),str):deps[(x['path'],x['sha256'])]=x
    for z in x.values():collect(z)
   elif isinstance(x,list):
    for z in x:collect(z)
  for n in ('source-restoration-v2.json','history-readback.json','history-corrections-v2.json','predecessor-links.json','draft-source-audit-v2.json','replacement-source-audit-v2.json','current-source-bindings.json','current-source-bindings06.json','frozen-designs.json','frozen-designs06.json'):
   collect(read_json(ART/n))
  for qa in (REPORT/'receipts').glob('qa*.json'):collect(read_json(qa))
  for d in definitions():
   f=ART/'candidates'/d['item_id'];collect(read_json(f/'registered-plan.json'));collect(read_json(f/'providers-final.json'));collect(read_json(f/'evaluation/accounts.json'))
   if (f/'original-parent-replay.json').exists():collect(read_json(f/'original-parent-replay.json'))
   if (f/'base-gold-zero-source.json').exists():collect(read_json(f/'base-gold-zero-source.json'))
  verified=[]
  for i,r in enumerate(deps.values()):
   p=Path(r['path']);method='originalcurrentbytes'
   if not p.is_file() or file_hash(p)!=r['sha256']:p=Path(l.store.resolve(r['sha256']));method='NASoriginalSHA'
   obj=l.store.stage_object(p,r['sha256']);l.store.register_objects([obj]);out=ART/'independent-readback/source-dependencies'/str(i)/p.name;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(l.store.resolve(r['sha256']),out);assert file_hash(out)==r['sha256'];verified.append({'original_ref':r,'readback_ref':ref(out),'source_method':method})
  write_json(REPORT/'receipts/support-archive.json',{'bundle':bundle,'restore':restored,'support_source_file_count':len(mapping),'path_map_count':len(mapping),'actual_manifest_member_count':len(members),'excluded_same_name_manifest_count':len(excluded),'separately_verified_excluded_manifests':excluded,'dependencies_verified':verified,'excluded_current_active_streams':sorted(active),'all_support_member_sha_verified':True,'all_failed_originals_retained':True});print(json.dumps({'bundle_sha256':bundle['sha256'],'sources':len(mapping),'pathmap':len(mapping),'members':len(members),'excluded_manifests':len(excluded),'dependencies':len(verified)}))

def close():
 l=MySQLResearchLedger(LANE,workspace=ROOT);p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];s=l.status()['state'];assert not s['lease'] and not pending(s);assert read_json(REPORT/'receipts/support-archive.json')['all_support_member_sha_verified'];active={'session.json','timing.jsonl','timing-links.jsonl','final-close.started.json','final-close.command.json','final-close.stdout.txt','final-close.stderr.txt'};refs=[ref(x) for x in REPORT.rglob('*') if x.is_file()]+[ref(x) for x in own_files()]+[ref(x) for x in ART.iterdir() if x.is_file() and x.name not in active]+[ref(ART/'candidates'/d['item_id']/'evaluation-receipt.json') for d in definitions()];refs=list({(x['path'],x['sha256']):x for x in refs}.values());metadata={x.relative_to(ROOT).as_posix():{'status':'historical','purpose':'AER254第10/10轮曝光研究：'+x.name,'retention_reason':'保留冻结来源、原账、失败、复盘与资格边界'} for x in REPORT.rglob('*.md')};receipt=session.close_session(l,evidence_refs=refs,conclusion=f"AER254第10/10轮五个不同经济候选全部同cohort三情景、原账100%正式六项复盘，N/M/R={p['N']}/{p['M']}/{p['R']} ready={p['ready']}；原50000/风险/活动/功效/Sharpe/压力/PIT/容量/未来确认保持，不部署。代码/源/所有原账/失败/正式review NAS异目录原SHA核验，0lease/0pending；仅交父验收合main保全，不开第11轮。",document_metadata=metadata);write_json(REPORT/'receipts/closeout.json',receipt);s=l.status()['state'];assert not s['lease'] and not pending(s);write_json(REPORT/'receipts/final-central-status.json',{'lease':s['lease'],'pending_trials':pending(s),'task':RUN,'closed':True,'final_clock':receipt.get('final_clock')});print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))
if __name__=='__main__':{'summary':summary,'readback':readback,'support':support,'close':close}[sys.argv[1]]()
