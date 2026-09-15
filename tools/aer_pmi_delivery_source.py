"""Certify supplier delivery, output and employment from original PMI releases."""
from copy import deepcopy
from pathlib import Path
import json
import re
import shutil
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_pmi_components_source import Page, extract, ref

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT/'artifacts/aer-pmi-components-source-v1'
OUT = ROOT/'artifacts/aer-pmi-delivery-source-v1'
TRIAL = 'AER-PMI-DELIVERY-SOURCE-43'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; m = deepcopy(ledger.mandate(state))
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    assert read_json(INPUT/'result.json')['source_ready_for_development']
    assert m['plan_allocation'] == {'engineering': 33, 'research': 15}
    m['plan_allocation'] = {'engineering': 34, 'research': 14}
    ledger.revise({'mandate': m, 'reason': 'Transfer one unused research plan to certify a distinct unextracted supplier-delivery source field; total48 and all old usage/statistics unchanged.',
                   'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']:
        assert state[key] == revised[key], key
    store = CentralStore(); history = store.freeze_tree(ROOT/'artifacts/aer-history-v12')
    direction = 'pmi-supplier-delivery-source-qualification'
    ledger.direction({'direction_id': direction,
        'mechanism': '原始制造业PMI供应商配送时间、生产及就业分项的来源认证',
        'difference': 'Source only. Existing orders/inventory formulas are known in iter32/181; supplier-delivery timing is another raw field requiring explicit source verification before any hypothesis.',
        'scope': {'assets': m['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Any missing current-month narrative/table, timestamp, inverted-delivery semantic or headline aggregation mismatch.',
        'priority_reason': 'Existing63 official releases contain the full manufacturing component table; no source downloads are needed.',
        'memory_query': 'supplier delivery; PMI',
        'memory_application': 'Exact iter32 orders/inventory plus production and iter181 differenced orders/inventory formulas are retained. Bounded supplier-delivery search and current historical code scan found no exact payoff definition, which is not proof of complete historical novelty.'})
    ledger.decide({'mode':'focused','direction_id':direction,'reason':'Certify original delivery-time field and its inverse contribution to headline PMI before any new design.',
                   'next_action':'Check every original release narrative against the same-month table and reconstruct the official five-component headline within rounding tolerance.'})
    ledger.plan({'trial_id':TRIAL,'direction_id':direction,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-04-01','end':'2026-06-30'},
        'expected':'All63 archived monthly manufacturing tables may support delivery/output/employment; these diffusion fields are not identified causal supply shocks.',
        'falsifier':'Missing narrative, table conflict or failure of the official weighted/inverted headline equation.',
        'resources':{'seconds':300.,'data_calls':0,'storage_bytes':4194304},
        'memory_application':'No orders/inventory variant, candidate targets, returns, monthly direction or trade rule is designed in this source plan.',
        'diagnostic_question':'Are all five original-month manufacturing PMI components semantically consistent and source-complete?',
        'diagnostic_code_ref':ref(__file__),
        'data_refs':[ref(INPUT/'artifact_bundle.json'),ref(ROOT/'tools/aer_pmi_components_source.py'),history],
        'source_contract':{'months':63,'fields':['production','employment','supplier_delivery'],
            'equation':'PMI=.30*orders+.25*production+.20*employment+.10*input_inventory+.15*(100-delivery)',
            'rounding_tolerance':.1000001,'available_at':'same original release date20:00 Asia/Shanghai',
            'network_calls':0,'candidate_returns_forbidden':True}})
    token=ledger.claim(TRIAL,owner='primary-agent-pmi-delivery',lease_seconds=600)['token']
    OUT.mkdir(); started=time.perf_counter();finished=False
    try:
        old=pd.read_parquet(INPUT/'pmi_components.parquet').set_index('month')
        proofs=read_json(INPUT/'source-proofs.json'); rows=[];errors=[]
        for proof in proofs:
            month=proof['month']
            try:
                raw_path=INPUT/proof['raw_file']; assert file_hash(raw_path)==proof['original_sha256']
                raw=raw_path.read_text(encoding='utf-8');row=extract(raw,month,old.loc[month])
                page=Page();page.feed(raw);text=re.sub(r'\s+','',''.join(page.text))
                section=re.findall(r'一、中国制造业采购经理指数运行情况(.*?)(?=二、|$)',text)[0]
                for key,phrase in [('production','生产指数'),('employment','从业人员指数'),('supplier_delivery','供应商配送时间指数')]:
                    values=re.findall(phrase+r'为([0-9]+(?:\.[0-9]+)?)%',section)
                    assert values and len(set(values))==1, key+' narrative missing/conflicting'
                    row[key]=float(values[0])
                year,mon=map(int,month.split('-'));label=f'{year}年{mon}月'
                exact=[str(row[k]) for k in ['pmi','production','new_orders','raw_material_inventory','employment','supplier_delivery']]
                matching=[r for r in page.rows if len(r)==7 and r[0]==label and all(float(a)==float(b) for a,b in zip(r[1:],exact))]
                assert matching,'all-component table mismatch'
                headline=.3*row['new_orders']+.25*row['production']+.2*row['employment']+.1*row['raw_material_inventory']+.15*(100-row['supplier_delivery'])
                row['headline_rounding_error']=float(headline-row['pmi'])
                assert abs(row['headline_rounding_error'])<=.1000001,'weighted headline mismatch'
                row['original_sha256']=proof['original_sha256'];row['url']=proof['url'];rows.append(row)
            except (AssertionError,ValueError,IndexError) as exc:
                errors.append({'month':month,'error':type(exc).__name__+': '+str(exc)})
        frame=pd.DataFrame(rows);frame.to_parquet(OUT/'pmi_all_components.parquet',index=False)
        ready=len(rows)==63 and not errors
        result={'status':'inconclusive' if ready else 'blocked_qualification','source_ready_for_development':ready,
                'required_months':63,'recovered_months':len(rows),'errors':errors,'new_market_calls':0,
                'maximum_headline_rounding_error':float(frame.headline_rounding_error.abs().max()) if len(frame) else None,
                'raw_source_bundle':ref(INPUT/'artifact_bundle.json'),'new_panel_ref':ref(OUT/'pmi_all_components.parquet'),
                'semantic_rule':'Raw supplier_delivery below50 means longer delivery; its contribution to headline PMI is inverted.',
                'economic_identification':'Slower delivery can reflect demand pressure or disrupted supply. Raw fields alone do not identify the cause or prove a tradable signal.',
                'candidate_designed':False,'candidate_returns':None,'new_economic_mechanism_count':0,
                'next_action':'Review a supply-friction economic proposition against exact historic macro-demand mechanisms; any design follows this completed source gate and unchanged research qualification.'}
        write_json(OUT/'result.json',result);write_json(OUT/'source-proofs.json',proofs);shutil.copy2(__file__,OUT/Path(__file__).name)
        bundle=store.freeze_tree(OUT)
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f'Full manufacturing components recovered{len(rows)}/63; source_ready={ready}.',
                'explanation':'Independent narrative/table checks and the inverse-delivery weighted headline equation verify field identity and direction.',
                'memory_application':'Orders/inventory histories iter32/181 retained; this is source preparation only, not a new alpha.',
                'failure_boundary':result['economic_identification'],'next_action':result['next_action']})
        finished=True
        ledger.converge({'direction_id':direction,'verdict':'inconclusive','reason':'Source-only component certification; no economic evaluation.',
            'failure_boundary':result['economic_identification'],'reopen_condition':'Specific source defect or separately admitted preregistered economic hypothesis.',
            'next_action':result['next_action']})
        write_json(ROOT/'reports/aer-pmi-delivery-source.json',{'result':result,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)})
        print(json.dumps(result,ensure_ascii=False))
    except Exception as exc:
        if not finished:ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__=='__main__':main()
