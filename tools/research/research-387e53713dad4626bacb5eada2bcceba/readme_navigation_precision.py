from common import *
import shutil,json
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('readme_navigation_precision_existing_reports'):
 p=REPORT/'README.md';old=ref(p);backup=ART/'README-before-navigation-precision.md';assert not backup.exists();shutil.copyfile(p,backup);assert file_hash(backup)==old['sha256']
 text=p.read_text(encoding='utf8');links=[]
 for i in range(1,6):
  item=f'AER250-{i:02d}';entry='candidates/'+item+'/';anchor='见[六项经济复盘]('+entry+'review.md)。';assert text.count(anchor)==1
  names=['review.md','precision-addendum-v2.md','metadata-window-addendum-v3.md'] if i==1 else ['review.md','zero-holding-precision-addendum-v2.md' if i==2 else 'zero-holding-precision-addendum-v3.md']
  labels=['原六项经济复盘','完整经济精度附注v2','元数据窗口更正v3'] if i==1 else ['原六项经济复盘','零仓分母与成交日期精度附注']
  for name in names:assert (REPORT/'candidates'/item/name).is_file()
  replacement='见'+'、'.join('['+label+']('+entry+name+')' for label,name in zip(labels,names))+'。';text=text.replace(anchor,replacement);links.append({'item_id':item,'refs':[ref(REPORT/'candidates'/item/name) for name in names]})
 p.write_text(text,encoding='utf8',newline='\n');folder=ART/'independent-readback/readme-navigation-precision';assert not folder.exists();folder.mkdir(parents=True);checked=[]
 for i,src in enumerate((backup,p,Path(__file__))):
  rr=ref(src);obj=l.store.stage_object(src,rr['sha256']);l.store.register_objects([obj]);out=folder/(str(i)+'-'+src.name);shutil.copyfile(l.store.resolve(rr['sha256']),out);assert file_hash(out)==rr['sha256'];checked.append({'original_ref':rr,'readback_ref':ref(out)})
 receipt=REPORT/'receipts/readme-navigation-precision.json';write_json(receipt,{'reason':'Parent requested final README candidate entries link original reviews and exact precision addenda. Source helper changed while old summary already loaded; preserve prior archived README SHA and explicitly archive current navigation without rebuilding accounts or economic reviews.','previous_readme_ref':old,'previous_readme_backup_ref':ref(backup),'current_readme_ref':ref(p),'independent_source_and_readme_readbacks':checked,'candidate_entries':links,'economic_accounts_rebuilt':0,'economic_reviews_reregistered':0,'prior_support_snapshot_preserved':read_json(REPORT/'receipts/support-archive.json')['bundle'],'current_readme_retention':'Independent original-SHA readback and current closeout evidence; prior support snapshot continues to contain original README bytes.'});obj=l.store.stage_object(receipt,file_hash(receipt));l.store.register_objects([obj]);out=folder/'readme-navigation-precision.json';shutil.copyfile(l.store.resolve(file_hash(receipt)),out);assert file_hash(out)==file_hash(receipt);print(json.dumps({'readme_ref':ref(p),'receipt_ref':ref(receipt),'entries':len(links),'accounts_rebuilt':0},ensure_ascii=False))