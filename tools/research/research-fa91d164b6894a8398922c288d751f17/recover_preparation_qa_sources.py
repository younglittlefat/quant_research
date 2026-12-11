from common import *
import hashlib,json
qa=read_json(REPORT/'receipts/qa-archive-code-preparation.json');refs={Path(r['path']).name:r for r in qa['source_refs']};root=ART/'qa-source-exact-restoration';rows=[]
def recover(name,variants):
 target=refs[name]['sha256']
 for text in variants:
  for ending in ('\n','\r\n'):
   raw=text.replace('\r\n','\n').replace('\n',ending).encode('utf8')
   for z in (raw,raw.rstrip(b'\r\n'),raw.rstrip(b'\r\n')+ending.encode()):
    if hashlib.sha256(z).hexdigest()==target:
     out=root/('original-'+name);out.write_bytes(z);rows.append({'original_qa_source_ref':refs[name],'exact_sha_recovery_ref':ref(out),'method':'Reconstructed known report-only edits; accepted only exact original SHA, no economic code altered'});return
 raise AssertionError(('cannot recover exact QA source',name,target))
current=(root/'current-finalize.py').read_text(encoding='utf8');line=next(z for z in current.splitlines() if z.startswith("  (REPORT/'README.md')"));oldline="  (REPORT/'README.md').write_text('\\n'.join(lines)+'\\n',encoding='utf8',newline='\\n');print(json.dumps({k:matrix[k] for k in ('comparisons','formal_role_paths','formal_unique_account_ids','actual_new_role_paths','actual_reused_role_paths')}))";recover('finalize.py',[current.replace(line,oldline)])
current=(root/'current-build_finalize.py').read_text(encoding='utf8');line=next(z for z in current.splitlines() if z.startswith("  (REPORT/'README.md')"));oldline=oldline.replace('\\n','\\\\n');recover('build_finalize.py',[current.replace(line,oldline)])
current=(root/'current-economic_addenda.py').read_text(encoding='utf8');new="mechanism='加入PB组成未改善相对PE变化配置；相对PB单组成局部胜出不足以支持比值，本项三景均输事前固定各半、两单腿及TEN。'+component+' 这仅更新本共同21日组成变化定义，不声称历史曾否定所有估值家族。PB/PE不是真实ROE，聚合分母、成分和大小盘结构未被因果隔离。'";old="mechanism='这次判断把旧倒数PE失败边界细化为共同21日估值组成变化的净配置结果：'+component+' 两个组成控制已把可观察差异分开，但PB/PE不是真实ROE；聚合分母、成分和大小盘结构未被因果隔离。'";current=current.replace(new,old);begin=current.index('  pi=v[');end=current.index('  first=int(',begin);current=current[:begin]+"  statement=mechanism+' '+primary+' 强静态控制：'+exception+'。'+closing+' 最小重开：'+reopen\n"+current[end:];begin=current.index("  lines=['# '+d['item_id']");end=current.index('  final={**j',begin)
oldblock='''  lines=['# '+d['item_id']+' 数值判断附注','',statement,'','形成回退分母：'+'；'.join(z['start']+'—'+z['end']+' '+str(z['sessions'])+'会话' for z in blocks)+f'；源ready {payload["source_ready_formation_days"]}日、采用更新{payload["adoption_count"]}，两者均非独立干预数。','', '|情景|候选费用CNY|对直接父费用差|候选成交|对直接父成交差|候选现金|对直接父现金差pp|','|---|---:|---:|---:|---:|---:|---:|']
  for z in fees:lines.append(f"|{z['scenario']}|{z['candidate_fees_cny']:.2f}|{z['matched_fees_gap_cny']:+.2f}|{z['candidate_filled_orders']}|{z['matched_filled_order_gap']:+d}|{100*z['candidate_mean_cash_weight']:.3f}%|{z['matched_mean_cash_gap_pp']:+.3f}|")
  lines+=['','真实新信号买入、映射持仓及主导切换：']
  for key,z in groups.items():lines.append(key+'：'+json.dumps(z,ensure_ascii=False))
  lines+=['','原四门为Base/matched普通/成本的活动/差异/功效。全部额外控制的economic-gates只是既有收益/Sharpe/风险阈值描述映射，不是公共评价器新增硬门。净资产贡献已含费用；不得加回费用冒充零费反事实。完整收益、波动、回撤、双期暴露、净贡献与正目标零仓见原六项复盘/机制原账。', '', '原review和冻结源码保持，当前附注按新SHA绑定同一中央反思，未重算账户。']
  (rp/'economic-addendum.md').write_text('\\n'.join(lines)+'\\n',encoding='utf8',newline='\\n')
'''
current=current[:begin]+oldblock+current[end:];recover('economic_addenda.py',[current]);write_json(REPORT/'receipts/preparation-qa-source-preservation.json',{'old_preparation_qa_ref':ref(REPORT/'receipts/qa-archive-code-preparation.json'),'old_source_versions':rows,'current_versions':[ref(p) for p in root.glob('current-*.py')],'economic_code_unchanged':True,'all_reconstructions_matched_exact_original_sha':True});print(json.dumps({'exact_original_source_versions':len(rows)},ensure_ascii=False))