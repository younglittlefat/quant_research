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
   jp=rp/('current-judgment-addendum.json' if (rp/'current-judgment-addendum.json').exists() else 'current-judgment.json')
   rows.append({'item_id':d['item_id'],'name':d['name'],'judgment':read_json(jp),'review_ref':ref(rp/'review.md'),'addendum_ref':ref(rp/'economic-addendum.md') if (rp/'economic-addendum.md').exists() else None,'bundle':read_json(f/'evaluation-receipt.json')['bundle'],'accounts':{k:{z:a[z] for z in ('account_id','manifest_sha256','reused','cache_origin')} for k,a in acc.items()},'metrics':v['roles'],'comparisons':v['comparisons'],'scientific_gates':r['gates'],'full_candidate_replay_allowed':r['full_candidate_replay_allowed'],'complete':r['descriptive_comparison_complete']})
  matrix={'run_id':RUN,'round_number':252,'batch_round':'8/10','comparisons':len(rows),'formal_role_paths':sum(len(x['accounts']) for x in rows),'formal_unique_account_ids':len(ids),'actual_new_role_paths':new,'actual_reused_role_paths':reused,'rows':rows};write_json(REPORT/'receipts/economic-matrix.json',matrix);write_json(REPORT/'acceptance-progress.json',progress)
  lines=['# 自适应ETF AER252：第8/10轮交付','',f"五项不同经济问题完成三情景，N/M/R={progress['N']}/{progress['M']}/{progress['R']}，ready={progress['ready']}，六项复盘率{progress['economic_review_rate']}。正式{matrix['formal_role_paths']}角色路径、{len(ids)}唯一ID，实际new/reused={new}/{reused}。另一个A196-02七步历史代表诊断单列，不计候选或部署Base。",'', '609个已曝光官方会话2021-07-01—2023-12-29；50000元空仓、100份整手、最低5元、真实每日Base及其500小额/2000反转/最近3真实成交日冷却政策。普通5bpsT+1、成本20bpsT+1（3比例佣金或最低5元加17滑点）、延迟5bpsT+2。44列共同63Cov风险上限仅向下缩放，不按全期实现收益调配控制。收益及波动为年化百分数，回撤为负百分数，差为pp。','', '|候选|情景|收益|波动|回撤|对Base差|对直接matched差|对TEN差|','|---|---|---:|---:|---:|---:|---:|---:|']
  for row in rows:
   for scenario in ('normal','cost','delay'):
    z=row['metrics']['information:'+scenario]['metrics'];g=row['comparisons'];lines.append(f"|{row['item_id']}|{scenario}|{z['annual_return']*100:.3f}%|{z['annual_volatility']*100:.3f}%|{z['max_drawdown']*100:.3f}%|{g['deployed:'+scenario]['annual_return_gap']*100:+.3f}|{g['matched:'+scenario]['annual_return_gap']*100:+.3f}|{g['ten:'+scenario]['annual_return_gap']*100:+.3f}|")
  for row in rows:
   entry='candidates/'+row['item_id']+'/';lines+=['',row['item_id']+' '+row['name']+'：'+row['judgment']['decision']+' 见[正式六项复盘]('+entry+'review.md)'+('、[数值判断附注]('+entry+'economic-addendum.md)' if row['addendum_ref'] else '')+'、[机制原账审计]('+entry+'mechanism-audit.json)、[零仓分母]('+entry+'zero-holding-summary.json)。']
  lines += ['', '收益前父完整审读五个不同问题、精确历史原文和源时点/单位证据，v1保留并纠正成v2后冻结；01完整正式原账和复盘经父实读后才继续02—05。01只平均最近20官方日中正DOM预算的内部归一构成，当日总DOM预算仍跟Base；risk cap会同时缩非DOM和总仓，不能名称推换手或节费。压缩原父完整609×44数值目标一致/maxgap0，但ready不同，不冒称完整provider等价。126形成回退=起始63(2021-07-01—2021-09-29)+中途63(2022-09-02—2022-12-07)，阳性构成1..20只限当前d_t>0，零DOM预算可样本0而非缺源。', '', '02两指数共同21底层日期后全部正finite，PB/PE变化只是代数组成比，未证明聚合分母严格可比/真实ROE/剔除全部价格和成分效应；PE、PB单组成和强固定大小盘同时控制。03实际沪深合计(不含北交所)rqye/总余额金额构成，融券分子与融资分母可共同驱动；净融资流直接父与事前动态融券分子控制分开；short_only三景高于本候选，是控制而非静态TEN或新候选，本构成实现未胜更简单分子信号。03对Base普通/成本改善、T2变差；TEN因9中途形成fallback为3.119/2.181/3.941%，必须用本项账，不能跨项搬用2.912/2.437/3.248。普通information/short_only在2021片段及2022净收益逐值相同(-3.86282432%/-0.32677149%)，2023为8.11572024%/15.15883525%；分子控制优势集中在已曝光2023，普通全cohort4.159%不能当跨阶段稳健证据。不能叫外生制度冲击。04相邻首发月PMI改善/恶化与水平同载体比较，原45日陈旧上限重新审计，医疗512170/399989并非全部医药，也不以名称认定防御。04月变化三景胜固定各半及两单腿、却三景输同载体PMI水平，组合择时的相对固定价值不支持改用月差优于水平。可能滞后价格及利润周期只是动机假设，企业利润同步未检验，原review“旧PMI水平与利润不同步”不可当已证事实；pmi_initial来源名不认证整体首发PIT。27次月采用、12真实主导切换、matched8目标/6有效和3.584%/3.645%功效分母不同。05同沪深300双载体共同20底层日，raw_volume保canonical手数，乘100股与total_share万份乘10000股统一，单位源传递及609日VWAP近似价格一致性有限验证；这是净载体配置问题，固定bps账户不能验证未建模滑点下降。05完整609×44目标matched==CN、size_only==BROAD（相同parquet SHA、maxgap0），组成控制在本窗等价单腿，未验证动态双腿；候选537ready形成日CN473/BROAD64、真实两腿新买/持有和1次主导切换有实施。matched3目标/1有效/65活动，功效虽100%仍事件门失败，对volume普通/成本负而T2小正，三景均多费。', '', '已完整恢复并读27历史原件及额外AER240-02原plan。A196-03倒数PE毛-1912.06、省费947.13、净-964.93；A196-06净融资流毛-1753.46、多费290.64，不能建立在虚构正毛教训。AER249-02为-log(当前PE/252已知中位数)、10/90，非20斜率；AER251-01对Base普通-0.625pp、成本+0.736pp、T2-0.251pp的真实反例保留。AER245-04原现金静态仅plan/零账户/零trial/零comparison预筛，04R才为行业价量金额完成试验。历史查询成功原件复用，错误不存在review的失败原日志保留，未伪造旧review或重复5个查询。', '', 'required=[]逐角色按可选组经济逻辑声明；固定腿按holding，动态候选组源ready真实新买、持有和实际主导切换按收益前规则核。活动日/源日/采用日/目标事件/有效成交/功效不同分母。原四活动/差异/功效只deployed/matched普通/成本；return_gap是最大单日绝对差门。额外控制economic-gates按既有收益/Sharpe/风险阈值作描述性映射，未增公共评价器硬门。T2原未算额外功效，成本和T2结合压力未补造；原PIT/首发版本、精确开盘容量、部署历史等价性与独立未来确认缺口保留，本期全部是历史开发。', '', '44收益/42报价/36合同交集/28旧全窗预核不同分母；ActualDailyETF合并Base报价，trade_date显式索引不产生1970。Base609日gross全1，DOM预算零不等空现金。来源最新底层日/发布日各自age10与原发布缓冲保留，PMI45重审实际609；股份同20日源579日是来源能力而非独立干预数。每个fresh分数与实际采用状态分开，未采用当天估计不能解释旧raw目标。', '', '首账前7项边界通过，公共28passed/1skipped基线只代表公共经济代码未改。首项报告层analysis对01误访问别kind pb_only，映射QA不足以替代实际分支访问；原analysis/7测试/QA及失败SHA保留。最小报告修复新独立五kind实际分支5passed，唯一新basetemp，无任何账户重算或冻结provider/控制更改。py_compile/control扫描和失败清单见QA；FutureWarning原stderr保留。代码/源/原账/复盘与QA均NAS异目录按原SHA核，support计数按本run实际manifest/path-map，同名artifact_bundle.json原SHA排除后单独恢复。', '', '原生filled_shares>0只买、<0只卖、!=0全部成交；正目标零仓与无正目标分母分开。形成回退不重置账，实际carry/初始退出仍会有费用和净贡献，即使新规则段收盘持仓为0。所有原source/冻结字节/失败和追加附注按SHA保留；完整原生回读，活日志写完才快照。计时span实际结束关闭，准备不冒充纯等待，未知不倒填，结案后不重开研究时钟。仅本run reports/tools scoped提交，交父验收合main和D盘保全，不merge/搬迁/删除/开第9轮。', '', '证据导航：[收益前冻结计划](plan.md)、[实际角色矩阵](receipts/economic-matrix.json)、[账户NAS完整回读](receipts/account-readback.json)、[源代码依赖和支持归档](receipts/support-archive.json)、[质量失败原件](receipts/final-quality-and-failure-inventory.json)、[结案时钟](receipts/closeout.json)、[结案后回读](receipts/final-receipts-readback.json)、[归档计数](receipts/archive-completion.json)。']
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
 for sub in ('restored-originals','history-originals','representative'):paths += [p for p in (ART/sub).rglob('*') if p.is_file()]
 for sub in ART.iterdir():
  if sub.is_dir() and (sub.name.startswith('compile-') or sub.name.startswith('pytest-') or sub.name.startswith('qa-')):paths += [p for p in sub.rglob('*') if p.is_file()]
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
  for n in ('source-audit.json','source-restoration.json','history-readback-v2.json','history-turnover-v3.json','precise-source-audit-v2.json','unit-identity-audit-v3.json','source-v4-and-direction-corrections.json','current-source-bindings.json','frozen-designs.json','analysis-repair-input.json'):collect(read_json(ART/n))
  for qa in (REPORT/'receipts').glob('qa-*.json'):collect(read_json(qa))
  collect(read_json(REPORT/'receipts/analysis-repair-qa.json'))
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
 l=MySQLResearchLedger(LANE,workspace=ROOT);p=session.task_progress(l);assert p['N']>=5 and p['M']==p['R'] and p['ready'];s=l.status()['state'];assert not s['lease'] and not pending(s);assert read_json(REPORT/'receipts/support-archive.json')['all_support_member_sha_verified'];active={'session.json','timing.jsonl','timing-links.jsonl','final-close.started.json','final-close.command.json','final-close.stdout.txt','final-close.stderr.txt'};refs=[ref(x) for x in REPORT.rglob('*') if x.is_file()]+[ref(x) for x in own_files()]+[ref(x) for x in ART.iterdir() if x.is_file() and x.name not in active]+[ref(ART/'candidates'/d['item_id']/'evaluation-receipt.json') for d in definitions()];refs=list({(x['path'],x['sha256']):x for x in refs}.values());metadata={x.relative_to(ROOT).as_posix():{'status':'historical','purpose':'AER252第8/10轮曝光研究：'+x.name,'retention_reason':'保留冻结来源、原账、失败、复盘与资格边界'} for x in REPORT.rglob('*.md')};receipt=session.close_session(l,evidence_refs=refs,conclusion=f"AER252第8/10轮五个不同经济候选全部同cohort三情景、原账100%正式六项复盘，N/M/R={p['N']}/{p['M']}/{p['R']} ready={p['ready']}；原50000/风险/活动/功效/Sharpe/压力/PIT/容量/未来确认保持，不部署。代码/源/所有原账/失败/正式review NAS异目录原SHA核验，0lease/0pending；仅交父验收合main保全，不开第9轮。",document_metadata=metadata);write_json(REPORT/'receipts/closeout.json',receipt);s=l.status()['state'];assert not s['lease'] and not pending(s);write_json(REPORT/'receipts/final-central-status.json',{'lease':s['lease'],'pending_trials':pending(s),'task':RUN,'closed':True,'final_clock':receipt.get('final_clock')});print(json.dumps({k:receipt.get(k) for k in ('run_id','publication_revision','archive','final_clock')},ensure_ascii=False))
if __name__=='__main__':{'summary':summary,'readback':readback,'support':support,'close':close}[sys.argv[1]]()
