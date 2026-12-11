from common import *
import json,subprocess
l=MySQLResearchLedger(LANE,workspace=ROOT);rows=[]
with session.session_scope(l) as timer,timer.stage('latest_related_history_readback'):
 for i,q in enumerate(('variance','cushion'),1):
  dst=ART/('latest-history-%02d.json'%i);r=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane',LANE,'--query',q,'--out',str(dst)],capture_output=True);(ART/('latest-history-%02d.stdout'%i)).write_bytes(r.stdout);(ART/('latest-history-%02d.stderr'%i)).write_bytes(r.stderr);assert r.returncode==0,r.stderr.decode('utf8','replace');body=read_json(dst);rows.append({'query':q,'original_response_ref':ref(dst),'legacy_coverage':body['legacy']['coverage'],'legacy_truncated':body['legacy']['results_truncated'],'response_sections':list(body)})
 write_json(REPORT/'receipts/latest-related-history.json',{'searches':rows,'reviewed_exact_history_refs':[ref(ART/n) for n in ('history-readback.json','history-supplement-v2.json','history-supplement-v3.json')],'current_review_refs':[ref(REPORT/'candidates'/d['item_id']/'review.md') for d in read_json(ART/'registration-definitions.json')['definitions']],'judgment':'已按原历史角色/资格及本轮真实对照核对；既有残差、成交、风险预算、波动/保险家族均按variant处理。当前全部科学门及未认证PIT/未来确认保持，不照旧next_action扩大新工作。bounded search不证明全历史新颖性。'});print(json.dumps({'latest_searches':rows},ensure_ascii=False))
