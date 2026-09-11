"""Verify source57-59 evidence and append the corrected source-discovery record."""
from copy import deepcopy
from pathlib import Path
import json
import shutil

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-treasury-source-completion-review-v1'


def main():
    assert Path(central_module.__file__).resolve()==ROOT/'src/quant_research/adapters/central.py'
    store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=ledger.status();h=ledger.handoff(compact=True)
    assert not OUT.exists() and h['new_trials']==59 and h['lease'] is None and not h['pending_trials']
    assert before['sha256']==read_json(ROOT/'reports/aer-treasury-calendar-encoding.json')['handoff']['ledger_sha256']
    assert h['budget_remaining']['trials']==1 and h['work_counts']['plan_classes']=={'engineering':46,'research':13,'legacy_unclassified':0}
    OUT.mkdir();write_json(OUT/'lane-before.json',before)
    bundles=[]
    for name in ['aer-treasury-calendar-source-v1','aer-treasury-calendar-source-v2',
        'aer-treasury-missing-preparation-v1','aer-treasury-calendar-source-v3',
        'aer-treasury-scope-preparation-v1','aer-treasury-calendar-source-v4',
        'aer-treasury-encoding-preparation-v1','aer-treasury-calendar-source-v5']:
        root=ROOT/'artifacts'/name;p=root/'artifact_bundle.json';sha=file_hash(p)
        manifest=read_json(store.resolve(sha));assert manifest==read_json(p)
        for rel,obj in manifest['files'].items():
            assert file_hash(root/rel)==obj['sha256']
            assert store.resolve(obj['sha256']).stat().st_size==obj['byte_size']
        bundles.append({'path':str(p),'sha256':sha,'verified_members':len(manifest['files'])})
    catalog=read_json(ROOT/'artifacts/aer-treasury-calendar-source-v5/quarter-source-catalog.json')
    assert catalog['readable_quarters']==23 and len(catalog['actual_base_overlapping_quarters'])==21
    assert all(not q['timely_qualified'] for q in catalog['quarter_catalog'])
    receipts=[read_json(ROOT/f'artifacts/aer-treasury-calendar-source-v{i}/capture-receipt.json') for i in [3,4,5]]
    assert sum(c['calls'] for c in receipts)==52
    assert sum(c['received_bytes'] for c in receipts)==857968
    assert sum(r.get('request_performed') is False for c in receipts for r in c['sources'])==18
    original_encoding=[r for r in receipts[1]['sources'] if r.get('error_type')=='UnicodeEncodeError']
    assert len(original_encoding)==3
    fixes=read_json(ROOT/'artifacts/aer-treasury-scope-preparation-v1/parser-failure-and-scope.json')
    assert len(fixes['recovered_six_mobile_pages'])==6
    corrections={
        'mobile_links':'All six received source56 mobile notices contained static script attachment literals missed by the old parser. Original zero-extracted-link records and prior prose remain unchanged.',
        'request_accounting':'Three of source58 charged attempts failed URI encoding before transmission. Keep their charges and original request_performed flags; these flags do not prove a network request was sent.',
        'source_window':'The original inventory ended at2026Q2 while actualBase ends2026-07-16. Source58 adds2026Q3; inventory23 versus actualBase21 quarters is explicit.',
        'publication_precision':'Source59 catalog preserves visible2025Q2 publicationdate2025-04-02 and a conservative end-of-day precisionbound, not an invented exact publicationtime.'}
    files=['reports/aer-treasury-source-completion-review.md','reports/aer-treasury-calendar-missing.json',
        'reports/aer-treasury-calendar-scope.json','reports/aer-treasury-calendar-encoding.json',
        'tools/aer_treasury_calendar_missing.py','tools/aer_treasury_calendar_scope.py',
        'tools/aer_treasury_calendar_encoding.py','tools/aer_treasury_html.py',
        'tools/aer_treasury_source_completion_review.py','tests/test_aer_treasury_html.py',
        'docs/adaptive-etf-data-ready-continuation.md','docs/agent-handoff.md','docs/development-plan.md','AGENTS.md']
    for name in files:
        target=OUT/'project'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target)
    write_json(OUT/'validation.json',{'source_bundles':bundles,'corrections':corrections,
        'charged_data_attempts':52,'pretransmission_encoding_failures':3,'verified_raw_reuses':18,
        'readable_quarters':23,'actual_base_overlapping_quarters':21,'source_qualification_granted':False,
        'candidate_replays':0,'targeted_tests_passed':3,'new_pdf_pages_visually_reviewed':5,
        'temporary_fixture_directories_created':False})
    assert ledger.status()==before
    bundle=store.freeze_tree(OUT)
    for rel,obj in read_json(store.resolve(bundle['sha256']))['files'].items():
        assert file_hash(OUT/rel)==obj['sha256']
        assert store.resolve(obj['sha256']).stat().st_size==obj['byte_size']
    summary={'schema':1,'lane':'adaptive_etf_rotation','category':'administrative_source_review',
        'finding':'57-59 complete23 readablequarter originals and21 actualBase-overlapping quarters; source timing is still unqualified and noA204 has been designed.',
        'source_bundles':bundles,'review_bundle':bundle,'corrections':corrections,
        'candidate_replays':0,'new_economic_directions':0,'source_qualification_granted':False,
        'prior_ledger_sha256':before['sha256'],'remaining_plan_capacity':1,'remaining_engineering_plan_capacity':0,
        'next_economic_round':204,'deployment_allowed':False}
    revision=store.put('history_review','adaptive_etf_rotation/treasury-calendar-v23',summary)
    ledger.decide({'mode':'broad_search',
        'reason':'国债23季度附件已齐，真实Base所涉21季度可读；发布时间仍有缺口，未设计A204。57-59解析与范围错误及旧消耗全部保留。',
        'next_action':'不重跑55-59。先核对具体较早公告／文件包装页或已准入的独立数据；新增来源工程计划需先同账本修订，当前仅余1研究计划、工程余额0。',
        'history_review':{'kind':'history_review','key':'adaptive_etf_rotation/treasury-calendar-v23','revision':revision},
        'evidence_refs':[bundle]})
    after=ledger.status();a=deepcopy(before['state']);b=deepcopy(after['state'])
    for k in ['mode','next_reason','next_action','resume_condition','notifications']:a.pop(k,None);b.pop(k,None)
    assert a==b,'Administrative review changed trials, budgets, versions, exposures or confirmations'
    assert store.get('history_review','adaptive_etf_rotation/treasury-calendar-v23')==(summary,revision)
    summary.update(history_review_revision=revision,ledger_sha256=after['sha256'],
        prior_trials_budgets_versions_exposures_confirmations_unchanged=True,handoff=ledger.handoff(compact=True))
    p=ROOT/'reports/aer-treasury-source-completion-review.json';write_json(p,summary)
    obj=store.stage_object(p);store.register_objects([obj]);assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'review_bundle':bundle,'verified_bundle_count':len(bundles),
        'verified_source_members':sum(x['verified_members'] for x in bundles),
        'ledger_sha256':after['sha256'],'remaining':summary['handoff']['budget_remaining']},ensure_ascii=False))


if __name__=='__main__':main()
