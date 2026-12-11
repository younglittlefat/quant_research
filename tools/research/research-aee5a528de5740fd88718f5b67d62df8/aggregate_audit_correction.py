"""Append, never replace, the aggregate target index from frozen per-candidate evidence."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
original=REPORT/'receipts/actual-target-audit.json';rows=[];refs=[]
for d in read_json(ART/'active-designs.json')['definitions']:
 folder=ART/'candidates'/d['item_id'];path=folder/'target-probe.json';ref=session.reference(path)
 plan=read_json(folder/'registered-plan.json');assert ref in plan['data_refs']
 row=read_json(path);assert row['candidate_accounts']==0 and all(v['capital_feasibility']['passed'] for v in row['roles'].values())
 rows.append(row);refs.append({'item_id':d['item_id'],'target_probe_ref':ref,'registered_plan_ref':session.reference(folder/'registered-plan.json')})
assert len(rows)==5
out=REPORT/'receipts/actual-target-audit-complete.json';assert not out.exists()
write_json(out,{'rows':rows,'source_bindings':refs,'preserved_existing_aggregate':session.reference(original),'existing_aggregate_items':[v['item_id'] for v in read_json(original)['rows']],'lost_auxiliary_projection':'The intermediate aggregation of02-05 was overwritten before archiving by the extension script using the same aggregate path; its exact aggregate bytes are not recoverable and are not recreated or claimed restored. All per-candidate original JSON, receipt parquet, registered plan/data_refs remain intact and verified.','method':'New named aggregation reads original frozen per-candidate JSON only; no targets, signals, accounts or returns recomputed.','account_replays':0,'source_code_refs':[session.reference(CODE/'probe.py'),session.reference(CODE/'probe_remaining.py'),session.reference(CODE/'probe_extension.py')]})
(REPORT/'README-addendum.md').write_text('# AER224 收口补充：辅助目标汇总覆盖勘误\n\n原README及支持包已冻结，原字节不改。补充披露：probe_extension.py沿用了receipts/actual-target-audit.json路径，在收益前覆盖了02—05的中间聚合投影，现存文件只含06。中间聚合文件未单独归档，其原字节无法恢复，不能称为零错误或原件全部恢复。\n\n全部五个逐候选target-probe.json及其形成receipt、正式registered-plan中的SHA引用均完整，账户/复盘及N/M/R不受影响。[另名完整索引](receipts/actual-target-audit-complete.json)逐一校验这些已冻结来源后重新聚合，明确新产物身份，未重算目标、信号、收益或账户。当前只含06的辅助文件与两个写脚本继续保留为错误证据。\n\n其他已保留问题为01无目标差的收益前预筛、追加计划标题“五项”沿用、original_probe_ref字段实际指复核脚本，以及旧I38内联JSON最初被当NAS blob查找未命中。参见同目录title-clarification.md、probe-reference-clarification.md和pre-return-clarification.md。没有放宽任何科学门。\n',encoding='utf-8')
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('aggregate_projection_correction'):
 bundle=l.store.archive_evidence([session.reference(out),session.reference(REPORT/'README-addendum.md'),session.reference(Path(__file__))],ROOT)
 for p in [out,REPORT/'README-addendum.md',Path(__file__)]:assert file_hash(l.store.resolve(file_hash(p)))==file_hash(p)
 write_json(REPORT/'receipts/aggregate-correction-archive.json',{'receipt':bundle,'refs':[session.reference(out),session.reference(REPORT/'README-addendum.md'),session.reference(Path(__file__))],'all_source_hashes_verified':True,'zero_target_or_account_replays':True})
print(json.dumps({'complete_items':[v['item_id'] for v in rows],'old_aggregate_preserved':session.reference(original),'new_complete_ref':session.reference(out)},ensure_ascii=False))
