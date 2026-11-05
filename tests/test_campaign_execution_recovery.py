"""A corrected engine retains old successful books and the failed attempt."""
from copy import deepcopy
from pathlib import Path

import pytest

from quant_research.adapters.storage import RunStore, read_json, file_hash
from quant_research.continuity import session, campaign_recovery as recovery
from quant_research.core.experiment import EvidenceError, canonical_hash
import quant_research.runner as runner
from test_campaign_delivery import NativeCampaignWeight, campaign_case, run, prepare_campaign_fixture


class SignalFSTA(NativeCampaignWeight):
    pass


def prepare_recovery_fixture(request):
    prepared = prepare_campaign_fixture(request)
    prepared['adapter'].__class__ = SignalFSTA
    prepared['adapter'].session = {'signal_packet_sha256':request['config']['packet_ref']['sha256'],
                                  'signal_provider_sha256':'fixture-provider'}
    return prepared


def case(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, kind='weight')
    adapter.__class__ = SignalFSTA
    files = runner.code_identity()
    monkeypatch.setattr(runner, 'code_identity', lambda:{**files,recovery.WEIGHT_FILE:recovery.OLD_WEIGHT})
    packet = RunStore(tmp_path/'packet')
    packet.freeze('old.json', {'runtime':{'old':True},'frozen_signal':'same'})
    packet.freeze('new.json', {'runtime':{'new':True},'frozen_signal':'same'})
    mandate = deepcopy(ledger.mandate(ledger.status()['state']))
    provider = mandate['benchmarks'][mandate['target']]
    provider.update(entrypoint=session.reference(__file__),function='prepare_recovery_fixture',dependency_modules={})
    provider['config']['packet_ref'] = session.reference(packet.root/'old.json')
    ledger.revise({'mandate':mandate,'reason':'Original fixture source',
                   'authorization_ref':session.reference(tmp_path/'prices.csv')})
    adapter.session = {'signal_packet_sha256':provider['config']['packet_ref']['sha256'],
                       'signal_provider_sha256':'fixture-provider'}
    execute = runner.execute_account
    calls = []
    def interrupt(*args, **kwargs):
        calls.append(args[3])
        if len(calls) == 3:
            raise RuntimeError('UNDECLARED_SHORT_POSITION: synthetic saved-prefix failure')
        return execute(*args, **kwargs)
    monkeypatch.setattr(runner,'execute_account',interrupt)
    with pytest.raises(RuntimeError,match='UNDECLARED_SHORT_POSITION'):
        run(ledger,adapter,root)
    monkeypatch.setattr(runner,'execute_account',execute)
    old_plan = root/adapter.lane/'plan.json'
    workload_path = root/adapter.lane/'items/C0/workload.json'
    workload = read_json(workload_path)
    accounts = root/'_accounts'
    saved = {role:{**row,'manifest_sha256':file_hash(accounts/'accounts'/row['account_id']/'manifest.json')}
             for role,row in workload['native_accounts'].items()
             if (accounts/'accounts'/row['account_id']/'manifest.json').exists()}
    failure = next(workload_path.parent.glob('failure-*.json'))
    proof = {'schema':'native_weight_sell_recovery_v1','reason':'Fixture of reviewed sell correction',
        'plan_ref':session.reference(old_plan),'workload_ref':session.reference(workload_path),
        'failure_ref':session.reference(failure),'account_root':str(accounts.resolve()),
        'saved_accounts':saved,'validation_refs':[session.reference(__file__)]}
    RunStore(tmp_path).freeze('recovery.json',proof)
    monkeypatch.setattr(runner, 'code_identity', lambda:{**files,recovery.WEIGHT_FILE:recovery.NEW_WEIGHT})
    provider['config']['packet_ref'] = session.reference(packet.root/'new.json')
    ledger.revise({'mandate':mandate,'reason':'Reviewed execution correction fixture',
                   'authorization_ref':session.reference(tmp_path/'prices.csv')})
    adapter.session['signal_packet_sha256'] = provider['config']['packet_ref']['sha256']
    return ledger, adapter, root, proof, session.reference(tmp_path/'recovery.json')


def test_partial_recovery_reuses_original_accounts_and_retains_failed_requirement(tmp_path,monkeypatch):
    ledger,adapter,root,proof,ref = case(tmp_path,monkeypatch)
    old_bytes = {Path(proof[k]['path']):Path(proof[k]['path']).read_bytes()
                 for k in ('plan_ref','workload_ref','failure_ref')}
    replay = adapter.replay; replayed = []
    def observe(*args,**kwargs):
        replayed.append(kwargs['account_id'])
        return replay(*args,**kwargs)
    monkeypatch.setattr(adapter,'replay',observe)
    result = run(ledger,adapter,tmp_path/'recovered',execution_recovery_ref=ref)[0]
    assert len(replayed) == len({row['account_id'] for row in result['accounts'].values()}
                               - {row['account_id'] for row in proof['saved_accounts'].values()})
    assert not set(replayed).intersection(v['account_id'] for v in proof['saved_accounts'].values())
    for role,row in proof['saved_accounts'].items():
        assert result['accounts'][role]['account_id'] == row['account_id']
        assert result['accounts'][role]['manifest_sha256'] == row['manifest_sha256']
        assert result['accounts'][role]['reused']
    assert all(p.read_bytes() == raw for p,raw in old_bytes.items())
    body,_,_ = session.load_session(ledger)
    assert len(body['comparisons']) == 2
    assert body['comparisons'][1]['recovery_of'] == body['comparisons'][0]['comparison_id']
    progress = session.task_progress(ledger)
    assert (progress['N'],progress['M'],progress['R']) == (1,1,0)
    assert len({r['requirement_id'] for r in progress['candidates']}) == 1
    assert not progress['ready']


@pytest.mark.parametrize('change',['source','formula','roles','other_engine_code','missing_saved_book'])
def test_recovery_rejects_changed_economics_or_unavailable_success(tmp_path,monkeypatch,change):
    ledger,adapter,root,proof,ref = case(tmp_path,monkeypatch)
    if change == 'source': adapter.sources = {**adapter.sources,'changed':'0'*64}
    if change == 'formula': adapter.specs[0] = type(adapter.specs[0])(**{**adapter.specs[0].to_dict(),'formula_key':'changed'})
    if change == 'roles': adapter.account_jobs = adapter.account_jobs[:-1]
    if change == 'other_engine_code':
        files = runner.code_identity()
        other = next(k for k in adapter.computation_dependencies if k != recovery.WEIGHT_FILE)
        monkeypatch.setattr(runner,'code_identity',lambda:{**files,other:'0'*64})
    if change == 'missing_saved_book':
        row = next(iter(proof['saved_accounts'].values()))
        manifest = root/'_accounts/accounts'/row['account_id']/'manifest.json'
        manifest.rename(manifest.with_suffix('.preserved'))
    attempted = []
    monkeypatch.setattr(adapter,'replay',lambda *a,**k:attempted.append(k))
    with pytest.raises((EvidenceError,FileNotFoundError)):
        run(ledger,adapter,tmp_path/'rejected',execution_recovery_ref=ref)
    assert attempted == []
