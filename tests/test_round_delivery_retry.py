"""A legitimate fenced retry must preserve partial accounts without blocking delivery."""
from pathlib import Path
from copy import deepcopy

import pandas as pd
import pytest

from quant_research.adapters.storage import write_json
from quant_research.continuity import execution, session
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.core.experiment import canonical_hash, EvidenceError
from test_continuity import setup_case, trial, reflection


def register(ledger, root, trial_id='T1'):
    request = execution.request_for(ledger.status()['state'], trial_id, ledger.workspace)
    accounts = {}
    for role, provider in execution.definitions(request).items():
        prepared = execution.prepare(provider, request, ledger.workspace)
        for variant, (cost, delay) in execution.variants(request['execution']).items():
            identity = execution.account_request(request, provider, prepared, cost, delay)
            accounts[role + ':' + variant] = {'identity': identity, 'account_id': canonical_hash(identity)}
    spec = session.register_comparison(ledger, trial_id=trial_id, account_root=root, accounts=accounts)
    return request, spec


def review(ledger, spec, result):
    folder = ledger.workspace/'reports/retry-round/candidates/T1'/Path(spec['account_root']).name
    folder.mkdir(parents=True, exist_ok=True)
    report = folder/'review.md'
    report.write_text('# Synthetic retry review\nFirst attempt preserves one real account and a transient failure; the retry completes the same frozen comparison.', encoding='utf-8')
    ref = session.economic_review(ledger, comparison_id=spec['comparison_id'],
        report_ref=session.reference(report), analysis={k:'Fixture-only: '+k for k in ANALYSIS_FIELDS},
        evidence_refs=[session.reference(result)], output=folder/'review.json')
    session.record_delivery(ledger, item_id=spec['comparison_id'], comparison_id=spec['comparison_id'],
        trial_id=spec['trial_id'], classification='new', status='completed', result_ref=session.reference(result),
        economic_review_ref=ref)


@pytest.mark.parametrize('mode', ['retry', 'repair', 'changed_cohort_repair'])
def test_fenced_retry_completes_one_candidate_but_both_attempts_need_review(tmp_path, monkeypatch, mode):
    ledger, _, dates = setup_case(tmp_path, periods=30)
    session.prepare_session(ledger, run_id='retry-round', round_scope='One synthetic interrupted comparison and exact retry.')
    plan = trial(ledger, dates)
    ledger.plan(plan)
    first = ledger.claim('T1', owner='fixture')
    root1 = tmp_path/'runs/T1'/first['token']
    request, spec1 = register(ledger, root1)
    execute = execution.execute_account
    calls = []
    def interrupt_after_candidate(*args, **kwargs):
        if calls:
            raise TimeoutError('injected interruption after first candidate account')
        calls.append(True)
        return execute(*args, **kwargs)
    monkeypatch.setattr(execution, 'execute_account', interrupt_after_candidate)
    with pytest.raises(TimeoutError):
        execution.compute(request, root1, tmp_path)
    monkeypatch.setattr(execution, 'execute_account', execute)
    failure = root1/'failure.json'
    write_json(failure, {'trial_id':'T1', 'reason':'injected interruption', 'kind':'transient'})
    ledger.fail(first['token'], kind='transient' if mode == 'retry' else 'implementation', reason='injected interruption')
    assert (session.task_progress(ledger)['N'], session.task_progress(ledger)['M']) == (0, 1)

    second_id = 'T1'
    if mode != 'retry':
        ledger.reflect(reflection())
        ledger.decide({'mode':'focused','direction_id':'D1','reason':'fixture repair','next_action':'register'})
        second_id = 'T1-repair'
        repaired = {**deepcopy(plan),'trial_id':second_id,'repair_of':'T1',
            'repair_reason':'fixture failure recovery','repair_refs':plan['data_refs']}
        repaired['experiment']['item_id'] = second_id
        if mode == 'changed_cohort_repair':
            repaired['window']['start'] = str((pd.Timestamp(dates['start']) + pd.offsets.BDay()).date())
        ledger.plan(repaired)
    second = ledger.claim(second_id, owner='fixture')
    root2 = tmp_path/'runs'/second_id/second['token']
    request, spec2 = register(ledger, root2, second_id)
    assert spec1['comparison_id'] != spec2['comparison_id']
    with pytest.raises(EvidenceError):
        register(ledger, tmp_path/'unfenced-third-root', second_id)
    execution.compute(request, root2, tmp_path)
    execution.complete_evaluation(ledger, second['token'], root2,
        usage={'seconds':1,'data_calls':0,'storage_bytes':1000}, reflection=reflection(second_id))
    review(ledger, spec2, root2/'evaluation.json')
    progress = session.task_progress(ledger)
    complete = 0 if mode == 'changed_cohort_repair' else 1
    assert (progress['N'], progress['M'], progress['R']) == (complete, 1, 0)
    review(ledger, spec1, failure)
    progress = session.task_progress(ledger)
    assert (progress['N'], progress['M'], progress['R']) == (complete, 1, 1)
    assert not progress['ready']
    assert len(list((root1/'accounts').glob('*/manifest.json'))) == 1
    state = ledger.status()['state']
    assert state['used']['trials'] == (1 if mode == 'retry' else 2) and state['used']['attempts'] == 2
    assert state['trials']['T1']['attempts'][0]['status'] == 'failed'
    if mode == 'retry':
        from quant_research.continuity.delivery import progress as inspect_progress
        import quant_research.adapters.central as central
        from test_campaign_delivery import fixture_resolver
        body, _, _ = session.load_session(ledger)
        before = inspect_progress(body, state, tmp_path)
        archive = tmp_path.with_name(tmp_path.name+'-objects'); archive.mkdir()
        for ref in before['evidence_refs']:
            source = Path(ref['path'])
            if not source.is_absolute(): source = tmp_path/source
            (archive/ref['sha256']).write_bytes(source.read_bytes())
        tmp_path.rename(tmp_path.with_name(tmp_path.name+'-retired'))
        fresh = tmp_path.with_name(tmp_path.name+'-fresh'); fresh.mkdir()
        monkeypatch.setattr(central, 'resolve_evidence', fixture_resolver(archive))
        after = inspect_progress(body, state, fresh)
        assert after == before
        partial_projection = fresh/'artifacts/research-sessions/retry-round/readback'/canonical_hash({'root':str(root1)})
        assert len(list(partial_projection.rglob('manifest.json'))) == 1


def test_continued_task_can_finish_a_new_trial_in_another_workspace(tmp_path):
    from test_research_session import ArchiveFixture
    original = tmp_path/'original'
    ledger, _, dates = setup_case(original, periods=30)
    ledger.store = ArchiveFixture(tmp_path/'objects')
    first = session.prepare_session(ledger, run_id='retry-round', round_scope='Continue after workspace move.')
    fresh = tmp_path/'fresh'; fresh.mkdir()
    (fresh/'prices.csv').write_bytes((original/'prices.csv').read_bytes())
    ledger.workspace = fresh
    resumed = session.prepare_session(ledger, run_id='retry-round', resume=True)
    assert resumed['started_at'] == first['started_at']
    assert resumed['origin_workspace'] == str(original)
    ledger.plan(trial(ledger, dates))
    lease = ledger.claim('T1', owner='fixture')
    root = fresh/'runs/T1'/lease['token']
    request, spec = register(ledger, root)
    execution.compute(request, root, fresh)
    execution.complete_evaluation(ledger, lease['token'], root,
        usage={'seconds':1,'data_calls':0,'storage_bytes':1000}, reflection=reflection())
    assert Path(ledger.status()['state']['trials']['T1']['evaluation_ref']['path']).is_absolute()
    review(ledger, spec, root/'evaluation.json')
    progress = session.task_progress(ledger)
    assert (progress['N'], progress['M'], progress['R']) == (1, 1, 1)
