"""Retain the closed bootstrap original; replace only its report view with an index."""
from common import *
import json,shutil,py_compile
from datetime import datetime,timezone
source=Path(__file__);txt=source.read_text(encoding='utf8')
assert not [(i,ord(c)) for i,c in enumerate(txt) if ord(c)<32 and c not in '\n\r\t']
compile_dir=ART/'compile-postclose-report-retention';assert not compile_dir.exists();compile_dir.mkdir()
py_compile.compile(str(source),cfile=str(compile_dir/'post_close_report_retention.pyc'),doraise=True)
l=MySQLResearchLedger(LANE,workspace=ROOT);body,session_path,revision=session.load_session(l);assert body['status']=='completed'
cl=read_json(REPORT/'receipts/closeout.json');old_clock=cl['final_clock'];old_qa=ref(REPORT/'receipts/qa-final-compile.json')
src=REPORT/'receipts/bootstrap.json';saved=ART/'postclose-report-retention/bootstrap.original.json'
assert src.resolve().is_relative_to(ROOT.resolve()) and saved.resolve().is_relative_to(ART.resolve()) and not saved.exists()
original_ref=ref(src);original=read_json(src);assert 'handoff' in original and 'session' in original
assert file_hash(l.store.resolve(original_ref['sha256']))==original_ref['sha256']
saved.parent.mkdir(parents=True);shutil.move(str(src),str(saved));assert file_hash(saved)==original_ref['sha256']
pointer={'run_id':RUN,'round_number':254,'batch_round':'10/10','purpose':'Bootstrap阅读索引；完整中央状态原件保留于本session artifacts及NAS原SHA，不提交巨大状态快照。','start_commit':'470ba83cf226b07cdd92bb43a9f7545a9fa3f514','exact_predecessor_run':'research-2850aedcad2d402aae2c9a8010c9a75d','original_report_ref':original_ref,'retained_original_ref':ref(saved),'original_nas_uri':'bt-archive://quant_research/sha256/'+original_ref['sha256'][:2]+'/'+original_ref['sha256'][2:4]+'/'+original_ref['sha256'],'scope':'仅闭钟后的报告存储整理；原件字节与旧SHA保留，账户、经济复盘、result、completed身份和研究时钟未改。','retention_receipt':'post-close-report-retention.json'}
write_json(src,pointer)
qa=REPORT/'receipts/qa-postclose-report-retention.json';write_json(qa,{'utc':datetime.now(timezone.utc).isoformat(),'task_status':'completed','control_character_scan_passed':True,'py_compile_passed':True,'source_ref':ref(source),'compile_dir':str(compile_dir),'scope':'Only this new post-close documentation retention script; prior54-source QA receipt remains original bytes.','prior54_qa_original_ref':old_qa,'closed_final_clock_ref':old_clock})
readback=ART/'independent-readback/postclose-report-retention';assert not readback.exists();readback.mkdir(parents=True);rows=[]
for i,p in enumerate((saved,src,qa,source)):
 r=ref(p);obj=l.store.stage_object(p,r['sha256']);l.store.register_objects([obj]);out=readback/(str(i)+'-'+p.name);shutil.copyfile(l.store.resolve(r['sha256']),out);assert file_hash(out)==r['sha256'];rows.append({'original_ref':r,'independent_readback_ref':ref(out)})
clock_out=readback/'closed-final-clock.json';shutil.copyfile(l.store.resolve(old_clock['sha256']),clock_out);assert file_hash(clock_out)==old_clock['sha256']
assert ref(REPORT/'receipts/qa-final-compile.json')==old_qa and read_json(REPORT/'receipts/closeout.json')==cl
body2,_,_=session.load_session(l);assert body2['status']=='completed'
receipt=REPORT/'receipts/post-close-report-retention.json';assert not receipt.exists();write_json(receipt,{'run_id':RUN,'performed_at_utc':datetime.now(timezone.utc).isoformat(),'performed_after_research_completed':True,'task_status_before_after':['completed','completed'],'research_clock_reopened':False,'replace_before_path_and_sha':original_ref,'retained_exact_original_ref':ref(saved),'replace_after_path_and_sha':ref(src),'independent_readbacks':rows,'closed_final_clock_original_ref':old_clock,'closed_final_clock_independent_readback_ref':ref(clock_out),'final_timing_unchanged':cl['final_timing'],'prior54_source_qa_unchanged_ref':old_qa,'new_script_qa_ref':ref(qa),'scope':'Only huge bootstrap report moved as one file into own session artifacts and replaced with explicit original-SHA/NAS index; old frozen originals, all economic results/reviews/native accounts and completed clock unchanged. No directory/worktree moved, no output removed.'})
obj=l.store.stage_object(receipt,file_hash(receipt));l.store.register_objects([obj]);out=readback/'post-close-report-retention.json';shutil.copyfile(l.store.resolve(file_hash(receipt)),out);assert file_hash(out)==file_hash(receipt)
print(json.dumps({'receipt_ref':ref(receipt),'replaced_original_sha256':original_ref['sha256'],'pointer_ref':ref(src),'independent_files':len(rows)+2,'research_clock_reopened':False},ensure_ascii=False))
