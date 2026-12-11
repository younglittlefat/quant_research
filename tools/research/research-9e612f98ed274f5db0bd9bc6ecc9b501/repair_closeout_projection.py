"""Keep both historical refs unchanged; native strict CAS resolution of each SHA."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference,stage_session,load_session,task_logs
from quant_research.continuity.contracts import verify_ref
from quant_research.adapters.research_efficiency import summarize
import ast

code=Path(__file__).parent;l=ledger()
for path in code.glob('*.py'):
    ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))
span=stage_session(l,phase='closeout_reference_projection_repair')
write_json(REPORT/'receipts/closeout-reference-repair-stage.json',span)
folder=REPORT/'candidates/FIRE78-04';current=folder/'judgment.json'
old=folder/'judgment-before-interpretation-correction.json';versioned=folder/'judgment-v2-preserved.json'
old_sha='e5a19a5e35bb535b6571e35c96d785f1d05a1f7c0250cf751e44cd094d738d42'
new_sha='fbb15bca98906bbd29f777f8923180f81945c34fdd099ed2c8a2720dd681effa'
assert current.is_relative_to(ROOT) and versioned.is_relative_to(ROOT)
assert file_hash(old)==old_sha and file_hash(current)==new_sha and not versioned.exists()
refs=[{'path':str(current),'sha256':s}for s in (old_sha,new_sha)]
cas_before=[]
for ref in refs:
    source=old if ref['sha256']==old_sha else current
    obj=l.store.stage_object(source,ref['sha256']);l.store.register_objects([obj])
    raw=l.store.resolve(ref['sha256']);assert file_hash(raw)==ref['sha256']
    cas_before.append({'original_ref':ref,'NAS_actual_ref':reference(raw),'stage_object':obj})
assert any(r==refs[1] for r in read_json(OUT/'reviews/FIRE78-04/economic-review-v2.json')['evidence_refs'])
assert any(r==refs[0] for r in read_json(OUT/'reviews/FIRE78-04/economic-review.json')['evidence_refs'])
current.rename(versioned)
assert not current.exists() and file_hash(versioned)==new_sha
strict_after=[]
for ref in refs:
    raw=verify_ref(ref,ROOT);assert file_hash(raw)==ref['sha256']
    strict_after.append({'original_ref':ref,'native_verify_ref_actual':reference(raw)})

helper_refs=[]
for name,old_name in [('finalize.py','finalize-before-closeout-projection-repair.py'),('review.py','review-before-closeout-projection-repair.py'),('summary.py','summary-before-closeout-projection-repair.py')]:
    source=code/name;before=code/old_name;assert not before.exists();before.write_bytes(source.read_bytes())
    body=source.read_text(encoding='utf-8')
    if name=='finalize.py':
        needle="assert read_json(REPORT/'receipts/all-self-stages-ended.json')['all_known_self_stages_ended']"
        assert body.count(needle)==1
        body=body.replace(needle,"assert read_json(REPORT/'receipts'/('all-self-stages-ended-v2.json' if (REPORT/'receipts/all-self-stages-ended-v2.json').exists() else 'all-self-stages-ended.json'))['all_known_self_stages_ended']")
    elif name=='review.py':
        needle="n=read_json(folder/'judgment.json')";assert body.count(needle)==1
        body=body.replace(needle,"n=read_json(folder/('judgment-v2-preserved.json' if (folder/'judgment-v2-preserved.json').exists() else 'judgment.json'))")
    else:
        needle="jud=read_json(REPORT/'candidates'/item/'judgment.json')";assert body.count(needle)==1
        body=body.replace(needle,"jud=read_json(REPORT/'candidates'/item/('judgment-v2-preserved.json' if (REPORT/'candidates'/item/'judgment-v2-preserved.json').exists() else 'judgment.json'))")
    ast.parse(body,filename=str(source));source.write_text(body,encoding='utf-8')
    helper_refs.append({'before_ref':reference(before),'after_ref':reference(source)})
for path in code.glob('*.py'):
    ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))

failure_dir=Path(str(OUT)+'-delivery-stdout')
proof={'run_id':RUN,'scope':'Parent approved reversible local projection repair. Original public review/delivery bytes and registered paths/SHAs unchanged; no evidence removed or verify_ref bypass. Native resolve_evidence of absent local projection uses exact NAS hash. No accounts/source/formula/target change or replay.',
 'conflict_original_path':str(current),'conflict_local_path_now_absent':not current.exists(),
 'old_versioned_ref':reference(old),'corrected_versioned_ref':reference(versioned),
 'NAS_before':cas_before,'native_strict_after':strict_after,'helper_refs':helper_refs,
 'original_review_ref':reference(OUT/'reviews/FIRE78-04/economic-review.json'),
 'corrected_review_ref':reference(OUT/'reviews/FIRE78-04/economic-review-v2.json'),
 'diagnostic_ref':reference(OUT/'closeout-ref-diagnostic.json'),
 'first_failed_stdout_ref':reference(failure_dir/'native-closeout-20261003-084629-902.stdout.txt'),
 'first_failed_stderr_ref':reference(failure_dir/'native-closeout-20261003-084629-902.stderr.txt'),
 'diagnostic_first_failed_stderr_ref':reference(failure_dir/'closeout-ref-diagnosis-20261003-085053-885.stderr.txt'),
 'private_AST_count_after':len(list(code.glob('*.py'))),
 'review_re_registration_required':False,'reason':'Both original v1 and corrected v2 evidence hashes now pass the unchanged native strict verifier via their already archived exact NAS objects. Effective corrected human review remains review-v2.md.',
 'timing':'Repair span begins at actual current time only. Failed-closeout/diagnostic periods without explicit span remain uncovered, not backfilled.'}
write_json(REPORT/'receipts/closeout-projection-repair.json',proof)
with (REPORT/'process-deviations.md').open('a',encoding='utf-8') as f:
    f.write('\n首次native closeout失败于04判断文件历史同path双SHA：首版e5a19a5e…与更正fbb15bca…都登记于judgment.json，虽保留首版副本，却错误覆盖了已登记同名本地投影。不是progress期间变更投影。初版诊断误以为公共task_progress保留evidence_refs而KeyError，旧诊断helper与真实stderr保留。按父认可方案先逐SHA取NAS及版本原件核平，将当前更正保全至judgment-v2-preserved.json，同名本地路径为空；两不可变历史引用原path/SHA及public review/delivery字节保持，原生verify_ref分别按NAS原SHA读回并通过，不删任何必需证据、不放宽校验、不重跑账户。私有writer/summary后续选显式版本，原helper保全。修复阶段仅从实际当前时刻起钟，之前未覆盖时间不补填。完整映射与失败引用见receipts/closeout-projection-repair.json。\n')
ended=stage_session(l,span_id=span['span_id']);write_json(REPORT/'receipts/closeout-reference-repair-stage-ended.json',ended)
body,path,_=load_session(l);s=summarize(task_logs(body,path))
ids={'e6556f4f83384c34b3ae852b1e9d84e2','4357575205d0469cac8fe35ad821ce48'}
for path in (REPORT/'receipts').glob('*stage.json'):
    row=read_json(path)
    if 'span_id'in row:ids.add(row['span_id'])
finished={r['span_id']:r for r in s['attempts']if r.get('span_id')in ids}
open_ids={r['record'].get('span_id')for r in s['incomplete']if r['reason']=='unclosed_span'}
assert ids.issubset(finished) and not(ids&open_ids)
full=OUT/'own-stage-closure-v2-full.json';write_json(full,{'started_known_ids':sorted(ids),'ended':finished,'unclosed_all':s['incomplete'],'method':'Actual stages including closeout projection repair; prior closure snapshot preserved and no timing backfill.'})
write_json(REPORT/'receipts/all-self-stages-ended-v2.json',{'all_known_self_stages_ended':True,'known_started_count':len(ids),'finished_count':len(finished),'open_known_count':0,'detail_ref':reference(full),'prior_ref':reference(REPORT/'receipts/all-self-stages-ended.json')})
print('FIRE78 two historical refs verified from NAS; both registered review bytes unchanged; actual repair span ended',len(ids),flush=True)
