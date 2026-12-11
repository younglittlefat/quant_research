from common import *
import sys,json,shutil
from quant_research.adapters.storage import RunStore

def definitions():return read_json(ART/'registration-definitions.json')['definitions']
def own_files():return [p for p in CODE.iterdir() if p.is_file()]
def pending(s):return {k:t['status'] for k,t in s['trials'].items() if t['status'] in ('planned','retryable','running')}
def summary():
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('economic_summary'):
  progress=session.task_progress(l);rows=[];ids=set();new=reused=0
  for d in definitions():
   f=ART/'candidates'/d['item_id'];e=f/'evaluation';v=read_json(e/'development-review.json');acc=read_json(e/'accounts.json');j=read_json(REPORT/'candidates'/d['item_id']/'current-judgment.json');r=read_json(e/'result.json');assert len(acc)==len(read_json(f/'providers-final.json'))*3
   for a in acc.values():ids.add(a['account_id']);new+=int(not a['reused']);reused+=int(a['reused'])
   rows.append({'item_id':d['item_id'],'name':d['name'],'judgment':j,'result_ref':ref(e/'result.json'),'review_ref':ref(REPORT/'candidates'/d['item_id']/'review.md'),'bundle':read_json(f/'evaluation-receipt.json')['bundle'],'accounts':{k:{z:a[z] for z in ('account_id','manifest_sha256','reused','cache_origin')} for k,a in acc.items()},'metrics':v['roles'],'comparisons':v['comparisons'],'scientific_gates':r['gates'],'complete':r['descriptive_comparison_complete']})
  matrix={'run_id':RUN,'round_number':248,'batch_round':'4/10','comparisons':len(rows),'formal_role_paths':sum(len(x['accounts']) for x in rows),'formal_unique_account_ids':len(ids),'actual_new_role_paths':new,'actual_reused_role_paths':reused,'rows':rows};write_json(REPORT/'receipts/economic-matrix.json',matrix);write_json(REPORT/'acceptance-progress.json',progress)
  lines=['# 自适应ETF第248轮：第4/10轮交付','',f"五个不同经济候选已完整比较，{matrix['formal_role_paths']}角色路径、{len(ids)}唯一账户ID，实际new/reused={new}/{reused}。中央N/M/R={progress['N']}/{progress['M']}/{progress['R']}、ready={progress['ready']}，有账六项复盘率{progress['economic_review_rate']}。本轮没有合格每日部署替代。",'', '真实同cohort为2021-07-01—2023-12-29的609官方会话、50000元空仓、44列收益资产部署Base，100份整手/最低5元。普通5bps/T+1、成本20bps/T+1、延迟5bps/T+2；commission_cny已经含最低费和不利滑点，未重复扣。所有年化收益/波动以百分数表示，最大回撤负值；历史窗口已曝光，描述性完成不等于新样本外确认。','', '|候选|情景|年化收益|年化波动|最大回撤|对Base收益差pp|对matched收益差pp|对fixed收益差pp|对TEN收益差pp|','|---|---|---:|---:|---:|---:|---:|---:|---:|']
  for row in rows:
   for scenario in ('normal','cost','delay'):
    m=row['metrics']['information:'+scenario]['metrics'];g=row['comparisons'];fixed=f"{g['fixed:'+scenario]['annual_return_gap']*100:+.3f}" if 'fixed:'+scenario in g else '无独立fixed（matched即固定30/70）';lines.append(f"|{row['item_id']}|{scenario}|{m['annual_return']*100:.3f}%|{m['annual_volatility']*100:.3f}%|{m['max_drawdown']*100:.3f}%|{g['deployed:'+scenario]['annual_return_gap']*100:+.3f}|{g['matched:'+scenario]['annual_return_gap']*100:+.3f}|{fixed}|{g['ten:'+scenario]['annual_return_gap']*100:+.3f}|")
  for row in rows:lines+=['',row['item_id']+' '+row['name']+'：'+row['judgment']['decision']+' 见[正式六项复盘](candidates/'+row['item_id']+'/review.md)。']
  lines+=['','必要强控制收益/波动/回撤逐三情景完整列于每项review与[经济矩阵](receipts/economic-matrix.json)。原四科学门只含Base/matched普通和成本，延迟没有原有效事件/功效计算；extra控制影响经济决策但不进入四门聚合。首项matched普通/成本实际通过，Base功效不足，不能模板化写四门全失败。实际订单、行业篮子/主导切换、形成状态、目标差异日、event_blocks_v2、有效成交和独立功效分别核验。','', '01在28个真实重算形成日目标同S_T相对RC最大残差4.6074e-14。546日持有统计含518非重算日，不是求解失败。28/28三情景T+1/T+2执行后收盘实仓同S_T审计均对齐；原review保持字节，见[ERC实施补注](candidates/AER248-01/erc-implementation-addendum.md)和[原件](candidates/AER248-01/erc-implementation-audit.json)。现金/统一缩放本身在相对RC抵消，整手及相对份额/价格漂移才改变RC。','', '02/03原70TEN/30行业在首正风险封顶后TEN仅8070.80/10132.13元，低于11504.493元一手，零账户资本失败保留、不增N。父收益前审读v3后只将两项及fixed改90TEN/10行业、top2各5%/fixed六行业各1/60，新provider独立SHA冻结，其他定义不变。04/05原资本全部通过，保持30/70与虚拟floor=.9peak/乘数3/初始CN=.3/永久peak理论上界.30。文书h仅标题与v3正文fixed比例冲突另有目标后、正式trial/账户前关联补充，原件不覆盖，不重算已通过目标或账户。','', '公共约束为maxgross1及完整44列63Cov预测方差不高于当日真实Base，真实波动/回撤及原科学门保持。Base609日gross全1，取消旧私有gross<=BaseG断言没有新增资本。各角色独立向下risk-cap，不按全期实现收益风险事后匹配权重。固定t0+20k日历/pending机制在共同fallback时保留raw名单，后续相位不漂移。05虚拟状态消费上一uncappedraw和真实收益，t0不再消费当日；它不是实际账户NAV或10%回撤保证。','', '来源真实中央44ETF；留存报价42，与收益交集36，28全窗预核是历史子集而非资产许可。九个直接输入均609日observed/eligible，单源第63日9/29，与实际全44共同ready首日9/30分列。源是留存T收盘ETF总收益/报价/成交额，不称基金净流入、CPI、真实carry、实体利润、首发PIT或精确开盘深度。相关机制原storage search及精确原文SHA均保存。两旧SQL文件SHA未有NAS对象的失败保留，SQL内容响应恢复不是NAS旧原文件字节恢复。','', '代表A196-02 admitted历史诊断是同ActualDailyETF/50000交易模型的七步交付验证，身份单列；它不是本轮部署Base，也不计78正式角色路径。bootstrap中的旧代表标注模板残留另有scope补注，不把历史措辞当本轮曾误标。工程原失败/草案/曝光和FutureWarning日志全部保留。公共未改版本28passed/1skipped复用，私有6项必要数值/状态边界测试通过，每次扫描/py_compile成功才执行，pytest唯一basetemp，未新增依赖。','', '原生各bundle异目录逐member SHA/manifest/609日权益账回读；所有支持来源/旧失败/目标/计划/报告/QA另NAS异目录回读。活跃session/计时/support或close日志不提前当作不可变引用；结束后独立12文件快照回读。计时缺口：task前指南/环境未知不倒填，waiting span在方向反馈到达后到freeze关闭之间包含几分钟provider/plan准备，不宣称全是纯等待；经济阶段真实记录且没有重开已结案时钟。','', '隔离branch codex/aer-ten-20261002-04，worktree D:/git/quant-research-aer-ten-20261002-04；只提交本轮tools/reports。ART/NAS为大数据、原账与完整日志。完成中央completed、无lease/pending后停止写入交父，不合并/搬迁/清理，不启动下一轮。']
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
 for sub in (ART/'candidates').iterdir():paths += [p for p in sub.rglob('*') if p.is_file() and 'evaluation' not in p.relative_to(sub).parts]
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
  for n in ('source-audit.json','history-readback.json','history-supplement-v2.json','history-supplement-v3.json','selected-source-audit-v2.json'):collect(read_json(ART/n))
  for d in definitions():
   f=ART/'candidates'/d['item_id'];collect(read_json(f/'registered-plan.json'));collect(read_json(f/'providers-final.json'))
  staged=[l.store.stage_object(Path(x['path']),x['sha256']) for x in deps.values()];l.store.register_objects(staged);l.store.resolve_many(x['sha256'] for x in deps.values());write_json(REPORT/'receipts/support-archive.json',{'bundle':bundle,'restore':restored,'files':len(mapping),'dependencies_verified':list(deps.values()),'excluded_current_active_streams':sorted(active),'all_old_failed_logs_retained':True});print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(mapping),'dependencies':len(deps)}))
def close():
 l=MySQLResearchLedger(LANE,workspace=ROOT);p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];s=l.status()['state'];assert not s['lease'] and not pending(s);active={'session.json','timing.jsonl','timing-links.jsonl','final-close.started.json','final-close.stdout.txt','final-close.stderr.txt'};refs=[ref(x) for x in REPORT.rglob('*') if x.is_file()]+[ref(x) for x in own_files()]+[ref(x) for x in ART.iterdir() if x.is_file() and x.name not in active]+[ref(ART/'candidates'/d['item_id']/'evaluation-receipt.json') for d in definitions()];refs=list({(x['path'],x['sha256']):x for x in refs}.values());metadata={x.relative_to(ROOT).as_posix():{'status':'historical','purpose':'AER248第4/10轮曝光研究：'+x.name,'retention_reason':'保留计划/来源/完整账/复盘/错误/科学资格边界'} for x in REPORT.rglob('*.md')};receipt=session.close_session(l,evidence_refs=refs,conclusion=f"AER248第4/10轮五个不同经济候选全三情景和全部有账尝试100%正式复盘，N/M/R={p['N']}/{p['M']}/{p['R']} ready={p['ready']}；原风险/科学门/PIT/容量/未来确认保持，原02/03首正TEN整手零账户失败保留，收益前v3修订仍同候选不增N。原生与支持NAS逐SHA异目录回读及私有QA完成，0lease/0pending，不部署。仅交父验收合main保全，不开启下一轮。",document_metadata=metadata);write_json(REPORT/'receipts/closeout.json',receipt);s=l.status()['state'];assert not s['lease'] and not pending(s);write_json(REPORT/'receipts/final-central-status.json',{'lease':s['lease'],'pending_trials':pending(s),'task':RUN,'closed':True,'final_clock':receipt.get('final_clock')});print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))
if __name__=='__main__':{'summary':summary,'readback':readback,'support':support,'close':close}[sys.argv[1]]()