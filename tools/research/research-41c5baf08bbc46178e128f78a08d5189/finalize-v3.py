from common import *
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
   rows.append({'item_id':d['item_id'],'name':d['name'],'judgment':read_json(rp/('current-judgment-precision-v2.json' if (rp/'current-judgment-precision-v2.json').exists() else 'current-judgment.json')),'review_ref':ref(rp/'review.md'),'bundle':read_json(f/'evaluation-receipt.json')['bundle'],'accounts':{k:{z:a[z] for z in ('account_id','manifest_sha256','reused','cache_origin')} for k,a in acc.items()},'metrics':v['roles'],'comparisons':v['comparisons'],'scientific_gates':r['gates'],'full_candidate_replay_allowed':r['full_candidate_replay_allowed'],'complete':r['descriptive_comparison_complete']})
  matrix={'run_id':RUN,'round_number':249,'batch_round':'5/10','comparisons':len(rows),'formal_role_paths':sum(len(x['accounts']) for x in rows),'formal_unique_account_ids':len(ids),'actual_new_role_paths':new,'actual_reused_role_paths':reused,'rows':rows};write_json(REPORT/'receipts/economic-matrix.json',matrix);write_json(REPORT/'acceptance-progress.json',progress)
  lines=['# 自适应ETF AER249：第5/10轮交付','',f"五项实质不同经济候选已完成同cohort三情景比较；{matrix['formal_role_paths']}角色路径、{len(ids)}唯一账户ID，运行回执实际new/reused={new}/{reused}。中央N/M/R={progress['N']}/{progress['M']}/{progress['R']}，ready={progress['ready']}，有账六项复盘率{progress['economic_review_rate']}。每日部署替代资格见原result，未将描述性结果升级为替代批准。",'', '同2021-07-01—2023-12-29的609官方会话，50000元空仓、100份整手、最低5元；普通5bps/T+1、成本20bps/T+1、延迟5bps/T+2。候选及必要控制保持44列总收益63Cov风险封顶/maxgross1，风险配权无全期实现收益匹配。以下年化收益与波动为百分数、回撤为负百分数；609日已曝光。','', '|候选|情景|收益|波动|回撤|对Base收益差pp|对最近控制差pp|对TEN差pp|','|---|---|---:|---:|---:|---:|---:|---:|']
  for row in rows:
   for s in ('normal','cost','delay'):
    z=row['metrics']['information:'+s]['metrics'];g=row['comparisons'];lines.append(f"|{row['item_id']}|{s}|{z['annual_return']*100:.3f}%|{z['annual_volatility']*100:.3f}%|{z['max_drawdown']*100:.3f}%|{g['deployed:'+s]['annual_return_gap']*100:+.3f}|{g['matched:'+s]['annual_return_gap']*100:+.3f}|{g['ten:'+s]['annual_return_gap']*100:+.3f}|")
  for row in rows:lines+=['',row['item_id']+' '+row['name']+'：'+row['judgment']['decision']+' 见[正式六项复盘](candidates/'+row['item_id']+'/review.md)。']
  for row in rows:
   if 'precision_ref' in row['judgment']:lines+=['','['+row['item_id']+' 实账精度附注](candidates/'+row['item_id']+'/precision-addendum-v2.md)：原review/analysis/SHA保留，精度附注已绑定中央reflection。']
  lines += ['', '收益前1+4安排由父读v1/v2后通过：初始ERC raw权重固定、同指数历史PE基准、同指数NAV所属日相对载体、美国实际利率黄金机会成本、ETF同20区间双端点FX代理。所有已知家族variant，旧A19610正确同日NAV且普通+0.96pp/正毛主动，未误说修正旧错；无检索全集新颖性声称。冻结最终正式plan修正6直接ETF并集，报价/合同层级仍44收益与合同、42报价、36交集、28全窗预核，非资产许可。','', '来源available_at与底层日期分列：FX7日、valuation/treasury10日、shares20有效同日配对/10日，FX旧端点不能用后来发布覆写；实际利率可负和零、差分pp；PE252含最新但全部当时已知；NAV配同底层日原价。供应商留存修订版无法证明首发PIT、精确开盘深度或部署历史等价性。原来源清点、精确旧复盘SHA、当前合同与来源metadata全部保留。','', '原资格普通收益差1pp、Sharpe差0.1、风险增量0、12目标/有效干预、42活动、1pp80%功效保持。当前原native四门为Base/matched普通与成本；T+2没有另算原有效事件/功效，合并20bps/T+2净差严格>0仍为未执行的后续原要求。额外强控制不造全三景均+1pp门。须先满足development/活动/功效，才有资格走正式下一阶段，再满足完整压力/PIT/容量/未来预先252新日确认，等待不能补前置资格。','', '首正资本通过不等于完整路径全部实施。动态组只计非fallback形成新买；静态提前holding，旧ERC父保持new_trade。实际整手用openNAV/rawprice复算，原政策最近3个实际成交日期反向小单冷却。无序篮子、主导变化、内部状态、源发布状态、目标事件及有效成交/功效分别核。所有来源/原账与原nativev2两段摘要、必要控制全表见各项review和mechanism-audit/zero-holding-summary。','', '工程：首账前kind/role映射、扫描编译和6关键边界通过；第7项覆盖receipt字典公共hash与目标数值同一。初次引号编译失败及原源码保留；02盲probe字典哈希失败无账户，provider-v2仅将审计字段稳定JSON编码，01原provider/已通过目标未重算。6测试旧SHA追加后由精确不变前缀恢复且NAS异目录回读，恢复时点如实记录。FutureWarning保留，未安装依赖，公共未改28passed/1skipped基线复用。','', '代表七步是A196-02 admitted历史诊断同原交易模型/50000，非部署Base且不算正式角色路径。base-audit残句Earlier chat label来自旧模板，本轮无误标签证据，独立附注澄清。零账探针/修复/控制/情景不凑N，所有有账attempt100%正式复盘。','', '归档核验的实际member/source/pathmap数分列于receipts，不提前声称完成；同名artifact_bundle.json被freeze_tree排除的原SHA另单独NAS恢复，活日志排除、中央结案后独立快照。原task前准备未知不倒填，反馈后实现准备不计纯等待；未建立纯等待span。所有Git/写操作绑定新worktree，提交限本轮reports/tools，不合并/搬迁/清理，不开下一轮，交父后停止写入。']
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
 l=MySQLResearchLedger(LANE,workspace=ROOT);dest=ART/'support-archive';assert not dest.exists();active={'session.json','timing.jsonl','timing-links.jsonl','support.started.json','support.command.json','support.stdout.txt','support.stderr.txt'}
 paths=own_files()+[p for p in REPORT.rglob('*') if p.is_file()]+[p for p in ART.iterdir() if p.is_file() and p.name not in active]
 for sub in ('restored-originals','representative'):paths += [p for p in (ART/sub).rglob('*') if p.is_file()]
 for sub in ART.iterdir():
  if sub.is_dir() and (sub.name.startswith('compile-') or sub.name.startswith('pytest-')):paths += [p for p in sub.rglob('*') if p.is_file()]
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
  for n in ('source-audit.json','history-readback.json','legacy-history-readback.json','selected-source-capability-v2.json'):collect(read_json(ART/n))
  for d in definitions():
   f=ART/'candidates'/d['item_id'];collect(read_json(f/'registered-plan.json'));collect(read_json(f/'providers-final.json'));collect(read_json(f/'evaluation/accounts.json'))
  verified=[]
  for i,r in enumerate(deps.values()):
   p=Path(r['path']);method='originalcurrentbytes'
   if not p.is_file() or file_hash(p)!=r['sha256']:p=Path(l.store.resolve(r['sha256']));method='NASoriginalSHA'
   obj=l.store.stage_object(p,r['sha256']);l.store.register_objects([obj]);out=ART/'independent-readback/source-dependencies'/str(i)/p.name;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(l.store.resolve(r['sha256']),out);assert file_hash(out)==r['sha256'];verified.append({'original_ref':r,'readback_ref':ref(out),'source_method':method})
  write_json(REPORT/'receipts/support-archive.json',{'bundle':bundle,'restore':restored,'support_source_file_count':len(mapping),'path_map_count':len(mapping),'actual_manifest_member_count':len(members),'excluded_same_name_manifest_count':len(excluded),'separately_verified_excluded_manifests':excluded,'dependencies_verified':verified,'excluded_current_active_streams':sorted(active),'all_support_member_sha_verified':True,'all_failed_originals_retained':True});print(json.dumps({'bundle_sha256':bundle['sha256'],'sources':len(mapping),'pathmap':len(mapping),'members':len(members),'excluded_manifests':len(excluded),'dependencies':len(verified)}))

def close():
 l=MySQLResearchLedger(LANE,workspace=ROOT);p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];s=l.status()['state'];assert not s['lease'] and not pending(s);assert read_json(REPORT/'receipts/support-archive.json')['all_support_member_sha_verified'];active={'session.json','timing.jsonl','timing-links.jsonl','final-close.started.json','final-close.command.json','final-close.stdout.txt','final-close.stderr.txt'};refs=[ref(x) for x in REPORT.rglob('*') if x.is_file()]+[ref(x) for x in own_files()]+[ref(x) for x in ART.iterdir() if x.is_file() and x.name not in active]+[ref(ART/'candidates'/d['item_id']/'evaluation-receipt.json') for d in definitions()];refs=list({(x['path'],x['sha256']):x for x in refs}.values());metadata={x.relative_to(ROOT).as_posix():{'status':'historical','purpose':'AER249第5/10轮曝光研究：'+x.name,'retention_reason':'保留冻结来源、原账、失败、复盘与资格边界'} for x in REPORT.rglob('*.md')};receipt=session.close_session(l,evidence_refs=refs,conclusion=f"AER249第5/10轮五个不同经济候选全部同cohort三情景、原账100%正式六项复盘，N/M/R={p['N']}/{p['M']}/{p['R']} ready={p['ready']}；原50000/风险/活动/功效/Sharpe/压力/PIT/容量/未来确认保持，不部署。代码/源/所有原账/失败/正式review NAS异目录原SHA核验，0lease/0pending；仅交父验收合main保全，不开下一轮。",document_metadata=metadata);write_json(REPORT/'receipts/closeout.json',receipt);s=l.status()['state'];assert not s['lease'] and not pending(s);write_json(REPORT/'receipts/final-central-status.json',{'lease':s['lease'],'pending_trials':pending(s),'task':RUN,'closed':True,'final_clock':receipt.get('final_clock')});print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))
if __name__=='__main__':{'summary':summary,'readback':readback,'support':support,'close':close}[sys.argv[1]]()
