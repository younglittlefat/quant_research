from common import *
import shutil,json

# 此操作在closeout/logger均结束后运行，只补存结案运行日志，不新开经济研究。
l=MySQLResearchLedger(LANE,workspace=ROOT)
body,path,revision=session.load_session(l)
assert body['status']=='completed'
names=['final-close.started.json','final-close.command.json','final-close.stdout.txt','final-close.stderr.txt','close-ref-diagnostic.started.json','close-ref-diagnostic.command.json','close-ref-diagnostic.stdout.txt','close-ref-diagnostic.stderr.txt','closeout-retry-01.started.json','closeout-retry-01.command.json','closeout-retry-01.stdout.txt','closeout-retry-01.stderr.txt','timing-links.jsonl','timing.jsonl','session.json']
for prefix in ('final-close','close-ref-diagnostic','closeout-retry-01'):
    value=read_json(ART/(prefix+'.command.json'))
    assert 'end' in value
assert read_json(ART/'closeout-retry-01.command.json')['exit_code']==0
root=ART/'completed-close-logs';assert not root.exists();root.mkdir()
refs=[]
for name in names:
    source=ART/name
    if source.is_file():
        dest=root/name;shutil.copyfile(source,dest);refs.append({'source':str(source),'snapshot_ref':ref(dest)})
write_json(root/'snapshot-map.json',refs)
bundle=l.store.freeze_tree(root);dest=ART/'independent-readback/completed-close-logs';restored=l.store.restore_tree(bundle['sha256'],dest);members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(dest/n)==x['sha256'] for n,x in members.items())
write_json(REPORT/'receipts/completed-close-log-readback.json',{'run_id':RUN,'task_status':'completed','bundle':bundle,'restore':restored,'files':len(members),'snapshots':refs,'all_member_sha_verified':True,'scope':'结案结束日志及闭合时钟/当时timing-links不可变快照；新NAS操作可能继续追加操作日志，不改闭合研究时钟、旧冻结SHA、账户或经济结论'})
print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(members),'task_status':'completed'}))