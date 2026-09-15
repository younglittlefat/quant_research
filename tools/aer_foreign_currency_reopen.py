"""Reopen one demonstrated parser gap; retain source52 and its full charge."""
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import time

import pandas as pd

from aer_foreign_currency_source import extract_fx, monthly_flows
from aer_pmi_components_source import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'artifacts/aer-foreign-currency-source-v1'
OUT=ROOT/'artifacts/aer-foreign-currency-source-v2'
TRIAL='AER-FOREIGN-CURRENCY-REOPEN-53'


def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    before=ledger.status()['state'];original=deepcopy(ledger.mandate(before));m=deepcopy(original)
    assert before['lease'] is None and TRIAL not in before['trials'] and not OUT.exists()
    assert before['used']['trials']==52 and original['budget']['trials']==52
    assert original['plan_allocation']=={'engineering':40,'research':12}
    old_manifest=read_json(store.resolve(file_hash(OLD/'artifact_bundle.json')))
    old_result=read_json(store.resolve(old_manifest['files']['result.json']['sha256']))
    assert not old_result['source_ready_for_development'] and old_result['missing_months']==['2022-11']
    old_code=old_manifest['files']['aer_foreign_currency_source.py']
    assert old_code['sha256']!=file_hash(ROOT/'tools/aer_foreign_currency_source.py')
    diagnosis=store.freeze_tree(ROOT/'artifacts/aer-fx-source-gap-review-v1')
    m['budget']['trials']=56;m['plan_allocation']={'engineering':41,'research':15}
    for key in ['criteria','execution','constraints','benchmarks']:assert original[key]==m[key]
    assert {k:v for k,v in original['budget'].items() if k!='trials'}=={k:v for k,v in m['budget'].items() if k!='trials'}
    ledger.revise({'mandate':m,'reason':'Bounded four-plan continuation for one demonstrated FX parser defect and up to three source-ready economic studies; no other resource increase or historical reset.',
        'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    revised=ledger.status()['state']
    for key in ['used','trials','exposures','confirmations','rounds']:assert before[key]==revised[key]
    direction='pboc-foreign-currency-source-institution-qualifier'
    ledger.direction({'direction_id':direction,'mechanism':'央行外币存贷款原始余额与增减的来源和统计口径核验',
        'difference':'Same source investigation as52, explicitly reopened on the original2022-11 wording. The required fields, months and semantic limits are unchanged.',
        'scope':{'assets':m['constraints']['assets'],'holding_sessions':20,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'The new qualifier extraction changes prior parsed values or fails to complete the original62 monthly inputs.',
        'priority_reason':'Original source prints -205 and -20 USD100million with the institution qualifier; the observed gap is parser coverage, not missing financial information.',
        'memory_query':'外币','memory_application':'Preserve52 original failed source status and all usage; this is not an independent mechanism or return test.',
        'reopening':{'reason':'Original2022-11 raw source includes the missing financial-institution qualifier, with both fields and actual timestamp.',
            'evidence_refs':[diagnosis,ref(OLD/'artifact_bundle.json')]}})
    ledger.decide({'mode':'focused','direction_id':direction,'reason':'Repair the observed source parser gap with unchanged financial scope.',
        'next_action':'Read the original page, merge with verified old62 releases, and prove all61 prior monthly rows unchanged.'})
    ledger.plan({'trial_id':TRIAL,'direction_id':direction,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-03-01','end':'2026-05-31'},
        'expected':'One original page completes62 monthly inputs;61 previously admitted rows remain exact.',
        'falsifier':'Different prior values, unresolved source identity/timestamp, missing input or future dependency blocks admission.',
        'resources':{'seconds':600.,'data_calls':0,'storage_bytes':16777216},
        'memory_application':'52 remains blocked_qualification under its original parser; record this correction separately, with no budget refund or candidate returns.',
        'diagnostic_question':'Does the original institution-qualified wording complete the original FX source scope without changing prior values?',
        'diagnostic_code_ref':ref(__file__),
        'data_refs':[ref(OLD/'artifact_bundle.json'),diagnosis,ref(ROOT/'tools/aer_foreign_currency_source.py'),ref(ROOT/'tools/aer_pmi_components_source.py')],
        'source_contract':{'required_fields':['loan_balance','deposit_balance','loan_change','deposit_change'],
            'required_months':62,'new_original_month':'2022-11','source_scope_unchanged':True,'candidate_returns_forbidden':True}})
    token=ledger.claim(TRIAL,owner='primary-agent-fx-source-reopen',lease_seconds=900)['token']
    OUT.mkdir();started=time.perf_counter();finished=False
    try:
        old_frame=pd.read_parquet(store.resolve(old_manifest['files']['printed_fx_quantities.parquet']['sha256']))
        old_monthly=pd.read_parquet(store.resolve(old_manifest['files']['release_based_fx_quantities.parquet']['sha256']))
        record=read_json(ROOT/'artifacts/aer-fx-source-gap-review-v1/2022-11-source-review.json')['source']
        source=store.resolve(record['sha256']);row,text=extract_fx(source.read_text(encoding='utf-8'),'2022-11')
        assert row['loan_monthly']==-205 and row['deposit_monthly']==-20
        stamp=record['release_timestamp_text'];assert stamp and re.sub(r'\s+','',stamp) in text
        release=pd.Timestamp(stamp);assert release>pd.Period('2022-11','M').end_time
        row.update(release_at=release,available_at=max(release,release.normalize()+pd.Timedelta(hours=20)),original_sha256=record['sha256'])
        frame=pd.concat([old_frame,pd.DataFrame([row],columns=old_frame.columns)],ignore_index=True).sort_values('month').reset_index(drop=True)
        pd.testing.assert_frame_equal(frame.loc[frame.month.ne('2022-11')].reset_index(drop=True),old_frame,check_exact=True)
        monthly,lineage=monthly_flows(frame);monthly=monthly.loc[monthly.month>='2021-04'].reset_index(drop=True)
        pd.testing.assert_frame_equal(monthly.loc[monthly.month.ne('2022-11')].reset_index(drop=True),old_monthly,check_exact=True)
        expected=[str(p) for p in pd.period_range('2021-04','2026-05',freq='M')]
        assert monthly.month.tolist()==expected and not monthly[['loan_balance','deposit_balance','loan_change','deposit_change']].isna().any().any()
        assert len(frame)==63 and len(old_frame)==62 and len(old_monthly)==61
        availability=frame.set_index('original_sha256').available_at.to_dict()
        for item in lineage:assert all(availability[h]<=pd.Timestamp(item['available_at']) for h in item['source_sha256'])
        proofs=read_json(store.resolve(old_manifest['files']['source-proofs.json']['sha256']))+[record]
        for proof in proofs:store.resolve(proof['sha256'])
        frame.to_parquet(OUT/'printed_fx_quantities.parquet',index=False);monthly.to_parquet(OUT/'release_based_fx_quantities.parquet',index=False)
        write_json(OUT/'monthly-source-lineage.json',lineage);write_json(OUT/'source-proofs.json',sorted(proofs,key=lambda r:r['observation_month']))
        shutil.copyfile(source,OUT/'2022-11-original.html');shutil.copyfile(store.resolve(old_code['sha256']),OUT/'original52-parser.py')
        shutil.copyfile(ROOT/'tools/aer_foreign_currency_source.py',OUT/'corrected-parser.py');shutil.copyfile(__file__,OUT/Path(__file__).name)
        result={**old_result,'status':'inconclusive','source_ready_for_development':True,
            'source_qualified_fields':['loan_balance','deposit_balance','loan_change','deposit_change'],
            'original_releases':63,'required_months':62,'errors':[],'missing_months':[],
            'basis_counts':{f:monthly[f+'_basis'].value_counts().to_dict() for f in ['loan','deposit']},
            'panel_ref':ref(OUT/'release_based_fx_quantities.parquet'),
            'qualification_correction':{'original_trial':'AER-FOREIGN-CURRENCY-SOURCE-52','original_result_preserved':True,
                'cause':'Parser omitted the financial-institution qualifier; original fields were present.',
                'added_month':'2022-11','prior_printed_rows_identical':62,'prior_monthly_rows_identical':61}}
        write_json(OUT/'result.json',result);write_json(OUT/'budget-preservation.json',{'before':before['used'],'after_revision':revised['used'],'old_total':52,'new_total':56,'allocation':m['plan_allocation'],'all_other_resources_unchanged':True})
        bundle=store.freeze_tree(OUT)
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':'All63 publications and62 monthly inputs now complete; prior62 parsed and61 monthly rows identical.',
                'explanation':'The actual November2022 source contains both FX flows under the financial-institution qualifier. No input or date was manufactured.',
                'memory_application':'Original52 status, parser, missing-row output and charge remain; this source reopening does not count as a new economic mechanism.',
                'failure_boundary':'; '.join(result['limitations']),'next_action':result['next_action']})
        finished=True
        ledger.reflect({'trial_id':'AER-FOREIGN-CURRENCY-SOURCE-52',
            'observed':'Original52 source qualification failed because parser coverage omitted financial-institution wording, not because the actual2022-11 raw page lacked quantities.',
            'explanation':'Source53 reads the original page and proves prior62 releases/61 monthly rows unchanged. Original failed output and charge are preserved.',
            'memory_application':'This is a parser-correction source reopening, not negative economic evidence or a new strategy.',
            'failure_boundary':'; '.join(result['limitations']),'next_action':result['next_action'],'learning_refs':[bundle,diagnosis]})
        ledger.converge({'direction_id':direction,'verdict':'inconclusive','reason':'Original source scope complete under corrected parser; economics remains untested.',
            'failure_boundary':'No candidate returns, causal funding certification or deployment qualification.',
            'reopen_condition':'New original source evidence or a diagnosed defect.','next_action':result['next_action']})
        write_json(ROOT/'reports/aer-foreign-currency-reopen.json',{'result':result,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)})
        print(json.dumps(result,ensure_ascii=False))
    except Exception as exc:
        if not finished:ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__=='__main__':main()
