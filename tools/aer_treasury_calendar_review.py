"""Read back both source attempts, append the count correction and freeze handoff."""
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit
import json
import shutil

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-treasury-calendar-review-v1'


def main():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status(); handoff=ledger.handoff(compact=True)
    assert not OUT.exists() and handoff['new_trials']==56 and handoff['budget_remaining']['trials']==0
    assert before['sha256']==read_json(ROOT/'reports/aer-treasury-calendar-reopening.json')['handoff']['ledger_sha256']
    assert handoff['lease'] is None and not handoff['pending_trials']
    OUT.mkdir(); write_json(OUT/'lane-before.json',before)
    bundles=[]
    for name in ['aer-history-v22','aer-treasury-source-preparation-v1','aer-treasury-calendar-source-v1',
                 'aer-treasury-reopening-preparation-v1','aer-treasury-calendar-source-v2']:
        root=ROOT/'artifacts'/name; manifest_path=root/'artifact_bundle.json'; sha=file_hash(manifest_path)
        manifest=read_json(store.resolve(sha)); assert manifest==read_json(manifest_path)
        for relative,obj in manifest['files'].items():
            assert file_hash(root/relative)==obj['sha256']
            assert store.resolve(obj['sha256']).stat().st_size==obj['byte_size']
        bundles.append({'path':str(manifest_path),'sha256':sha,'verified_members':len(manifest['files'])})
    source56=read_json(ROOT/'artifacts/aer-treasury-calendar-source-v2/capture-receipt.json')
    mobile=[r for r in source56['sources'] if r['kind']=='calendar' and urlsplit(r['url']).hostname=='m.mof.gov.cn']
    no_links=[r for r in mobile if r['status']=='received' and not r['discovered_links']]
    assert len(mobile)==7 and len(no_links)==6
    correction={'original_text':'Seven other mobile notices returned no attachment link.',
        'corrected_text':'Six received mobile notices returned no attachment link; a seventh timed out.',
        'supporting_files':[r['file'] for r in no_links],
        'original_source56_result_preserved':True,'coverage_qualification_and_usage_unchanged':True}
    write_json(OUT/'source56-count-correction.json',correction)
    files=['reports/aer-treasury-calendar-review.md','reports/aer-treasury-calendar-source.json',
        'reports/aer-treasury-calendar-reopening.json','tools/aer_treasury_calendar_source.py',
        'tools/aer_treasury_calendar_reopening.py','tools/aer_treasury_calendar_review.py',
        'docs/adaptive-etf-data-ready-continuation.md','docs/agent-handoff.md','docs/development-plan.md','AGENTS.md']
    for name in files:
        target=OUT/'project'/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(ROOT/name,target)
    write_json(OUT/'validation.json',{'bundles':bundles,'raw_source_calls':92,'new_candidate_replays':0,
        'source_qualification_granted':False,'temporary_fixture_directories_created':False,
        'source56_count_correction':correction,'old_source_results_unchanged':True})
    assert ledger.status()==before
    bundle=store.freeze_tree(OUT); manifest=read_json(store.resolve(bundle['sha256']))
    for relative,obj in manifest['files'].items():
        assert file_hash(OUT/relative)==obj['sha256']
        assert store.resolve(obj['sha256']).stat().st_size==obj['byte_size']
    summary={'schema':1,'lane':'adaptive_etf_rotation','category':'administrative_source_review',
        'finding':'Treasury source55/56 retain16 readable quarters out of22; six gaps and publication/realized-issuance boundaries prohibit candidate design.',
        'source_bundles':bundles,'review_bundle':bundle,'new_trials_in_review':0,
        'candidate_replays':0,'new_economic_directions':0,'source_qualification_granted':False,
        'source56_count_correction':correction,'prior_ledger_sha256':before['sha256'],
        'remaining_plan_capacity':0,'next_economic_round':204,'deployment_allowed':False}
    revision=store.put('history_review','adaptive_etf_rotation/treasury-calendar-v22',summary)
    ledger.decide({'mode':'broad_search',
        'reason':'55/56 Treasury sources cover16 of22 readable quarters, with timing and realized-issuance gaps. Source56 text count corrected to6 received mobile notices plus1 timeout; original records unchanged. No qualified replacement.',
        'next_action':'Do not repeat55/56. Identify concrete missing-quarter and publication-vintage evidence before a bounded same-ledger budget revision; noA204 design until source readiness. Remaining plan capacity0 despite broad_search mode.',
        'history_review':{'kind':'history_review','key':'adaptive_etf_rotation/treasury-calendar-v22','revision':revision},
        'evidence_refs':[bundle]})
    after=ledger.status(); a=deepcopy(before['state']); b=deepcopy(after['state'])
    for key in ['mode','next_reason','next_action','resume_condition','notifications']:a.pop(key,None);b.pop(key,None)
    assert a==b,'Review changed original trial, budget, exposure, versions or confirmations'
    assert store.get('history_review','adaptive_etf_rotation/treasury-calendar-v22')==(summary,revision)
    summary.update(history_review_revision=revision,ledger_sha256=after['sha256'],
        prior_trials_budgets_exposures_versions_confirmations_unchanged=True,handoff=ledger.handoff(compact=True))
    path=ROOT/'reports/aer-treasury-calendar-review.json'; write_json(path,summary)
    obj=store.stage_object(path);store.register_objects([obj]);assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'review_bundle':bundle,'source_bundles_verified':bundles,
        'history_review_revision':revision,'ledger_sha256':after['sha256'],'budget_remaining':summary['handoff']['budget_remaining']},ensure_ascii=False))


if __name__=='__main__':main()
