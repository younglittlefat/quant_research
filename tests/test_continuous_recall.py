"""A lane failure must remain discoverable after newer engineering outcomes."""
from copy import deepcopy

from quant_research.adapters.storage_cli import search_continuous_trials


def test_old_development_and_its_failed_parent_remain_searchable():
    trials = {
        'failed': {'trial_id':'failed','direction_id':'cost','kind':'diagnostic','stage':'development',
                   'status':'blocked','reflection':{'explanation':'reporting exception'},'plan_hash':'a'*64},
        'repaired': {'trial_id':'repaired','direction_id':'cost','kind':'diagnostic','stage':'development',
                     'status':'completed','repair_of':'failed','outcome':{'finding':{'status':'zero_opportunity'},
                     'evidence_refs':[{'sha256':'b'*64}]},'reflection':{'failure_boundary':'untriggered definition'}}}
    for n in range(8):
        trials[str(n)] = {'direction_id':'source','kind':'diagnostic','stage':'source_check',
                         'status':'completed','reflection':{'explanation':'unrelated source audit'}}
    snapshot = {'sha256':'c'*64,'state':{'lane':'adaptive_etf_rotation','trials':trials,
        'directions':{'cost':{'mechanism':'Factor-Equivalent Switch Cost'},'source':{'mechanism':'Quote sources'}}}}
    before = deepcopy(snapshot)
    result = search_continuous_trials(snapshot, query='factor-equivalent', limit=10)
    assert [m['trial_id'] for m in result['matches']] == ['repaired','failed']
    assert result['matches'][0]['repair_of'] == 'failed'
    assert result['matches'][0]['finding']['status'] == 'zero_opportunity'
    assert all(m['stage'] == 'development' and not m['comparison_allowed'] for m in result['matches'])
    assert result['ledger_sha256'] == snapshot['sha256'] and snapshot == before
    assert search_continuous_trials(snapshot, query='untriggered')['matches'][0]['trial_id'] == 'repaired'
    assert search_continuous_trials(snapshot, query='absent')['matches'] == []
    assert len(search_continuous_trials(snapshot, limit=1)['matches']) == 1
