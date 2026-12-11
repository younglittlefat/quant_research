from common import *
import shutil,json
l=MySQLResearchLedger(LANE,workspace=ROOT);body,path,revision=session.load_session(l);assert body['status']=='completed';names=['timing-links.jsonl','timing.jsonl','session.json']
for prefix in ('support','final-close'):
 cmd=read_json(ART/(prefix+'.command.json'));assert 'end' in cmd and cmd['exit_code']==0
 names += [prefix+'.'+suffix for suffix in ('started.json','command.json','stdout.txt','stderr.txt')]
root=ART/'completed-close-logs';assert not root.exists();root.mkdir();refs=[]
for name in names:
 src=ART/name;dst=root/name;shutil.copyfile(src,dst);refs.append({'source':str(src),'snapshot_ref':ref(dst)})
write_json(root/'snapshot-map.json',refs);bundle=l.store.freeze_tree(root);dest=ART/'independent-readback/completed-close-logs';restored=l.store.restore_tree(bundle['sha256'],dest);members=read_json(l.store.resolve(bundle['sha256']))['files'];assert all(file_hash(dest/n)==a['sha256'] for n,a in members.items());receipt=REPORT/'receipts/completed-close-log-readback.json';write_json(receipt,{'run_id':RUN,'task_status':'completed','bundle':bundle,'restore':restored,'files':len(members),'snapshots':refs,'all_member_sha_verified':True,'scope':'Finished support/close command logs plus closed session/time exact snapshots. Subsequent archive operation logs may grow; closed research clock/old refs/accounts/conclusions preserved.'});objects=[l.store.stage_object(receipt,file_hash(receipt))];l.store.register_objects(objects);assert file_hash(l.store.resolve(file_hash(receipt)))==file_hash(receipt);print(json.dumps({'bundle_sha256':bundle['sha256'],'files':len(members),'task_status':'completed'}))