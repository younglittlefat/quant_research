from copy import deepcopy

import pytest

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.workflow import validate_legacy_capital_validation
from quant_research.core.experiment import EvidenceError


def setup_contract(tmp_path):
    def save(name,data):
        path=tmp_path/name;write_json(path,data)
        return {'path':str(path),'sha256':file_hash(path)}
    evidence=save('original.json',{'legacy_id':'I09-A01'})
    cohort={'window_id':'official','formation_start':'2020-08-13','end_date':'2025-12-01'}
    selection=save('selection.json',{'initial_cash':100000.,'cohorts':[cohort],
        'definitions':[{'definition_id':'I09-A01','selected':True,'original_refs':[evidence]},
                       {'definition_id':'I09-A02','selected':False,'original_refs':[evidence]}]})
    gate=save('gate.json',{'status':'passed','initial_cash':100000.,'parent_execution_admission_ref':evidence,
        'ready_definition_ids':['I09-A01','I09-A02']})
    contract={'selection_ref':selection,'definition_ids':['I09-A01'],'cohorts':[cohort],
        'execution_admission_ref':gate,'implementation_refs':[evidence],'initial_cash':100000.,
        'formula_changes':False,'independent_mechanisms_added':0,'deployment_allowed':False,'sample_status':'post_selection_historical'}
    payload={'kind':'diagnostic','stage':'legacy_capital_validation','legacy_retest_ref':save('contract.json',contract),
        'diagnostic_code_ref':evidence,'data_refs':[evidence]}
    return payload,contract,{'execution':{'initial_cash':100000.},'data_admission_ref':evidence},save


def test_unselected_definition_and_changed_capital_cannot_enter_legacy_retest(tmp_path):
    payload,contract,mandate,save=setup_contract(tmp_path)
    validate_legacy_capital_validation(payload,{'trials':{}},mandate,tmp_path)
    for changes in [{'definition_ids':['I09-A02']},{'initial_cash':10000.},{'formula_changes':True},{'deployment_allowed':True}]:
        modified={**contract,**changes};payload['legacy_retest_ref']=save('altered.json',modified)
        with pytest.raises(EvidenceError):validate_legacy_capital_validation(payload,{'trials':{}},mandate,tmp_path)


def test_renamed_trial_cannot_rerun_same_capital_and_cohort_after_negative_result(tmp_path):
    payload,contract,mandate,save=setup_contract(tmp_path)
    old={**payload,'trial_id':'OLD','outcome':{'status':'diagnostic'}}
    with pytest.raises(EvidenceError):validate_legacy_capital_validation(payload,{'trials':{'OLD':old}},mandate,tmp_path)
    old['outcome']['status']='infrastructure_failure'
    validate_legacy_capital_validation({**payload,'repair_of':'OLD'},{'trials':{'OLD':old}},mandate,tmp_path)


def test_original_cohort_bounds_and_evidence_are_not_rewritten(tmp_path):
    payload,contract,mandate,save=setup_contract(tmp_path)
    contract['cohorts'][0]['end_date']='2025-11-01'
    payload['legacy_retest_ref']=save('changed-window.json',contract)
    with pytest.raises(EvidenceError):validate_legacy_capital_validation(payload,{'trials':{}},mandate,tmp_path)


def test_repeat_infrastructure_repair_requires_complete_failure_ancestry(tmp_path):
    payload,_,mandate,_=setup_contract(tmp_path)
    first={**payload,'trial_id':'FIRST','outcome':{'status':'infrastructure_failure'}}
    second={**first,'trial_id':'SECOND','repair_of':'FIRST'}
    state={'trials':{'FIRST':first,'SECOND':second}}
    request={**payload,'repair_of':'SECOND'}
    validate_legacy_capital_validation(request,state,mandate,tmp_path)
    for changes in [{'outcome':{'status':'diagnostic'}},{'repair_of':'SECOND'}]:
        changed=deepcopy(state);changed['trials']['FIRST'].update(changes)
        with pytest.raises(EvidenceError):validate_legacy_capital_validation(request,changed,mandate,tmp_path)
    unrelated=deepcopy(state);unrelated['trials']['UNRELATED']={**first,'trial_id':'UNRELATED'}
    with pytest.raises(EvidenceError):validate_legacy_capital_validation(request,unrelated,mandate,tmp_path)
