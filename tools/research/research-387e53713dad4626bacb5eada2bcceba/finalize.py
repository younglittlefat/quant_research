from common import *
import sys,json,shutil
from quant_research.adapters.storage import RunStore,Snapshot

def definitions():return read_json(ART/'active-designs.json')['definitions']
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
  matrix={'run_id':RUN,'round_number':250,'batch_round':'6/10','comparisons':len(rows),'formal_role_paths':sum(len(x['accounts']) for x in rows),'formal_unique_account_ids':len(ids),'actual_new_role_paths':new,'actual_reused_role_paths':reused,'rows':rows};write_json(REPORT/'receipts/economic-matrix.json',matrix);write_json(REPORT/'acceptance-progress.json',progress)
  lines=['# 自适应ETF AER250：第6/10轮交付','',f"五项不同经济问题完成三情景。N/M/R={progress['N']}/{progress['M']}/{progress['R']}，ready={progress['ready']}，六项复盘率{progress['economic_review_rate']}；正式{matrix['formal_role_paths']}角色路径、{len(ids)}唯一ID，回执实际new/reused={new}/{reused}。代表A196-02诊断单列，不是部署Base或第六候选。",'', '609官方会话2021-07-01—2023-12-29已曝光；50000空仓/100份整手/最低5元，普通5bps T+1、成本20bps T+1、延迟5bps T+2。完整44Cov63/原Base风险/maxgross1、真实合并报价/原权限和政策保持。收益波动为年化百分数，回撤为负百分数，差为pp。','', '|候选|情景|收益|波动|回撤|对Base差|对主matched差|对TEN差|','|---|---|---:|---:|---:|---:|---:|---:|']
  for row in rows:
   for scenario in ('normal','cost','delay'):
    z=row['metrics']['information:'+scenario]['metrics'];g=row['comparisons'];lines.append(f"|{row['item_id']}|{scenario}|{z['annual_return']*100:.3f}%|{z['annual_volatility']*100:.3f}%|{z['max_drawdown']*100:.3f}%|{g['deployed:'+scenario]['annual_return_gap']*100:+.3f}|{g['matched:'+scenario]['annual_return_gap']*100:+.3f}|{g['ten:'+scenario]['annual_return_gap']*100:+.3f}|")
  for i,row in enumerate(rows,1):
   item=row['item_id'];entry='candidates/'+item+'/'
   links='[原六项经济复盘]('+entry+'review.md)'
   if i==1:links+='、[完整经济精度附注v2]('+entry+'precision-addendum-v2.md)、[元数据窗口更正v3]('+entry+'metadata-window-addendum-v3.md)'
   else:links+='、[零仓分母与成交日期精度附注]('+entry+('zero-holding-precision-addendum-v2.md' if i==2 else 'zero-holding-precision-addendum-v3.md')+')'
   lines+=['',item+' '+row['name']+'：'+row['judgment']['decision']+' 见'+links+'。']
  lines += ['', '父收益前完整审读v1/v2及精确历史后，3已有机制改进+1独立行业问题+1灵活条件均值问题冻结。01保留元数据同身份守卫前u，仅连续外cap，主matched为每日threshold；midpoint是动态u去score，不是静态各半。预算实施只计B!=R且实际相对threshold目标有差形成日的原pair新买/延迟实持，不把TEN单腿日算预算干预。02原连续GMV首正gold20.57元/整手359.30元零账户失败，资本修订同一候选：在最终真实风险cap后一手可行集（含0）求真GMV，matched仅cross=0且同最终可行集；同分/退化回0，不强买、不增N。03 SHIBOR正差地产/非正银行只是可证伪符号代理；reverse/各半/单腿控制完整，不称净息差。04只去AER245-03残差估计，83ready/每日70/30/F20>0保留，主matched原provider同源目标精确重放。05逐T已知已发生行动各腿有效集，条件h对同集无条件h/总趋势；账户全天持有，不称捕捉日内利润。','', '原四资格门仅Base/matched普通与成本，12目标/有效、42活动、1pp80%功效、净收益+1pp/Sharpe+0.1/风险不增保持；额外控制只约束经济机会成本，不新增机器门。T+2有效/功效原未另算；合并20bps/T+2后续原要求未执行。无首发PIT/精确开盘容量/未来252新日认证，合法描述性研究不自动替代。','', '来源44收益/42 etf_quotes/36交集/28全窗预核是审计层级，ActualDailyETF另合并Base报价及8载体capacity proofs，不是许可限制。原来源审计按精确SHA复用，只新增必要字段/身份/时点核验；SHIBOR7天、known与底层日期分列。Base结构609日另切窗，gross每日1，未构造事后现金sweep。gap_source旧预核剔两腿全库存行动并集，547/min62/19/22仅能力预核；最终provider逐T每腿过滤，实际分母留存，条件样本不算事件。','', '04原父目标同源精确重放0差；info对其三景净差-0.024/-0.048/-1.085pp，普通仅省约8元、成本/T2费用反增，未证明删OLS节费。527 ready中info生产企业份额.3/.7为313/214日，matched382/145日，两者份额都切换61次；两腿无序篮子不变（0次）与实际主导持仓普通34/成本36/T2 36次是不同数量。Base有效13/12达门但1pp功效约1.95%；matched有效10、功效51.6/56.0%，四门全false。', '', '03在546个ready形成日中地产正目标506日、银行40日，28次计划更新仅4次真实选择变化；14原目标事件还包含风险缩放，不等14次SHIBOR择时。reverse普通0.907%/成本-1.196%虽高于Base，T2-1.388%仍低；相对bank仅+0.331/+0.253/-0.072pp且三景费用均高，保留为反向控制，不收益后转新候选或稳定信号。TEN新段-25.78元是退出净费用，不称新规则持仓利润。', '', '每项先完整复盘再下一账户，首项经父实际读后校准。动态新买/实持/无序篮子/主导变化、预算份额/源状态/目标事件/有效成交分别核；03/05实际轮换另核。首正整手不推全路径持仓；正目标零仓逐账按openNAV/raw_open/订单reason及最近3实际成交日期核。冻结元数据使用标量/稳定JSON，空选择合法。','', '首账前private映射/控制字符扫描/编译及3边界测试通过；初次float精确比较1失败2通过留原测试，另v2修正；资本投影3关键边界通过。01原全表equals因item_id标签/formation审计schema差异失败，另v2明确经济列比较成功；metadata名单原误读2026，v3限定窗口且82主计数不变。原02失败lot文件在修probe复用名后，从原日志恢复精确同SHA并NAS异目录回读，完整恢复时点另记。原provider version1带participation在冻结前改为version2，旧源保留，无账户失败。原history.py层级KeyError/capability.py缺字段失败留存且v2另命名；02原lot失败无账不计N。FutureWarning留日志，公共经济合同/runtime不改，父main4ef3f061的28passed/1skipped基线复用，无环境安装。','', '01主matched threshold与真实Base在609×44目标逐元素0差，三景经济账排除角色item_id标签后完全相同；formation审计schema差异单列。因此本窗口每日threshold刷新没有产生可观察目标/账户差异，不把候选负结果归因于刷新。info对midpoint普通/成本负、T2正，三景费用全多；对Base普通省55.68元但181成交高于157且现金15.351%高于9.299%，不能概括少交易或纯节费。', '', '02黄金普通总零仓234=无正目标96+正目标零仓138（94冷却+18小额门+26整手归零）；成本275=96+179（132+20+27）；T2 231=96+135（98+17+20）。03—05 v3精度附注所引用固定50000/T-close一手可行域仅指02资本修订，03—05没有配置该可行投影；它们的附注只核既有零仓分母和完整成交日期。原附注字节与SHA保留，本段限定这句适用范围。', '', '02精度附注首次record_delivery与主batch同session写入竞争，publication head changed日志/已build原件保留；主串行经济比较结束后刷新head复用原review登记，账户不重建，最终reflection/delivery核指精确附注。零仓所有日与正目标子集明确分母；最近3实际成交日期按全native历史补核，旧按新信号期的日期字段另留。所有账户原件、源码/来源/失败/QA/计划/复盘按NAS异目录实际SHA核验。support source/member/pathmap各计实际，freeze_tree排除同名artifact_bundle.json原SHA单独回读；活日志排除，结案后快照独立归档，不重开时钟。完成与归档实际数见receipts，未知时长不倒填。仅本run reports/tools提交交父验收合main/D盘保全，不merge/搬迁/清理，不开第7轮。']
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
  for n in ('source-audit.json','history-readback-v2.json','precise-additional-history.json','selected-source-capability-v2.json','current-source-bindings.json','capital-repair-history.json'):collect(read_json(ART/n))
  for d in definitions():
   f=ART/'candidates'/d['item_id'];collect(read_json(f/'registered-plan.json'));collect(read_json(f/'providers-final.json'));collect(read_json(f/'evaluation/accounts.json'))
   if (f/'exact-original-parent-replay.json').exists():collect(read_json(f/'exact-original-parent-replay.json'))
   if (f/'base-gold-zero-source.json').exists():collect(read_json(f/'base-gold-zero-source.json'))
  verified=[]
  for i,r in enumerate(deps.values()):
   p=Path(r['path']);method='originalcurrentbytes'
   if not p.is_file() or file_hash(p)!=r['sha256']:p=Path(l.store.resolve(r['sha256']));method='NASoriginalSHA'
   obj=l.store.stage_object(p,r['sha256']);l.store.register_objects([obj]);out=ART/'independent-readback/source-dependencies'/str(i)/p.name;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(l.store.resolve(r['sha256']),out);assert file_hash(out)==r['sha256'];verified.append({'original_ref':r,'readback_ref':ref(out),'source_method':method})
  write_json(REPORT/'receipts/support-archive.json',{'bundle':bundle,'restore':restored,'support_source_file_count':len(mapping),'path_map_count':len(mapping),'actual_manifest_member_count':len(members),'excluded_same_name_manifest_count':len(excluded),'separately_verified_excluded_manifests':excluded,'dependencies_verified':verified,'excluded_current_active_streams':sorted(active),'all_support_member_sha_verified':True,'all_failed_originals_retained':True});print(json.dumps({'bundle_sha256':bundle['sha256'],'sources':len(mapping),'pathmap':len(mapping),'members':len(members),'excluded_manifests':len(excluded),'dependencies':len(verified)}))

def close():
 l=MySQLResearchLedger(LANE,workspace=ROOT);p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];s=l.status()['state'];assert not s['lease'] and not pending(s);assert read_json(REPORT/'receipts/support-archive.json')['all_support_member_sha_verified'];active={'session.json','timing.jsonl','timing-links.jsonl','final-close.started.json','final-close.command.json','final-close.stdout.txt','final-close.stderr.txt'};refs=[ref(x) for x in REPORT.rglob('*') if x.is_file()]+[ref(x) for x in own_files()]+[ref(x) for x in ART.iterdir() if x.is_file() and x.name not in active]+[ref(ART/'candidates'/d['item_id']/'evaluation-receipt.json') for d in definitions()];refs=list({(x['path'],x['sha256']):x for x in refs}.values());metadata={x.relative_to(ROOT).as_posix():{'status':'historical','purpose':'AER250第6/10轮曝光研究：'+x.name,'retention_reason':'保留冻结来源、原账、失败、复盘与资格边界'} for x in REPORT.rglob('*.md')};receipt=session.close_session(l,evidence_refs=refs,conclusion=f"AER250第6/10轮五个不同经济候选全部同cohort三情景、原账100%正式六项复盘，N/M/R={p['N']}/{p['M']}/{p['R']} ready={p['ready']}；原50000/风险/活动/功效/Sharpe/压力/PIT/容量/未来确认保持，不部署。代码/源/所有原账/失败/正式review NAS异目录原SHA核验，0lease/0pending；仅交父验收合main保全，不开下一轮。",document_metadata=metadata);write_json(REPORT/'receipts/closeout.json',receipt);s=l.status()['state'];assert not s['lease'] and not pending(s);write_json(REPORT/'receipts/final-central-status.json',{'lease':s['lease'],'pending_trials':pending(s),'task':RUN,'closed':True,'final_clock':receipt.get('final_clock')});print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))
if __name__=='__main__':{'summary':summary,'readback':readback,'support':support,'close':close}[sys.argv[1]]()
