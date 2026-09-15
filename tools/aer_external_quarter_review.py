"""Source157 NAS, original-cell, ledger and Git verification; no new trial."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import argparse, ast, json, re, subprocess
from aer_external_quarter_source import ROOT, OUT as SOURCE, PREP, TRIAL, OLD_DIRECTION, DIRECTION, PARENT, BEFORE, CODE, CAP, SECONDS, QUARTERS, ledger, git
from aer_external_quarter_inspect import strip, norm, number, BOP_REL, IIP_REL
from aer_external_income_review import xml_sheets
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash

AUDIT=ROOT/'artifacts/aer-external-quarter-review-v1'
POST=ROOT/'artifacts/aer-external-quarter-post-v1'
REPORT='reports/aer-external-quarter-review.json'
PROJECT=['tools/aer_external_quarter_source.py','tools/aer_external_quarter_inspect.py','tools/aer_external_quarter_review.py',
    'docs/adaptive-etf-external-quarter-source.md','reports/aer-external-quarter-source.json','reports/aer-external-quarter-review.md',
    'docs/agent-handoff.md','docs/development-plan.md']

def audit():
    s=CentralStore(); l=ledger(); before=l.status(); state=before['state']; old=read_json(PREP/'lane-before.json')['state']
    r=read_json(ROOT/'reports/aer-external-quarter-source.json'); pf=read_json(PREP/'preflight.json'); h=l.handoff(compact=True)
    assert before['sha256']==r['handoff']['ledger_sha256'] and git('rev-parse','HEAD')==PARENT and not AUDIT.exists()
    assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214
    t=state['trials'][TRIAL]; assert t['status']=='completed' and len(t['attempts'])==1 and t['outcome']['finding']==r['result'] and t['outcome']['evidence_refs'][0]==r['evidence_ref']
    assert len(state['trials'])==len(old['trials'])+1
    for k,v in old['trials'].items(): assert state['trials'][k]==v
    directions=deepcopy(old['directions']); directions[OLD_DIRECTION]['status']='prior_mandate'
    assert {k:v for k,v in state['directions'].items() if k!=DIRECTION}==directions and state['directions'][DIRECTION]['reopening']['evidence_refs']
    assert state['directions'][DIRECTION]['mechanism']==old['directions'][OLD_DIRECTION]['mechanism']
    for k in ['rounds','last_round','confirmations','external_trials','legacy_decisions','history_complete','history_note']: assert state[k]==old[k]
    assert state['versions'][:-1]==old['versions'] and state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    m0=l.mandate(old); m1=l.mandate(state); same=deepcopy(m1)
    for k in ['budget','plan_allocation','requirements_ref']: same[k]=m0[k]
    assert same==m0 and m1['plan_allocation']=={'engineering':134,'research':23}
    for k,delta in {'trials':1,'attempts':1,'seconds':1800,'data_calls':90,'storage_bytes':CAP}.items(): assert m1['budget'][k]-m0['budget'][k]==delta
    assert state['used']['trials']-old['used']['trials']==state['used']['attempts']-old['used']['attempts']==1
    assert r['usage']==t['attempts'][0]['settled_usage'] and r['usage']['seconds']<=SECONDS and r['usage']['storage_bytes']<=CAP
    for k in ['seconds','data_calls','storage_bytes']: assert abs(state['used'][k]-old['used'][k]-r['usage'][k])<1e-6
    AUDIT.mkdir(); write_json(AUDIT/'lane-before.json',before); verified={}; refs=[]
    def check(path,obj):
        assert file_hash(path)==obj['sha256']
        if 'byte_size' in obj: assert path.stat().st_size==obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes()==path.read_bytes(); verified[obj['sha256']]=path.stat().st_size
        refs.append(obj['sha256'])
    for folder in [SOURCE,PREP]:
        for name,obj in read_json(s.resolve(file_hash(folder/'artifact_bundle.json')))['files'].items(): check(folder/name,obj)
    for n in CODE: assert file_hash(ROOT/n)==pf['code_refs'][n]['sha256']
    for n,digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/n)==digest
    for n in ['aer_external_quarter_inspect.py','aer_fed_balance_inspect.py','aer_external_income_review.py']: assert file_hash(ROOT/'tools'/n)==file_hash(SOURCE/'analysis-code'/n)
    manifests={k:read_json(s.resolve(obj['sha256']))['files'] for k,obj in pf['source_refs'].items()}; proofs=read_json(SOURCE/'input-proofs.json')['references']
    assert len(proofs)==209
    for p in proofs:
        assert manifests[p['source']][p['member']]==p['ref']; check(SOURCE/p['destination'],p['ref'])
    for i in range(2):
        search=read_json(PREP/f'search-{i}.json'); assert search['continuous']['ledger_sha256']==BEFORE and not search['legacy']['results_truncated']
        assert len(search['legacy']['external_scan']['skipped_documents'])==10
        for hit in search['continuous']['matches']: assert old['trials'][hit['trial_id']]['plan_hash']==hit['plan_hash']
    calls=read_json(SOURCE/'network-calls.json')['calls']; assert len(calls)==43 and len({c['url'] for c in calls})==43
    for c in calls:
        assert c['status']==200 and c['url']==c['final_url'] and c['url'] not in pf['previous_successful_SAFE_urls']
        check(Path(c['body_ref']['path']),c['body_ref']); check(Path(c['headers_ref']['path']),c['headers_ref'])
        selection=read_json(s.resolve(c['selection_ref']['sha256'])); assert any(v['url']==c['url'] and v['parent']==c['parent'] for v in selection['requests'])
        parent=next((v for v in calls if v['url']==c['parent']),None)
        path=SOURCE/parent['html_projection'] if parent else SOURCE/next(v for v in pf['parent_projections'] if v['url']==c['parent'])['projection']
        assert c['url'] in {v['url'] for v in read_json(path)['links']}
    assert sum(c['byte_size'] for c in calls)==6647378
    summary=read_json(SOURCE/'inspection.json'); articles=read_json(SOURCE/'original-articles.json'); tables=read_json(SOURCE/'original-tables.json'); byid={v['id']:v for v in tables}
    assert len(articles)==42 and len(tables)==57
    numeric=0; allcells=0
    for a in articles:
        page=(SOURCE/f"raw/{a['index']:03}/decoded.html").read_text(encoding='utf-8')
        assert a['release_time']==re.search(r'var\s+RELEASETIME\s*=\s*"([^"]+)"',page)[1]
        assert a['PubDate']==re.search(r'<meta name="PubDate" content="([^"]+)"',page)[1]==a['release_time'][:10]==a['url_date']
        assert a['historical_available_at'] is None and not a['first_vintage_certified'] and not a['investment_income_rows']
        rawtables=re.findall(r'<table\b[^>]*>.*?</table>',page,re.I|re.S)
        assert len(rawtables)==len(a['table_ids'])
        for tid,raw in zip(a['table_ids'],rawtables):
            table=byid[tid]; rawrows=re.findall(r'<tr\b[^>]*>(.*?)</tr>',raw,re.I|re.S)
            cells=[[strip(c) for c in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',row,re.I|re.S)] for row in rawrows]
            assert table['headers']==[norm(c) for c in cells[0]]; allcells+=len(cells[0])
            for row,rawrow in zip(table['rows'],cells[1:]):
                assert norm(row['label'])==norm(rawrow[0]) and row['row_number']==int(norm(rawrow[1])); allcells+=len(rawrow)
                for currency,value in zip(table['currencies'],rawrow[2:]):
                    assert Decimal(row['values'][currency]['value'])==number(value); numeric+=1
            assert len(cells)==len(table['rows'])+1 and table['quarter']==a['quarter']
    assert numeric==6420 and allcells==11664
    for kind in ['bop','iip']: assert sorted(a['quarter'] for a in articles if a['kind']==kind)==QUARTERS
    accounting=read_json(SOURCE/'original-accounting.json'); assert len(accounting)==2616
    for c in accounting:
        table=byid[c['table_id']]; terms=[table['rows'][rn-1]['values'][c['currency']] for rn in [c['target']]+c['parts']]
        residual=Decimal(terms[0]['value'])-sum((Decimal(v['value'])*sign for v,sign in zip(terms[1:],c['signs'])),Decimal(0))
        bound=sum((Decimal(v['half_unit']) for v in terms),Decimal(0)); assert residual==Decimal(c['residual']) and bound==Decimal(c['rounding_bound']) and c['passed']==(abs(residual)<=bound)
    assert all(c['passed'] for c in accounting) and sum(Decimal(c['residual'])!=0 for c in accounting)==758
    ytd=read_json(SOURCE/'original-quarter-ytd-comparison.json'); assert len(ytd)==1800 and sum(not c['passed'] for c in ytd)==436
    quarterly={t['quarter']:t for t in tables if t['kind']=='bop' and not t['cumulative']}
    for c in ytd:
        q=c['quarter']; terms=[quarterly[f'{q[:4]}Q{i}']['rows'][c['row']-1]['values'][c['currency']] for i in range(1,int(q[-1])+1)]
        assert sum((Decimal(v['value']) for v in terms),Decimal(0))==Decimal(c['original_quarter_sum'])
        assert c['passed']==(abs(Decimal(c['residual']))<=Decimal(c['rounding_bound']))
    current=read_json(SOURCE/'current-version-comparison.json'); assert len(current)==861
    books={'bop':xml_sheets(SOURCE/'inputs/source156/raw/004/response.body'),'iip':xml_sheets(SOURCE/'inputs/source156/raw/005/response.body')}
    for c in current:
        sheet=books[c['kind']][({'CNY':'季度BOP（人民币）','USD':'季度BOP（美元）','SDR':'季度BOP（SDR）'}[c['currency']]) if c['kind']=='bop' else f'季度IIP({"美元" if c["currency"]=="USD" else "SDR"})']
        assert c['current_raw']==sheet[c['current_cell']]['raw']
        source=byid[c['table_id']]['rows'][c['original_row']-1]['values'][c['currency']]; assert source['value']==c['original']
        assert norm(c['original_label'])==norm(c['current_label'])
        delta=Decimal(c['current_raw'])-Decimal(c['original']); assert delta==Decimal(c['residual_current_minus_original'])
        assert c['within_rounding']==(abs(delta)<=Decimal(c['original_rounding_bound']))
    assert {kind:sum(c['kind']==kind and not c['within_rounding'] for c in current) for kind in ['bop','iip']}=={'bop':171,'iip':510}
    recovery=read_json(SOURCE/'inspection-recovery/json-roundtrip-failure.json')
    assert file_hash(SOURCE/'inspection-recovery/inspect-before-json-normalization.py')==recovery['driver_sha256']
    assert file_hash(SOURCE/'inspection-plan.json')==file_hash(SOURCE/'inspection-recovery/inspection-plan-v1.json')==recovery['plan_sha256']
    plan=read_json(SOURCE/'inspection-plan-v2.json'); assert plan['driver_sha256']==file_hash(ROOT/'tools/aer_external_quarter_inspect.py')
    assert plan['account_relations']==json.loads(json.dumps({'bop':BOP_REL,'iip':IIP_REL}))
    for name in PROJECT:
        raw=(ROOT/name).read_bytes(); text=raw.decode('utf-8-sig'); assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'): ast.parse(text)
        dest=AUDIT/'project'/name; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(raw)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    proof={'source_ref':r['evidence_ref'],'preparation_ref':r['preparation_ref'],'member_refs_verified':len(refs),'unique_objects':len(verified),'verified_bytes':sum(verified.values()),
        'restored_members':209,'original_articles':42,'original_tables':57,'original_numeric_cells_verified':numeric,'original_text_cells_verified':allcells,
        'account_checks':2616,'account_outside_rounding':0,'nonzero_account_residuals_preserved':758,'ytd_differences_preserved':436,'current_version_differences_preserved':681,
        'all_previous_trials_preserved':True,'one_budget_revision_one_attempt':True,'science_exposure_confirmations_preserved':True,'json_roundtrip_failure_retained':True,
        'full_Base_prepared':False,'first_vintage_certified':False,'source_ready_for_new_design':False,'new_accounts':0,
        'temporary_cleanup':'No temporary/test directory created. All raw, decoder, failed-plan and review records are formal NAS evidence.'}
    write_json(AUDIT/'readback.json',proof); bundle=s.freeze_tree(AUDIT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items(): check(AUDIT/name,obj)
    assert l.status()==before
    l.reflect({'trial_id':TRIAL,'observed':'NAS readback confirms 42 quarterly originals, 57 tables, 6420 numeric cells and 11664 text cells. All 2616 identities remain within rounding; 436 original YTD and 681 current-version differences retained.',
        'explanation':r['result']['explanation'],'memory_application':r['result']['memory_application'],'failure_boundary':r['result']['failure_boundary'],
        'next_action':r['result']['next_action'],'learning_refs':[bundle]})
    after=l.status(); a,b=deepcopy(before['state']),deepcopy(after['state'])
    for body in [a,b]: body['trials'][TRIAL].pop('reflection',None); body['trials'][TRIAL].pop('reflections',None)
    assert a==b
    final={'review_ref':bundle,'source_ref':r['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,final); obj=s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'readback':proof,'budget_remaining':final['handoff']['budget_remaining']},ensure_ascii=False),flush=True)

def post():
    s=CentralStore(); l=ledger(); r=read_json(ROOT/REPORT)
    assert l.status()['sha256']==r['ledger_sha256'] and git('rev-parse','HEAD^')==PARENT and not git('status','--porcelain')
    changed=git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines(); assert set(changed)==set(PROJECT+[REPORT])
    manifest=read_json(s.resolve(r['review_ref']['sha256']))['files']
    for name in PROJECT: assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    assert not POST.exists(); POST.mkdir(); obj=s.stage_object(ROOT/REPORT); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==r
    h=l.handoff(compact=True); assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214 and not h['deployment_allowed']
    proof={'git_head':git('rev-parse','HEAD'),'git_parent':PARENT,'changed_files':changed,'ledger_sha256':r['ledger_sha256'],'report_ref':obj,'project_hashes_match':True,'git_clean':True,'handoff':h}
    write_json(POST/'post-commit.json',proof); bundle=s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256']))==proof
    print(json.dumps({'git_head':proof['git_head'],'post_ref':bundle,'ledger_sha256':r['ledger_sha256']}))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['audit','post']); {'audit':audit,'post':post}[p.parse_args().action]()
