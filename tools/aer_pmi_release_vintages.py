"""Archive the manufacturing history actually printed in each original release."""
from copy import deepcopy
from pathlib import Path
import json
import re
import shutil
import sys
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_pmi_components_source import Page, ref

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'artifacts/aer-pmi-components-source-v1'
CURRENT=ROOT/'artifacts/aer-pmi-delivery-source-v1'
OUT=ROOT/'artifacts/aer-pmi-release-vintages-v1'
TRIAL='AER-PMI-RELEASE-VINTAGES-44'
FIELDS=['pmi','production','new_orders','raw_material_inventory','employment','supplier_delivery']


def manufacturing_rows(raw):
    """Recognize both the spanning PMI header and its five-column second row."""
    page=Page();page.feed(raw);selected={};in_table=False;previous=[]
    for cells in page.rows:
        header=''.join(previous+cells)
        if ('PMI' in header and cells==['生产','新订单','原材料库存','从业人员','供应商配送时间']):
            in_table=True;previous=cells;continue
        if len(cells)==7 and all(word in ''.join(cells) for word in ['PMI','生产','新订单','原材料','供应商']):
            in_table=True;previous=cells;continue
        previous=cells
        if not in_table:continue
        match=re.fullmatch(r'(20[0-9]{2})年([0-9]{1,2})月',cells[0]) if cells else None
        if not match or len(cells)!=7:
            in_table=False;continue
        obs=f'{int(match.group(1)):04d}-{int(match.group(2)):02d}'
        values=tuple(float(v) for v in cells[1:])
        assert obs not in selected or selected[obs]==values,'conflicting duplicate manufacturing row'
        selected[obs]=values
    return selected


def main():
    global OUT,TRIAL
    repair='--repair' in sys.argv
    if repair:
        OUT=ROOT/'artifacts/aer-pmi-release-vintages-v2'
        TRIAL='AER-PMI-RELEASE-VINTAGES-REPAIR-45'
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state=ledger.status()['state'];m=deepcopy(ledger.mandate(state))
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    assert read_json(CURRENT/'result.json')['source_ready_for_development']
    previous_allocation={'engineering':35,'research':13} if repair else {'engineering':34,'research':14}
    desired_allocation={'engineering':36,'research':12} if repair else {'engineering':35,'research':13}
    allocation_already_revised=repair and m['plan_allocation']==desired_allocation
    if allocation_already_revised:
        # A direction-registration guard rejected setup after the prior revision,
        # before a plan/lease or computation existed. Resume that exact setup.
        assert 'pmi-monthly-release-history-vintages-repair' not in state['directions']
    else:
        assert m['plan_allocation']==previous_allocation
        m['plan_allocation']=desired_allocation
        ledger.revise({'mandate':m,'reason':'Transfer one unused research plan to explicit as-published monthly history-vintage extraction'+(' repair' if repair else '')+'; total48 and all prior usage/statistics retained.',
                      'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    revised=ledger.status()['state']
    for key in ['used','trials','exposures','confirmations','rounds']:assert revised[key]==state[key],key
    direction='pmi-monthly-release-history-vintages'+('-repair' if repair else '')
    reopening=({'reopening':{'reason':'Explicit implementation repair of failed44; same source question and evidence, no renamed independent mechanism.',
                           'evidence_refs':[ref(ROOT/'artifacts/aer-pmi-release-vintages-v1/artifact_bundle.json')]}} if repair else {})
    ledger.direction({'direction_id':direction,'mechanism':'按每期公布时点保存PMI月报历史表的工程来源检查',**reopening,
        'difference':'Prior first-release current-month extraction does not certify the history printed in that release. Preserve release-vintage and observation-month as separate keys; never backdate retrospective rows.',
        'scope':{'assets':m['constraints']['assets'],'holding_sessions':20,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Any monthly release lacks a unique complete current-plus-previous12-month manufacturing table or has conflicting cells.',
        'priority_reason':'Existing raw monthly pages publish historical rows which are known only at their release timestamp; explicit vintage keys prevent future leakage.',
        'memory_query':'PMI; first_vintage','memory_application':'Earlier iter32/181 macro panels used assumed visibility/current values. This is source-only timestamped input preparation and does not reopen their returns or economic conclusions.'})
    ledger.decide({'mode':'focused','direction_id':direction,'reason':'Validate a complete13-row manufacturing table in each of63 archived release pages.',
                   'next_action':'Extract by table header, keep original-month and historical rows distinct, check headline aggregation and record revisions between vintages.'})
    repair_fields=({'repair_of':'AER-PMI-RELEASE-VINTAGES-44',
        'repair_reason':'Original run failed on a two-row manufacturing header and empty-frame reporting; no economic outcome was computed.',
        'repair_refs':[ref(ROOT/'artifacts/aer-pmi-release-vintages-v1/artifact_bundle.json')]} if repair else {})
    ledger.plan({'trial_id':TRIAL,'direction_id':direction,'kind':'diagnostic','stage':'source_check',**repair_fields,
        'window':{'start':'2021-04-01','end':'2026-06-30'},
        'expected':'Each release may provide13 complete manufacturing rows; historical rows are an as-published training vintage, not their own first release.',
        'falsifier':'Incomplete month sequence, header/schema mismatch, duplicate conflict, missing value or bad headline aggregation.',
        'resources':{'seconds':300.,'data_calls':0,'storage_bytes':4194304},
        'memory_application':'No candidate formula, target or payoff is computed. Revisions are recorded and never silently flattened.',
        'diagnostic_question':'Which manufacturing observations were actually printed and hence available in each original release?',
        'diagnostic_code_ref':ref(__file__),'data_refs':[ref(RAW/'artifact_bundle.json'),ref(CURRENT/'artifact_bundle.json'),ref(ROOT/'tools/aer_pmi_components_source.py')],
        'source_contract':{'keys':['release_month','observation_month'],'release_months':63,'expected_rows_per_release':13,
            'fields':FIELDS,'visibility':'All13 rows become usable only at this release available_at, including earlier observation months.',
            'first_release_rule':'Only observation_month==release_month is the original-month first-release value.',
            'rounding_tolerance':.1000001,'network_calls':0,'candidate_returns_forbidden':True}})
    token=ledger.claim(TRIAL,owner='primary-agent-pmi-vintages',lease_seconds=600)['token']
    OUT.mkdir();started=time.perf_counter();finished=False
    try:
        current=pd.read_parquet(CURRENT/'pmi_all_components.parquet').set_index('month')
        rows=[];errors=[]
        for proof in read_json(RAW/'source-proofs.json'):
            month=proof['month']
            try:
                path=RAW/proof['raw_file'];assert file_hash(path)==proof['original_sha256']
                selected=manufacturing_rows(path.read_text(encoding='utf-8'))
                expected=[str(x) for x in pd.period_range(pd.Period(month,'M')-12,month,freq='M')]
                assert sorted(selected)==expected,f'incomplete monthly table:{sorted(selected)}'
                assert selected[month]==tuple(float(current.loc[month,k]) for k in FIELDS),'current-month projection differs'
                for obs in expected:
                    r=dict(zip(FIELDS,selected[obs]));assert all(0<=v<=100 for v in r.values())
                    error=.3*r['new_orders']+.25*r['production']+.2*r['employment']+.1*r['raw_material_inventory']+.15*(100-r['supplier_delivery'])-r['pmi']
                    assert abs(error)<=.1000001,'historical-row headline mismatch'
                    rows.append({'release_month':month,'observation_month':obs,**r,
                        'available_at':current.loc[month,'available_at'],'release_at':current.loc[month,'release_at'],
                        'is_original_month':obs==month,'headline_rounding_error':float(error),'original_sha256':proof['original_sha256']})
            except (AssertionError,ValueError,KeyError) as exc:
                errors.append({'release_month':month,'error':type(exc).__name__+': '+str(exc)})
        frame=pd.DataFrame(rows,columns=['release_month','observation_month',*FIELDS,'available_at','release_at','is_original_month','headline_rounding_error','original_sha256'])
        frame.to_parquet(OUT/'pmi_release_vintages.parquet',index=False)
        revisions=[]
        for obs,group in frame.groupby('observation_month'):
            for field in FIELDS:
                if group[field].nunique()>1:
                    revisions.append({'observation_month':obs,'field':field,'published_values':group[['release_month',field]].to_dict('records')})
        ready=len(frame)==819 and not errors
        result={'status':'inconclusive' if ready else 'blocked_qualification','source_ready_for_development':ready,
            'repair_of':'AER-PMI-RELEASE-VINTAGES-44' if repair else None,
            'setup_guard_note':'A prior setup call revised the allocation, then same-mechanism direction registration required explicit reopening evidence. No plan, lease, calls or source computation existed; that exact setup was resumed.' if allocation_already_revised else None,
            'release_months':int(frame.release_month.nunique()) if len(frame) else 0,'rows':len(frame),'errors':errors,
            'revised_observation_field_pairs':len(revisions),'new_market_calls':0,'candidate_designed':False,'candidate_returns':None,
            'new_panel_ref':ref(OUT/'pmi_release_vintages.parquet'),
            'visibility_rule':'Each entire13-row table is available only at its own release timestamp; earlier observation months must never be backdated.',
            'limitations':'This proves content of captured original monthly releases, not contemporaneous acquisition in2021 or causal supply identification.',
            'next_action':'Data now support a causal-time supplier-delivery study after an explicit economic/history review; do not reuse closed orders-inventory formulas or revised future tables.'}
        write_json(OUT/'result.json',result);write_json(OUT/'cross-vintage-revisions.json',revisions);shutil.copy2(__file__,OUT/Path(__file__).name)
        bundle=CentralStore().freeze_tree(OUT)
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-started,'data_calls':0,
            'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f'{len(frame)} as-published monthly rows; {len(revisions)} changed observation/field pairs.',
                'explanation':result['visibility_rule'],'memory_application':'Old current-value plus assumed-lag histories retained; no source-only recovery counted as economic success.',
                'failure_boundary':result['limitations'],'next_action':result['next_action']})
        finished=True
        ledger.converge({'direction_id':direction,'verdict':'inconclusive','reason':'Source vintage recovery completed; no return hypothesis evaluated.',
            'failure_boundary':result['limitations'],'reopen_condition':'Specific source defect or separately admitted economic hypothesis.',
            'next_action':result['next_action']})
        write_json(ROOT/'reports/aer-pmi-release-vintages.json',{'result':result,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)})
        print(json.dumps(result,ensure_ascii=False))
    except Exception as exc:
        if not finished:ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__=='__main__':main()
