"""Audit the complete original scope, retained failures and single source154 charge."""
from copy import deepcopy
from pathlib import Path
from decimal import Decimal
import argparse
import ast
import json
import subprocess

from aer_safe_history_source import ROOT, OUT as SOURCE, PREP, TRIAL, OLD_DIRECTION, DIRECTION, PARENT, CODE, CAP, SECONDS, MONTHS, ledger, ref
from aer_safe_history_supplement import SUPP
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash

AUDIT=ROOT/'artifacts/aer-safe-history-review-v1'
POST=ROOT/'artifacts/aer-safe-history-post-v1'
REPORT='reports/aer-safe-history-review.json'
PROJECT=['tools/aer_safe_history_source.py','tools/aer_safe_history_supplement.py','tools/aer_safe_history_inspect.py',
         'tools/aer_safe_history_finalize.py','tools/aer_safe_history_review.py','docs/adaptive-etf-safe-history-source.md',
         'docs/agent-handoff.md','docs/development-plan.md','reports/aer-safe-history-source.json','reports/aer-safe-history-review.md']


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()


def audit():
    s=CentralStore();l=ledger();before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    pf=read_json(PREP/'preflight.json');r=read_json(ROOT/'reports/aer-safe-history-source.json');h=l.handoff(compact=True)
    assert before['sha256']==r['handoff']['ledger_sha256'] and git('rev-parse','HEAD')==PARENT and not AUDIT.exists()
    assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214
    t=state['trials'][TRIAL];assert t['status']=='completed' and len(t['attempts'])==1 and t['attempts'][0]['status']=='completed'
    assert t['direction_id']==DIRECTION and t['outcome']['finding']==r['result'] and t['outcome']['evidence_refs'][0]==r['evidence_ref']
    assert len(state['trials'])==len(old['trials'])+1
    for key,value in old['trials'].items():assert state['trials'][key]==value
    expected=deepcopy(old['directions']);expected[OLD_DIRECTION]['status']='prior_mandate'
    assert {k:v for k,v in state['directions'].items() if k!=DIRECTION}==expected
    nd=state['directions'][DIRECTION];assert nd['status']=='active' and nd['reopening']['evidence_refs'] and nd['mechanism']==old['directions'][OLD_DIRECTION]['mechanism']
    for key in ['rounds','last_round','confirmations','external_trials','legacy_decisions','history_complete','history_note']:assert state[key]==old[key]
    assert state['versions'][:-1]==old['versions'] and state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL
    m0=l.mandate(old);m1=l.mandate(state);restored=deepcopy(m1)
    for key in ['budget','plan_allocation','requirements_ref']:restored[key]=m0[key]
    assert restored==m0 and m1['plan_allocation']=={'engineering':131,'research':23}
    for key,value in {'trials':1,'attempts':1,'data_calls':90,'seconds':1200,'storage_bytes':0}.items():assert m1['budget'][key]-m0['budget'][key]==value
    assert state['used']['trials']-old['used']['trials']==state['used']['attempts']-old['used']['attempts']==1
    assert r['usage']==t['attempts'][0]['settled_usage'] and r['usage']['seconds']<=SECONDS and r['usage']['storage_bytes']<=CAP
    for key in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][key]-old['used'][key]-r['usage'][key])<1e-6
    AUDIT.mkdir();write_json(AUDIT/'lane-before.json',before);verified={};references=[]
    def check(path,obj):
        assert file_hash(path)==obj['sha256']
        if 'byte_size' in obj:assert path.stat().st_size==obj['byte_size']
        if obj['sha256'] not in verified:
            assert s.resolve(obj['sha256']).read_bytes()==path.read_bytes();verified[obj['sha256']]=path.stat().st_size
        references.append(obj['sha256'])
    for folder in [SOURCE,PREP,SUPP]:
        manifest=read_json(s.resolve(file_hash(folder/'artifact_bundle.json')))['files']
        for name,obj in manifest.items():check(folder/name,obj)
    old_manifest=read_json(s.resolve(pf['source153_ref']['sha256']))['files']
    for name,obj in pf['source153_selection'].items():assert old_manifest[name]==obj;check(SOURCE/'inputs/source153'/name,obj)
    for name in CODE:assert file_hash(ROOT/name)==pf['code_refs'][name]['sha256']
    for name,digest in pf['tracked_source_hashes'].items():assert file_hash(ROOT/name)==digest
    calls=read_json(SOURCE/'network-calls.json')['calls'];assert len(calls)==77 and len({c['url'] for c in calls})==77
    assert sum(c['kind']=='catalog' for c in calls)==25 and sum(c['kind']=='monthly' for c in calls)==52
    failures=[c for c in calls if c.get('status')!=200]
    assert len(failures)==1 and failures[0]['url']=='https://www.safe.gov.cn/safe/sjjd/index_24.html' and failures[0]['status']=='transport_failed'
    for c in calls:
        assert c.get('finished_at');check(Path(c['parent_ref']['path']),c['parent_ref'])
        assert c['url'] in {x['url'] for x in read_json(Path(c['parent_ref']['path']))['links']}
        if c.get('status')==200:
            assert c['url']==c['final_url']
            for key in ['body_ref','headers_ref']:check(Path(c[key]['path']),c[key])
    assert sum(c.get('byte_size',0) for c in calls)==2034675
    v1=read_json(SOURCE/'original-selection.json');v2=read_json(SOURCE/'original-selection-v2.json')
    assert len(v1['originals'])==46 and len(v2['originals'])==52 and not v2['missing_months'] and not v2['duplicate_month_URLs']
    for row in v1['originals']:assert row==next(x for x in v2['originals'] if x['month']==row['month'])
    for suffix in ['', '-v2']:
        obj=read_json(SOURCE/f'original-selection{suffix}-ref.json');check(SOURCE/f'original-selection{suffix}.json',obj)
    supplements=read_json(SUPP/'plan.json');assert supplements['original_plan_hash']==t['plan_hash'] and not supplements['preserved_limits']['new_budget_revision']
    assert file_hash(ROOT/'tools/aer_safe_history_supplement.py')==file_hash(SUPP/'supplement-driver.py')
    inventory=read_json(SOURCE/'full-monthly-inventory.json');articles=inventory['articles'];assert [a['month'] for a in articles]==MONTHS
    assert not inventory['acquisition_gaps'] and not inventory['field_gaps'] and len(articles)==67
    assert all(a['monthly_available_at'] is None and not a['first_vintage_certified'] for a in articles)
    panel=read_json(SOURCE/'common-field-inventory.json');assert len(panel['records'])==67 and sum(len(x['fields']) for x in panel['records'])==536
    assert all(x['available_at'] is None and not x['first_vintage_certified'] for x in panel['records'])
    for row,a in zip(panel['records'],articles):
        assert row['month']==a['month'] and row['reported_publication_time']==a['release_time_field']
        for value in row['fields'].values():assert value['original_span'] in a['body'] and value['original_ref']==a['original_ref']
    for a in articles:check(Path(a['original_ref']['path']),a['original_ref'])
    comparisons=read_json(SOURCE/'published-current-comparison.json');assert len(comparisons['checks'])==1160 and len(comparisons['differences'])==84
    for value in comparisons['checks']:
        total=sum(Decimal(str(c['field']['value'])) for c in value['current_cells']);difference=total-Decimal(value['printed_value'])
        assert total==Decimal(value['current_value']) and difference==Decimal(value['current_minus_published'])
        assert value['within_printed_rounding']==(abs(difference)<=Decimal(value['rounding_half_unit']))
    for name in ['aer_safe_history_inspect.py','aer_safe_history_finalize.py']:assert file_hash(ROOT/'tools'/name)==file_hash(SOURCE/name)
    for name in PROJECT:
        raw=(ROOT/name).read_bytes();text=raw.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):ast.parse(text)
        dest=AUDIT/'project'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    proof={'source_ref':r['evidence_ref'],'preparation_ref':r['preparation_ref'],'supplement_ref':ref(SUPP/'artifact_bundle.json'),
        'member_refs_verified':len(references),'unique_objects':len(verified),'verified_bytes':sum(verified.values()),
        'national_originals':67,'new_originals':52,'common_values':536,'printed_values_checked':1160,
        'source153_selected_members_verified':len(pf['source153_selection']),'single_failed_catalog_retained':True,
        'both_selections_and_routing_supplement_retained':True,'all_previous_trials_preserved':True,'one_budget_revision_and_attempt':True,
        'same_source_mechanism_explicitly_reopened':True,'all_science_exposure_confirmation_preserved':True,
        'complete_daily_input_qualified':False,'new_accounts':0,'temporary_cleanup':'No temporary/test directory created; all original, preparation and supplement material is formal NAS evidence.'}
    write_json(AUDIT/'readback.json',proof);bundle=s.freeze_tree(AUDIT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():check(AUDIT/name,obj)
    assert l.status()==before
    l.reflect({'trial_id':TRIAL,'observed':'Source154 audit verified the complete 67 national-original scope, 1160 printed values and 536 common totals; the failed catalog, both selections and all prior results/charges remain.',
        'explanation':r['result']['explanation'],'memory_application':r['result']['memory_application'],
        'failure_boundary':r['result']['failure_boundary'],'next_action':r['result']['next_action'],'learning_refs':[bundle,proof['supplement_ref']]})
    after=l.status();a,b=deepcopy(before['state']),deepcopy(after['state'])
    for body in [a,b]:body['trials'][TRIAL].pop('reflection',None);body['trials'][TRIAL].pop('reflections',None)
    assert a==b
    final={'review_ref':bundle,'source_ref':r['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    write_json(ROOT/REPORT,final);obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'review_ref':bundle,'ledger_sha256':after['sha256'],'readback':proof},ensure_ascii=False))


def post():
    s=CentralStore();l=ledger();r=read_json(ROOT/REPORT)
    assert l.status()['sha256']==r['ledger_sha256'] and not git('status','--porcelain') and git('rev-parse','HEAD^')==PARENT
    changed=git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines();assert set(changed)==set(PROJECT+[REPORT])
    manifest=read_json(s.resolve(r['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    assert not POST.exists();POST.mkdir();obj=s.stage_object(ROOT/REPORT);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==r
    h=l.handoff(compact=True);assert h['mode']=='waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round']==214
    proof={'git_head':git('rev-parse','HEAD'),'git_parent':PARENT,'changed_files':changed,'ledger_sha256':r['ledger_sha256'],
        'report_ref':obj,'git_clean':True,'project_hashes_match':True,'handoff':h}
    write_json(POST/'post-commit.json',proof);bundle=s.freeze_tree(POST)
    assert read_json(s.resolve(read_json(s.resolve(bundle['sha256']))['files']['post-commit.json']['sha256']))==proof
    print(json.dumps({'git_head':proof['git_head'],'post_ref':bundle,'ledger_sha256':r['ledger_sha256']}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','post']);{'audit':audit,'post':post}[p.parse_args().action]()
