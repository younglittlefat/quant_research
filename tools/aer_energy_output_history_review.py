"""Independent source129 original-period, failure, field-scope and clock readback."""
from collections import Counter
from copy import deepcopy
from datetime import datetime,date
from decimal import Decimal
from html import unescape
from pathlib import Path
import argparse,calendar,csv,io,json,re,subprocess
from aer_energy_output_history import ROOT,OUT as SOURCE,PREP,DISC,SOURCE128,CODE,TRIAL,CAP,SECONDS,CURL,MAX_CALLS,ref,inspect,allowed,previous
from aer_influenza_period_originals_review import Readback
from aer_fed_balance_review import project_check
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError

OUT=ROOT/'artifacts/aer-energy-output-history-review-v1'
RECOVERY=ROOT/'artifacts/aer-energy-output-history-audit-recovery-v1'
PROJECT=['AGENTS.md','docs/agent-handoff.md','docs/development-plan.md','docs/adaptive-etf-energy-output-history.md',
 'tools/aer_energy_output_history.py','tools/aer_energy_output_history_review.py','reports/aer-energy-output-history.json','reports/aer-energy-output-history-review.md']


def audit():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);before=l.status();state=before['state'];old=read_json(PREP/'lane-before.json')['state']
    report=read_json(ROOT/'reports/aer-energy-output-history.json');trial=state['trials'][TRIAL];h=l.handoff(compact=True)
    assert report['handoff']['ledger_sha256']==before['sha256'] and trial['status']=='completed' and not OUT.exists()
    assert state['lease'] is None and not h['pending_trials'] and h['next_round']==211 and len(old['trials'])==128
    for k,v in old['trials'].items():assert state['trials'][k]==v
    for k,v in old['directions'].items():assert state['directions'][k]==v
    for k in ['confirmations','rounds','last_round','external_trials','legacy_decisions','history_complete','history_note']:assert state[k]==old[k]
    assert state['exposures'][:-1]==old['exposures'] and state['exposures'][-1]['trial_id']==TRIAL and state['versions'][:-1]==old['versions']
    prior=l.mandate(old);actual=l.mandate(state);restored=deepcopy(actual)
    for k in ['budget','plan_allocation','requirements_ref']:restored[k]=prior[k]
    assert restored==prior and actual['plan_allocation']=={'engineering':109,'research':20}
    delta={'trials':1,'attempts':1,'data_calls':66,'seconds':0,'storage_bytes':0}
    for k,v in delta.items():assert actual['budget'][k]-prior['budget'][k]==v
    for k in ['trials','attempts']:assert state['used'][k]-old['used'][k]==1
    for k in ['seconds','data_calls','storage_bytes']:assert abs(state['used'][k]-old['used'][k]-report['usage'][k])<1e-6
    assert len(trial['attempts'])==1
    rb=Readback(s);bundles=[]
    for root in [SOURCE,PREP,DISC,RECOVERY]:
        manifest=rb.manifest(root)
        for name,obj in manifest.items():rb.verify(root/name,obj)
        bundles.append({'bundle':ref(root/'artifact_bundle.json'),'members':len(manifest)})
    fm=rb.manifest(SOURCE);assert ref(SOURCE/'artifact_bundle.json')['sha256']==report['evidence_ref']['sha256']==trial['outcome']['evidence_refs'][0]['sha256']
    def frozen(name):return read_json(SOURCE/name)
    pf=frozen('provenance/preparation/preflight.json');contract=trial['source_contract'];inventory=contract['inventory']
    for root,prefix in [(PREP,'provenance/preparation/'),(DISC,'provenance/discovery/')]:
        for name,obj in rb.manifest(root).items():assert fm[prefix+name]['sha256']==obj['sha256']
    assert ref(DISC/'artifact_bundle.json')['sha256']==pf['discovery_ref']['sha256']==report['discovery_ref']['sha256']
    assert frozen('provenance/discovery/inventory.json')==inventory==pf['inventory'] and frozen('provenance/discovery/lane-before.json')['state']==old
    dependency=rb.member(ROOT/'artifacts/aer-influenza-period-originals-review-v1','project/tools/aer_influenza_period_originals_review.py');assert file_hash(dependency)==file_hash(ROOT/'tools/aer_influenza_period_originals_review.py')
    oldmanifest=rb.manifest(SOURCE128);assert oldmanifest==pf['source128_manifest'] and ref(SOURCE128/'artifact_bundle.json')['sha256']==pf['source128_ref']['sha256']==inventory['source128_ref']['sha256']
    pf128=read_json(rb.member(SOURCE128,'provenance/preparation/preflight.json'));assert pf128==pf['source128_preflight']
    audit128=read_json(s.resolve(pf['source128_audit_ref']['sha256']))['files'];proof128=read_json(s.resolve(audit128['readback.json']['sha256']));assert proof128['source_metrics']['numeric_readings_total']==80 and proof128['new_accounts']==0
    market=read_json(s.resolve(pf128['market_ref']['sha256']));assert market==pf128['market']==pf['market'] and pf['no_new_market_prepare_or_accounts']
    assert market['carriers']==44 and market['formation_dates']==1222 and market['base_target_cells_equal']==market['component_mask_cells_equal']==53768
    assert market['snapshot_identity']=='07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb' and market['source_preflight']['execution_inputs_ready']
    assert len(market['permission_receipts'])==9 and all(x['points']<=8000 and x['status']=='verified' for x in market['permission_receipts'])
    history=ROOT/'artifacts/aer-history-v46';assert ref(history/'artifact_bundle.json')['sha256']==pf['history_ref']['sha256']==pf128['history_ref']['sha256'];rb.manifest(history)
    assert trial['memory_application']==old['trials'][previous.TRIAL]['memory_application']
    expected=[f'{y}-{m:02}' for y in range(2020,2027) for m in range(2,13) if '2020-05'<=f'{y}-{m:02}'<='2026-06']
    assert len(expected)==68 and [r['period'] for r in inventory['expected_periods']]==expected
    assert len([p for p in expected if p.endswith('-02')])==6 and len([p for p in expected if p<'2021-05'])==11
    assert inventory['formation_window']=={'start':'2021-07-01','end':'2026-07-16'}==trial['window'] and len(expected)-11==57
    capture=frozen('capture.json');period_review=frozen('original-period-inventory.json');clock=frozen('clock-locations.json');fields=frozen('field-locations.json');failures=frozen('transport-failures.json')
    assert capture['complete'] and capture['calls']==MAX_CALLS==66 and len(capture['sources'])==len(inventory['sources'])==69
    assert len(capture['NAS_copied_members'])==15 and len({r['url'] for r in inventory['sources']})==69
    byperiod=Counter(x['period'] for x in capture['sources']);assert byperiod['2025-11']==2 and all(n==1 for p,n in byperiod.items() if p!='2025-11')
    clocks={r['source_url']:r for r in clock['records']};locations={r['url']:r for r in fields['records']};failuremap={r['url']:r for r in failures['records']};counts=Counter();good=[]
    assert len(clocks)==len(locations)==67 and len(failuremap)==2
    assert failures['original_capture_not_overwritten'] and failures['no_retries_performed'] and not fields['numeric_qualification'] and clock['no_daily_asof_projection_or_first_vintage_qualification']
    for expected_source,row in zip(inventory['sources'],capture['sources']):
        assert all(row[k]==expected_source[k] for k in ['period','title','url','period_role']) and allowed(row['url'])
        assert row['request_performed']==(expected_source['source128'] is None);counts['requests']+=row['request_performed'];counts['reused']+=not row['request_performed']
        directory=Path(row['headers_ref']['path']).parent;assert directory.parent==SOURCE/'raw';metrics=read_json(directory/'curl-stdout.json')
        assert file_hash(directory/'headers.txt')==row['headers_ref']['sha256'] and metrics['url_effective']==row['url'] and metrics['num_redirects']==0 and metrics['ssl_verify_result']==0
        if not row['request_performed']:
            oldrow=expected_source['source128'];assert row['source128_record']==oldrow and row['reused_NAS_original']
            members={n:v for n,v in oldmanifest.items() if Path(n).parent==Path(oldrow['file']).parent};assert len(members)==5
            for name,obj in members.items():
                original=rb.verify(SOURCE128/name,obj);assert original.read_bytes()==(directory/Path(name).name).read_bytes()
                assert {'source':ref(original),'copied_file':(directory/Path(name).name).relative_to(SOURCE).as_posix()} in capture['NAS_copied_members']
        if row['status']!='received':
            assert row['status']=='unavailable' and row['returncode']==28 and row['error_type']=='AssertionError' and row['error']==''
            assert metrics['exitcode']==28 and metrics['http_code']==0 and metrics['size_download']==0 and not (directory/'response.body').exists()
            assert 'Connection timed out' in metrics['errormsg'];f=failuremap[row['url']];assert f['source_capture_record']==row and f['curl_exitcode']==28 and f['HTTP_status']==0 and f['received_bytes']==0
            assert f['error']==metrics['errormsg'] and f['stderr']==(directory/'curl-stderr.txt').read_text(encoding='utf-8') and f['classification']=='connection_timeout_before_HTTP_response'
            assert f['curl_metrics_ref']==ref(directory/'curl-stdout.json');counts['failed']+=1;continue
        good.append(row);raw=(SOURCE/row['file']).read_bytes();counts['bodybytes']+=len(raw);assert file_hash(directory/'response.body')==row['sha256'] and len(raw)==row['bytes']
        assert metrics['exitcode']==row['returncode']==0 and metrics['http_code']==row['http_status']==200 and metrics['size_download']==len(raw)<=contract['response_bytes'] and row['normal_TLS_verification']
        headers=(directory/'headers.txt').read_text(encoding='latin-1');assert headers.startswith('HTTP/1.1 200')
        parsed=read_json(directory/'inspection.json');assert inspect(raw,row['url'])==parsed and row['inspection_ref']==ref(directory/'inspection.json')
        html=raw.decode('utf-8-sig');visible_html=re.sub(r'<!--.*?-->|<(script|style)\b[^>]*>.*?</\1\s*>','',html,flags=re.I|re.S)
        regex_paragraphs={unescape(re.sub(r'<[^>]+>','',p)).strip() for p in re.findall(r'<p\b[^>]*>(.*?)</p\s*>',visible_html,re.I|re.S)}
        texts=list(dict.fromkeys(x['text'] for x in parsed['source_paragraphs']));assert all(p in regex_paragraphs for p in texts)
        metadata={x.get('name'):x.get('content') for x in parsed['metadata'] if x.get('name')};titles=[x['text'] for x in parsed['headings'] if '能源生产情况' in x['text']]
        if metadata.get('ArticleTitle'):titles.append(metadata['ArticleTitle'])
        assert titles==row['reported_titles'] and row['title'] in titles and row['expected_title_present'];counts['titles']+=1
        c=clocks[row['url']];assert c['source_ref']==ref(directory/'response.body') and c['inspection_ref']==ref(directory/'inspection.json')
        visible=parsed['visible_datetime_strings'];document=sorted(set(re.findall(r'成文日期\s*(20\d{2}年\s*\d{1,2}月\s*\d{1,2}日)','\n'.join(parsed['visible_text']))))
        assert c['visible_datetime_strings']==visible and c['document_date_strings']==document and c['metadata_publication']==metadata.get('PubDate')
        if visible:
            stamp=datetime.fromisoformat(re.sub(r'\s+','T',visible[0].replace('/','-')));day=stamp.date();counts['minute']+=1;assert c['clock_precision']=='visible_minute'
        else:
            parts=list(map(int,re.findall(r'\d+',document[0])));day=date(*parts);counts['document']+=1;assert c['clock_precision']=='visible_document_date'
        url_day=datetime.strptime(re.search(r'/t(\d{8})_',row['url'])[1],'%Y%m%d').date();offset=(url_day-day).days
        assert c['declared_calendar_day']==day.isoformat() and c['URL_calendar_day']==url_day.isoformat() and c['URL_minus_declared_days']==offset
        lm=re.findall(r'(?im)^last-modified:\s*(.+)$',headers);assert c['HTTP_Last_Modified_values']==lm and not c['first_vintage_qualified'] and not c['source_ready_for_development']
        counts['lm_missing']+=not lm;counts['metadata']+=metadata.get('PubDate') is not None;counts['url_later']+=offset>0;counts['url_earlier']+=offset<0;counts['url_same']+=offset==0
        loc=locations[row['url']];assert loc['period']==row['period'] and loc['source_ref']==ref(directory/'response.body') and loc['unique_source_paragraphs']==len(texts)
        assert loc['scope_paragraphs']==[t for t in texts if '统计范围为' in t or '每年发生变化' in t]
        assert loc['production_keyword_presence']=={k:any(k in t for t in texts) for k in ['原煤','原油','天然气','发电']} and all(loc['production_keyword_presence'].values())
        assert loc['annual_scope_change_statement']==any('每年发生变化' in t for t in texts);counts['scope']+=loc['annual_scope_change_statement']
        assert loc['generation_type_statements']==[t for t in texts if '火电' in t and '水电' in t] and not loc['numeric_field_qualification']
    for expected_period,row in zip(inventory['expected_periods'],period_review['records']):
        assert all(row[k]==v for k,v in expected_period.items());found=[r for r in good if r['period']==row['period']]
        assert row['complete_original_available']==bool(found) and len(row['originals'])==len(found)
        assert row['attempted_URLs']==[r['url'] for r in capture['sources'] if r['period']==row['period']]
        for actual,source in zip(row['originals'],found):
            assert all(actual[k]==source[k] for k in ['period','title','url']) and actual['source_ref']['sha256']==source['sha256'] and actual['inspection_ref']==source['inspection_ref'] and actual['source128_reused']==(not source['request_performed'])
        assert not any(row[k] for k in ['source_ready_for_development','daily_input_ready','candidate_designed'])
    missing=[p for p in expected if p not in {r['period'] for r in good}];assert missing==['2021-04']
    half=frozen('halfyear-June-scope.json');june=next(x for x in good if x['period']=='2023-06');assert half['source_ref']['sha256']==june['sha256']=='373db4b3dda8eaf3a10de4a4cc1c6d1cf1f3a87ad1d07576cb25f740c2f780db'
    statement=half['generation_source_paragraph'];assert statement in locations[june['url']]['generation_type_statements'] and statement.index('上半年')<statement.index('分品种看')<statement.index('6月份')
    ytd=statement[:statement.index('6月份')];assert all(x in ytd for x in ['火电同比增长7.5%','水电下降22.9%','核电增长6.5%','风电增长16.0%','太阳能发电增长7.4%'])
    assert '6月份，发电量7399亿千瓦时，同比增长2.8%' in statement and half['June_total_electricity']=={'amount':'7399','unit':'亿千瓦时','reported_yoy_percent':'2.8'}
    assert half['generation_type_growth_scope']=='2023-01..2023-06 cumulative' and half['June_generation_type_growth_values'] is None and half['June_type_growth_gap_count']==5 and half['no_current_month_substitution'] and not half['first_vintage_qualified']
    failure=frozen('inspection-recovery/initial-failure.json');assert failure['exit_code']==1 and failure['exception_type']=='ValueError' and not any(failure['partial_output_files'].values())
    original=(SOURCE/'inspection-recovery/initial-inspect-history.py').read_text(encoding='utf-8');repaired=(SOURCE/'inspect-history.py').read_text(encoding='utf-8')
    oldline="    declared_day=datetime.strptime(visible[0],'%Y/%m/%d %H:%M').date() if visible else datetime.strptime(doc_dates[0],'%Y年%m月%d日').date()\n"
    beforeline,afterline=original.split(oldline);assert repaired.startswith(beforeline) and repaired.endswith(afterline) and not failure['capture_repeated'] and not failure['frozen_controller_changed']
    assert '\xa0' in clocks[next(x['url'] for x in good if x['period']=='2024-07')]['visible_datetime_strings'][0]
    actual_metrics={'expected_periods':68,'observed_URL_versions':69,'new_network_requests':counts['requests'],'reused_originals':counts['reused'],'complete_original_URLs':len(good),'complete_original_periods':len({x['period'] for x in good}),
     'missing_original_periods':missing,'failed_URLs':counts['failed'],'raw_body_bytes':counts['bodybytes'],'actual_title_matches':counts['titles'],'visible_minute_clocks':counts['minute'],'visible_document_date_clocks':counts['document'],'metadata_publication_clocks':counts['metadata'],
     'HTTP_Last_Modified_missing':counts['lm_missing'],'URL_later_than_declared_day':counts['url_later'],'URL_earlier_than_declared_day':counts['url_earlier'],'URL_same_declared_day':counts['url_same'],'scope_change_statement_pages':counts['scope'],'June2023_missing_monthly_generation_type_growth':5,'new_accounts':0,'daily_input_qualified':False}
    assert actual_metrics==period_review['metrics']==report['result']['observed']['metrics'] and counts['bodybytes']==capture['received_bytes']==6930641 and counts['reused']==3 and len(good)==67
    assert not period_review['full_original_inventory_complete'] and period_review['formation_window_unchanged']
    assert report['result']==trial['outcome']['finding']==frozen('review.json') and not any(report['result'][k] for k in ['candidate_designed','source_ready_for_development','daily_input_ready','first_vintage_qualified'])
    for path in CODE:assert file_hash(path)==contract['code_refs'][path.name]['sha256']
    assert file_hash(CURL)==contract['curl_ref']['sha256']==pf['curl_ref']['sha256']
    assert report['usage']['storage_bytes']==sum(p.stat().st_size for p in SOURCE.rglob('*') if p.is_file())<=CAP and report['usage']['seconds']<=SECONDS and report['usage']['data_calls']==66
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    recovery_failure=read_json(RECOVERY/'initial-failure.json');recovered=read_json(RECOVERY/'repaired-paragraph-check.json')
    assert recovery_failure['exit_code']==1 and recovery_failure['center_not_mutated'] and not recovery_failure['audit_output_directory_created']
    assert len(read_json(RECOVERY/'paragraph-mismatches.json')['records'])==20 and len(recovered['records'])==67 and not any(r['mismatches'] for r in recovered['records'])
    assert sum(r['source_paragraphs'] for r in recovered['records'])==sum(r['matches'] for r in recovered['records'])==1052
    proof={'bundles':bundles,'member_refs_verified':len(rb.references),'unique_NAS_objects_verified':len(rb.verified),'old_trials_preserved':128,'old_directions_preserved':True,'science_exposure_confirmations_rounds_preserved':True,
     'budget_delta':delta,'usage':report['usage'],'source_metrics':actual_metrics,'readback_policy':'Fresh NAS catalog,length and full hash for129source/preparation/discovery members,15source128original members andbound historical/market references. Recompute actual69URL outcomes,67body/parser/independent-regex-paragraph/title/clock/scope bindings and68period inventory. Prior128/127market receipt is bound; no new market prepare.',
     'market':market,'inspection_failure_preserved':True,'audit_failure_preserved':ref(RECOVERY/'artifact_bundle.json'),'frozen_controller_unchanged':True,'new_accounts':0,'candidate_designed':False,'source_ready_for_development':False,'full_candidate_return':None,'deployment_allowed':False,'cleanup':frozen('execution-completion.json')}
    OUT.mkdir();write_json(OUT/'lane-before-audit.json',before);write_json(OUT/'readback.json',proof);write_json(OUT/'verified-objects.json',{'objects':rb.verified,'references':rb.references})
    write_json(OUT/'project-checks.json',project_check(OUT/'project',PROJECT));subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    assert not subprocess.check_output(['git','diff','--','src','tools/aer_development_evaluation.py'],cwd=ROOT).strip() and l.status()==before
    bundle=s.freeze_tree(OUT)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (OUT/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    reflection=deepcopy(trial['reflection']);reflection.update(trial_id=TRIAL,learning_refs=[bundle],independent_source_readback=ref(OUT/'readback.json'));l.reflect(reflection);after=l.status()
    for k in state:
        if k!='trials':assert after['state'][k]==state[k]
    for k,v in state['trials'].items():
        if k!=TRIAL:assert after['state']['trials'][k]==v
        else:
            a=deepcopy(v);b=deepcopy(after['state']['trials'][k])
            for x in [a,b]:x.pop('reflection',None);x.pop('reflections',None)
            assert a==b
    final={'review_ref':bundle,'source_ref':report['evidence_ref'],'ledger_sha256':after['sha256'],'readback':proof,'handoff':l.handoff(compact=True)}
    path=ROOT/'reports/aer-energy-output-history-review.json';write_json(path,final);obj=s.stage_object(path);s.register_objects([obj]);assert read_json(s.resolve(obj['sha256']))==final
    print(json.dumps({'bundle':bundle,'ledger_sha256':after['sha256'],'member_refs_verified':proof['member_refs_verified']}))


def checks(postcommit=False):
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);report=read_json(ROOT/'reports/aer-energy-output-history-review.json')
    assert l.status()['sha256']==report['ledger_sha256'];manifest=read_json(s.resolve(report['review_ref']['sha256']))['files']
    for name in PROJECT:assert file_hash(ROOT/name)==manifest['project/'+name]['sha256']
    kind='postcommit' if postcommit else 'checks';out=ROOT/'artifacts'/('aer-energy-output-history-'+kind+'-v1');assert not out.exists();out.mkdir()
    files=PROJECT+['reports/aer-energy-output-history-review.json'];checked=project_check(out/'project',files)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True);head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();info={'project_checks':checked,'ledger_sha256':report['ledger_sha256'],'review_ref':report['review_ref'],'git_head':head}
    if postcommit:
        assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
        parent=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip();assert parent=='183e345f70fcb2e47c6447b520187aa627842b69'
        changed=subprocess.check_output(['git','diff-tree','--no-commit-id','--name-only','-r','HEAD'],cwd=ROOT,text=True).splitlines();assert set(changed)==set(files)
        info.update(parent=parent,git_clean=True,complete_changed_file_coverage=True)
    write_json(out/'validation.json',info);bundle=s.freeze_tree(out)
    for name,obj in read_json(s.resolve(bundle['sha256']))['files'].items():assert (out/name).read_bytes()==s.resolve(obj['sha256']).read_bytes()
    print(json.dumps({'kind':kind,'bundle':bundle,'git_head':head}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','checks','postcommit']);{'audit':audit,'checks':checks,'postcommit':lambda:checks(True)}[p.parse_args().action]()
