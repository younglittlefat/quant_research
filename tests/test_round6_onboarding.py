"""Exercise true preparation and real representative accounts, not ready flags."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import pytest

from quant_research.adapters.storage import RunStore, file_hash, read_json
from quant_research.continuity.execution import prepare as execution_prepare
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.session import reference
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity, execute_account
from test_continuity import setup_case
from test_research_session import ArchiveFixture

ROOT = Path(__file__).resolve().parents[1]


def module():
    path = ROOT/'tools/research/round5-onboarding/prepare.py'
    spec = importlib.util.spec_from_file_location('r6_onboarding_prepare', path)
    value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value)
    return value


def case(tmp_path):
    _, mandate, dates = setup_case(tmp_path, periods=30)
    source = (ROOT/'examples/continuous_provider.py').read_text(encoding='utf-8')
    source = source.replace("request['data_refs'][0]['path']", "request['config']['prices']")
    source = source.replace('class FixtureETF:', "class FixtureETF:\n    computation_dependencies = ('markets/etf_account.py',)")
    provider_path = tmp_path/'base_provider.py'; provider_path.write_text(source,encoding='utf-8')
    provider = mandate['benchmarks']['research_champion']
    provider['entrypoint'] = reference(provider_path)
    provider['config']['prices'] = 'prices.csv'
    mandate['constraints']['window'] = dates
    request = {'lane':mandate['lane'],'mandate':mandate,'constraints':mandate['constraints'],
               'execution':mandate['execution'],'window':dates}
    return mandate, provider, request


def representative(tmp_path, provider, request):
    prepared = execution_prepare(provider, request, tmp_path)
    adapter = prepared['adapter']
    identity = account_identity(adapter,prepared['targets'],prepared['details'],cost=1.,delay=1,withdrawal=False)
    cache = RunStore(tmp_path/'old')
    _, ref = execute_account(adapter,cache,cache,canonical_hash(identity),identity,
                 prepared['targets'],prepared['details'],cost=1.,delay=1,withdrawal=False)
    return validate_delivery(lambda:prepared,root=tmp_path/'representative',reference_root=cache.root,
              reference_account=ref,cost=1.,delay=1,store=ArchiveFixture(tmp_path/'archive'),bindings={'scope':'fixture Base'})


def test_readable_targets_without_representative_never_ready(tmp_path):
    mandate, _, _ = case(tmp_path)
    result = module().check_base_readiness(mandate,tmp_path)
    assert [result['checks'][key]['status'] for key in ('contract','targets','execution_preflight')] == ['passed']*3
    assert result['checks']['representative_delivery']['status'] == 'not_provided'
    assert result['ready'] is False and result['account_replays'] == result['central_mutations'] == 0


@pytest.mark.parametrize('missing_gold', [True,False])
def test_fire_real_native_preflight_preserves_gold_and_lot_failures(tmp_path,missing_gold):
    mandate, provider, _ = case(tmp_path)
    path = tmp_path/'fire_provider.py'
    path.write_text('''
import pandas as pd
from quant_research.lanes.adapters import StockResearch
from quant_research.core.admission import DecisionClock
from quant_research.core.experiment import EvidenceError
class Market:
    def __init__(self, missing): self.missing=missing
    def quote(self,day,code):
        if self.missing and code=='518880.SH': raise EvidenceError('market','missing gold quote',code=code)
        return {'close':120.}
    def next_session(self,day): return pd.Timestamp(day)+pd.offsets.BDay(1)
def prepare(request):
    a=StockResearch.__new__(StockResearch)
    a.lane=request['lane'];a.initial_cash=request['execution']['initial_cash'];a.is_fire=True
    a.market=Market(request['config']['missing_gold']);a.sources={'fixture':'frozen'}
    a.clock=DecisionClock('15:00','09:30','Asia/Shanghai')
    days=pd.bdate_range(request['window']['start'],request['window']['end'])
    targets=pd.DataFrame({'formation_date':[days[0]]*3,'ts_code':['511010.SH','511260.SH','518880.SH'],
                          'target_weight':[.1,.1,.2]})
    return {'adapter':a,'targets':targets,'details':{'receipt':targets,'decisions':days[:1]},'sessions':days}
''',encoding='utf-8')
    provider['entrypoint']=reference(path);provider['config']={'missing_gold':missing_gold}
    mandate['lane']='bank_fire_cashflow'
    result=module().check_base_readiness(mandate,tmp_path)
    assert result['checks']['contract']['status']=='passed'
    assert result['checks']['targets']['status']=='passed'
    error=result['checks']['execution_preflight']
    assert error['status']=='failed' and not result['ready']
    if missing_gold:
        assert error['reason']=='missing gold quote'
    else:
        assert error['reason']=='required sleeve cannot be implemented at declared capital'
        assert all(not row['one_lot_possible'] for row in error['context']['failed'])


def test_actual_representative_required_for_this_base_and_cohort(tmp_path):
    mandate, provider, request=case(tmp_path)
    ref=representative(tmp_path,provider,request)
    check=module().check_base_readiness
    assert check(mandate,tmp_path,representative_ref=ref)['ready']
    other=deepcopy(mandate);other['benchmarks']['research_champion']['config']['instrument']='ALPHA'
    result=check(other,tmp_path,representative_ref=ref)
    assert not result['ready'] and 'this frozen Base' in result['checks']['representative_delivery']['reason']
    short={'start':str(read_json(ref['path'])['account_refs'][0]['identity']['decision_dates'][0])[:10],
           'end':'2024-02-09'}
    result=check(mandate,tmp_path,window=short,representative_ref=ref)
    assert not result['ready']
    # A report/archive omission cannot be repaired by a caller's ready=true flag.
    receipt=read_json(ref['path']);receipt['steps'].pop('archive')
    from quant_research.adapters.storage import write_json
    write_json(tmp_path/'incomplete.json',receipt)
    result=check(mandate,tmp_path,representative_ref=reference(tmp_path/'incomplete.json'))
    assert not result['ready'] and 'incomplete' in result['checks']['representative_delivery']['reason']


@pytest.mark.parametrize('crlf',[False,True])
def test_history_repair_requires_exact_observed_and_old_bytes(tmp_path,crlf):
    path=ROOT/'tools/research/round6-onboarding/history_repair.py'
    spec=importlib.util.spec_from_file_location('r6_history_repair',path)
    repair=importlib.util.module_from_spec(spec);spec.loader.exec_module(repair)
    import hashlib
    raw=b'name,value\nold,1\n';source=tmp_path/'existing.csv';source.write_bytes(raw)
    wanted=raw.replace(b'\n',b'\r\n') if crlf else raw
    digest=hashlib.sha256(wanted).hexdigest()
    result=repair.restore_bytes(source,tmp_path/'restored.csv',file_hash(source),digest,crlf=crlf)
    assert source.read_bytes()==raw and (tmp_path/'restored.csv').read_bytes()==wanted
    assert result['restored_sha256']==digest
    from quant_research.core.experiment import EvidenceError
    with pytest.raises(EvidenceError,match='old registered identity'):
        repair.restore_bytes(source,tmp_path/'wrong.csv',file_hash(source),'0'*64,crlf=crlf)
    assert not (tmp_path/'wrong.csv').exists()
