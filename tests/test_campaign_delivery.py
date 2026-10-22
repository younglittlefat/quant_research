"""Native campaign/account integration; all data and central storage are fixtures."""
from copy import deepcopy
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity import session
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import Experiment, EvidenceError
from quant_research.lanes.adapters import ETFResearch, StockResearch
from quant_research.lanes.fsta import FSTAResearch
from quant_research.markets.book import CashMarket, TargetPolicy
from quant_research.markets.cash_account import replay as cash_replay
from quant_research.markets.weight_account import PreparedWeightMarket
import quant_research.runner as runner
from test_continuity import setup_case, trial


_source = Path(__file__).resolve().parents[1]/'examples/continuous_provider.py'
_spec = importlib.util.spec_from_file_location('campaign_example_fixture', _source)
_fixture = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_fixture)


class NativeCampaignETF(_fixture.FixtureETF):
    account_tables = ETFResearch.account_tables
    computation_dependencies = ('markets/etf_account.py', 'core/audit.py')

    @property
    def evaluation_sessions(self): return self.quotes['close'].index

    def targets(self, key, direction):
        instrument = key if direction == 1 else 'BASE' if direction == 0 else 'RISK'
        t = self.quotes['close']*0; t[instrument] = .7
        dates = t.index[::20]
        return t, {'decisions':dates, 'receipt':pd.DataFrame({'formation_date':dates, 'source_qualified':1})}

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        # Match ETFResearch's existing normal 5bps / stressed 20bps mapping.
        return super().replay(targets,details,cost=4. if cost>1 else 1.,delay=delay,
                              withdrawal=withdrawal,account_id=account_id)


class NativeCampaignCash:
    account_tables = StockResearch.account_tables
    computation_dependencies = ('markets/cash_account.py', 'markets/book.py', 'core/audit.py')

    def __init__(self, request, frame):
        self.lane = request['lane']; self.initial_cash = request['execution']['initial_cash']; self.is_fire = True
        self.sources = {'fixture': file_hash(Path(request['workspace'])/request['data_refs'][0]['path'])}
        prices = frame.to_numpy(); columns = list(frame.columns)
        arrays = {name:prices.copy() for name in ['open','close','pre_close']}
        arrays.update(volume=prices*0+1e8, adv20=prices*0+1e12, up_limit=prices*1.1, down_limit=prices*.9)
        self.market = CashMarket(frame.index, columns, set(columns), arrays, [], [], set(), {}, {})

    @property
    def evaluation_sessions(self): return self.market.calendar

    def targets(self, key, direction):
        dates = self.evaluation_sessions[::20]
        instrument = key if direction == 1 else 'BASE' if direction == 0 else 'RISK'
        targets = pd.DataFrame({'formation_date':dates,'ts_code':instrument,'target_weight':.7})
        return targets, {'decisions':dates,'receipt':pd.DataFrame({'formation_date':dates,'source_qualified':1})}

    def preflight(self, targets, details): TargetPolicy(targets); return {'status':'passed'}

    def audit(self, tables, targets, cost=1.): return audit_cash_account(tables, initial_cash=self.initial_cash)

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        tables = cash_replay(self.market,TargetPolicy(targets),initial_cash=self.initial_cash,
            start=self.evaluation_sessions[0],end=self.evaluation_sessions[-1],cost_multiple=cost,delay=delay,withdrawal=withdrawal)
        tables.update(frozen_targets=targets,formation_receipt=details['receipt'])
        for table in tables.values():
            if isinstance(table,pd.DataFrame) and not len(table.columns): table.columns = pd.Index([],dtype=object)
        return tables,self.audit(tables,targets,cost)


class NativeCampaignWeight(FSTAResearch):
    def __init__(self, request, frame):
        self.lane=request['lane']; self.initial_cash=request['execution']['initial_cash']; self.is_fire=False
        self.sources={'fixture':file_hash(Path(request['workspace'])/request['data_refs'][0]['path'])}
        self.calendar=frame.index
        prices=frame.rename_axis('trade_date').stack().rename('close').reset_index().rename(columns={'level_1':'ts_code'})
        self.prices=prices.assign(open=prices.close,is_suspended=False,is_delisted=False,up_limit=prices.close*1.1,
                                  down_limit=prices.close*.9,adv20=1e12)
        self.prepared_market=PreparedWeightMarket(self.prices)

    def targets(self,key,direction):
        dates=self.calendar[::5]
        code=key if direction==1 else 'BASE' if direction==0 else 'RISK'
        targets=pd.DataFrame({'formation_date':dates,'ts_code':code,'target_weight':1.})
        return targets,{'decisions':dates,'receipt':pd.DataFrame({'formation_date':dates,'source_qualified':1})}

    def preflight(self,targets,details): return {'status':'passed'}


def prepare_campaign_fixture(request):
    frame=pd.read_csv(Path(request['workspace'])/request['data_refs'][0]['path'],index_col=0,parse_dates=True)
    frame=frame.loc[request['window']['start']:request['window']['end']]
    factory={'etf':NativeCampaignETF,'cash':NativeCampaignCash,'weight':NativeCampaignWeight}[request['config']['kind']]
    adapter=factory(request,frame)
    targets,details=adapter.targets(request['config']['instrument'],1)
    return {'adapter':adapter,'targets':targets,'details':details,'sessions':adapter.evaluation_sessions}


def campaign_case(tmp_path,monkeypatch,*,count=1,kind='etf',base='BASE',periods=80):
    ledger,m,dates=setup_case(tmp_path,periods=periods)
    frame=pd.read_csv(tmp_path/'prices.csv',index_col=0,parse_dates=True)
    for i in range(max(count,5)):
        frame['A'+str(i)]=frame.ALPHA*(1+np.arange(len(frame))*.0002*i)
    frame['ACTUAL_BASE']=frame.BASE*(1+np.arange(len(frame))*.00005)
    frame.to_csv(tmp_path/'prices.csv')
    m['execution']['initial_cash']=100000000. if kind=='weight' else 50000.
    provider={'entrypoint':{'path':str(Path(__file__).resolve()),'sha256':file_hash(__file__)},
              'function':'prepare_campaign_fixture','dependencies':[],
              'config':{'kind':kind,'instrument':base},
              'reference_refs':[{'path':'prices.csv','sha256':file_hash(tmp_path/'prices.csv')}]}
    m['benchmarks']={'research_champion':provider}; m.pop('qualification',None)
    ledger.revise({'mandate':m,'reason':'Frozen native campaign fixture',
                   'authorization_ref':{'path':'prices.csv','sha256':file_hash(tmp_path/'prices.csv')}})
    session.prepare_session(ledger,run_id='campaign-round',round_scope='Five native campaign candidates; no market evidence.')
    request={'lane':m['lane'],'execution':m['execution'],'workspace':str(tmp_path),'data_refs':provider['reference_refs']}
    factory={'etf':NativeCampaignETF,'cash':NativeCampaignCash,'weight':NativeCampaignWeight}[kind]
    adapter=factory(request,frame)
    adapter.keys=['A'+str(i) for i in range(count)]
    adapter.specs=[Experiment(**trial(ledger,dates,key='C'+str(i),instrument=key)['experiment']) for i,key in enumerate(adapter.keys)]
    monkeypatch.setattr(runner,'admit_research',lambda *args,**kwargs:{'status':'passed','scope':'offline synthetic admission fixture'})
    root=tmp_path/'campaign'
    return ledger,adapter,root


def run(ledger,adapter,root,**kwargs):
    return runner.run_campaign(adapter,root,_ledger=ledger,comparison_protocol='descriptive_comparison_v1',**kwargs)


def review_all(ledger):
    body,_,_=session.load_session(ledger)
    for i,spec in enumerate(body['comparisons']):
        folder=ledger.workspace/'reports/campaign-round'/str(i);folder.mkdir(parents=True,exist_ok=True)
        report=folder/'review.md';report.write_text('# Fixture economic review\nNative accounts, matched Base and qualification failure are separate.',encoding='utf-8')
        ref=session.economic_review(ledger,comparison_id=spec['comparison_id'],report_ref=session.reference(report),
            analysis={name:'Fixture-only '+name+'; see native account evidence.' for name in ANALYSIS_FIELDS},
            evidence_refs=[spec['workload_ref']],output=folder/'review.json')
        result_ref=session.reference(spec['result_path']) if Path(spec['result_path']).exists() else spec['workload_ref']
        if Path(spec['result_path']).exists():
            session.record_delivery(ledger,item_id=spec['comparison_id']+'-review',comparison_id=spec['comparison_id'],
                classification='new',status='completed',result_ref=result_ref,economic_review_ref=ref)
    return session.task_progress(ledger)


def test_five_native_items_count_without_duplicate_trials_and_require_all_reviews(tmp_path,monkeypatch):
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch,count=5)
    results=run(ledger,adapter,root)
    progress=session.task_progress(ledger)
    assert (progress['N'],progress['M'],progress['R'])==(5,5,0) and not progress['ready']
    assert not ledger.status()['state']['trials'] and not progress['unbound_results']
    assert all(not row['qualification']['target_interventions_passed'] for row in results)
    assert all(len(row['accounts'])==7 and len(row['base_accounts'])==3 for row in results)
    assert all(len(row['base_equivalences'])==3 for row in results)
    progress=review_all(ledger)
    assert (progress['N'],progress['M'],progress['R'])==(5,5,5) and progress['ready']
    receipt=session.close_session(ledger,conclusion='Five fixture comparisons only.',
        evidence_refs=[session.reference(root/adapter.lane/'results.json')])
    assert receipt['task_status']=='completed'
    timing = receipt['final_timing']['overview'][0]
    assert timing['delivered_mechanisms'] == 5
    assert timing['first_comparable_evidence_seconds'] is not None


def test_control_different_from_central_base_gets_separate_native_base_accounts(tmp_path,monkeypatch):
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch,base='ACTUAL_BASE')
    result=run(ledger,adapter,root)[0]
    assert result['base_equivalences']=={}
    assert set(row['account_id'] for row in result['accounts'].values()).isdisjoint(
        row['account_id'] for row in result['base_accounts'].values())
    assert result['base_comparisons']['base:candidate'] != result['comparison']
    assert session.task_progress(ledger)['N']==1
    base_manifest=root/'_accounts/accounts'/result['base_accounts']['base:candidate']['account_id']/'manifest.json'
    base_manifest.rename(base_manifest.with_suffix('.preserved'))
    with pytest.raises(EvidenceError):run(ledger,adapter,root)
    assert session.task_progress(ledger)['N']==0


@pytest.mark.parametrize('kind,native_count,base_count', [('cash',11,5),('weight',14,5)])
def test_native_withdrawal_and_weight_fee_roles_are_retained(tmp_path,monkeypatch,kind,native_count,base_count):
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch,kind=kind)
    result=run(ledger,adapter,root)[0]
    assert len(result['accounts'])==native_count and len(result['base_accounts'])==base_count
    if kind=='cash':
        assert result['accounts']['candidate_withdrawal']['identity']['withdrawal'] is True
        assert result['base_accounts']['base:candidate_withdrawal']['identity']['withdrawal'] is True
        assert result['household']['candidate_withdrawal']['withdrawal_cny']>0
    else:
        assert result['accounts']['candidate_cost5']['identity']['cost']==.25
        assert result['accounts']['candidate_cost10']['identity']['cost']==.5
        assert result['accounts']['candidate']['identity']['initial_cash']==100000000.
    assert session.task_progress(ledger)['N']==session.task_progress(ledger)['M']==1


def test_interrupted_native_item_keeps_review_denominator_and_resumes(tmp_path,monkeypatch):
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch,count=2)
    execute=runner.execute_account; calls=[]
    def interrupted(*args,**kwargs):
        calls.append(args[3])
        if len(calls)==2:raise RuntimeError('injected interruption after candidate account')
        return execute(*args,**kwargs)
    monkeypatch.setattr(runner,'execute_account',interrupted)
    with pytest.raises(RuntimeError,match='injected interruption'):run(ledger,adapter,root)
    from quant_research.adapters.research_efficiency import summarize
    body, path, _ = session.load_session(ledger)
    assert summarize(session.task_logs(body, path))['overview'][0]['first_comparable_evidence_seconds'] is None
    progress=session.task_progress(ledger)
    assert (progress['N'],progress['M'],progress['R'])==(0,1,0)
    assert len(progress['unbound_results'])==1 and not progress['ready']
    body,_,_=session.load_session(ledger); spec=body['comparisons'][0]
    failure=next(row for row in body['deliveries'] if row.get('comparison_id')==spec['comparison_id'])
    report=tmp_path/'interruption.md';report.write_text('Candidate account exists; required comparisons are incomplete.',encoding='utf-8')
    review=session.economic_review(ledger,comparison_id=spec['comparison_id'],report_ref=session.reference(report),
        analysis={name:'Partial fixture '+name for name in ANALYSIS_FIELDS},evidence_refs=[failure['result_ref']],output=tmp_path/'partial-review.json')
    session.record_delivery(ledger,item_id='partial-review',comparison_id=spec['comparison_id'],classification='new',
        status='blocked',result_ref=failure['result_ref'],economic_review_ref=review)
    assert session.task_progress(ledger)['R']==1
    monkeypatch.setattr(runner,'execute_account',execute)
    results=run(ledger,adapter,root)
    assert results[0]['accounts']['candidate']['reused']
    assert (session.task_progress(ledger)['N'],session.task_progress(ledger)['M'])==(2,2)


def test_unavailable_actual_base_is_explicit_and_cannot_count_control(tmp_path,monkeypatch):
    import quant_research.continuity.campaign_delivery as binding
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch)
    original=binding.prepare
    def unavailable(*args,**kwargs):raise EvidenceError('source','actual Base input unavailable')
    monkeypatch.setattr(binding,'prepare',unavailable)
    with pytest.raises(EvidenceError,match='actual Base input'):run(ledger,adapter,root)
    assert list((root/adapter.lane/'items/C0').glob('base-failure-*.json'))
    assert session.task_progress(ledger)['N']==0 and session.task_progress(ledger)['unbound_results']
    monkeypatch.setattr(binding,'prepare',original)
    run(ledger,adapter,root)
    assert session.task_progress(ledger)['N']==1


@pytest.mark.parametrize('damage',['calendar','native_table','audit'])
def test_native_completeness_failure_prevents_delivery(tmp_path,monkeypatch,damage):
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch)
    replay=adapter.replay
    def broken(*args,**kwargs):
        tables,audit=replay(*args,**kwargs)
        if damage=='calendar':tables['daily_equity']=tables['daily_equity'].iloc[1:].reset_index(drop=True)
        elif damage=='native_table':tables.pop('holding_ledger')
        else:audit={'status':'failed'}
        return tables,audit
    monkeypatch.setattr(adapter,'replay',broken)
    with pytest.raises(EvidenceError):run(ledger,adapter,root)
    progress=session.task_progress(ledger)
    assert progress['N']==0 and progress['M']==1 and not progress['ready']


def test_second_required_cohort_does_not_add_candidate_and_must_finish(tmp_path,monkeypatch):
    ledger,adapter,root=campaign_case(tmp_path,monkeypatch)
    run(ledger,adapter,root)
    shorter=deepcopy(adapter)
    shorter.quotes={name:frame.iloc[20:].copy() for name,frame in adapter.quotes.items()}
    execute=runner.execute_account; calls=[]
    def interrupted(*args,**kwargs):
        calls.append(args[3])
        if len(calls)==2:raise RuntimeError('second cohort interrupted')
        return execute(*args,**kwargs)
    monkeypatch.setattr(runner,'execute_account',interrupted)
    with pytest.raises(RuntimeError,match='second cohort'):run(ledger,shorter,tmp_path/'shorter')
    progress=session.task_progress(ledger)
    assert len(progress['candidates'])==2 and (progress['N'],progress['M'])==(0,1)
    monkeypatch.setattr(runner,'execute_account',execute)
    run(ledger,shorter,tmp_path/'shorter')
    assert (session.task_progress(ledger)['N'],session.task_progress(ledger)['M'])==(1,1)


def archive_fixture_refs(refs, root):
    root.mkdir()
    for ref in refs:
        source=Path(ref['path']); destination=root/ref['sha256']
        if not destination.exists():destination.write_bytes(source.read_bytes())


def fixture_resolver(archive):
    def resolve(ref, workspace):
        local=Path(workspace)/ref['path']
        result=local if local.is_file() else archive/ref['sha256']
        if not result.exists() or file_hash(result)!=ref['sha256']:
            raise EvidenceError('archive','evidence missing or changed')
        return result
    return resolve


def test_archived_campaign_recovers_books_in_new_workspace_with_frozen_paths(tmp_path,monkeypatch):
    import quant_research.adapters.central as central
    from quant_research.continuity.delivery import progress
    original=tmp_path/'original'
    ledger,adapter,root=campaign_case(original,monkeypatch)
    run(ledger,adapter,root);review_all(ledger)
    body,_,_=session.load_session(ledger);state=ledger.status()['state']
    before=progress(body,state,original)
    archive=tmp_path/'objects';archive_fixture_refs(before['evidence_refs'],archive)
    original.rename(tmp_path/'retired')
    fresh=tmp_path/'fresh';fresh.mkdir()
    monkeypatch.setattr(central,'resolve_evidence',fixture_resolver(archive))
    after=progress(body,state,fresh)
    assert (after['N'],after['M'],after['R'])==(1,1,1)
    assert after['candidates']==before['candidates']
    assert after['evidence_refs']==before['evidence_refs']
    assert not original.exists()
    assert list((fresh/'artifacts/research-sessions/campaign-round/readback').rglob('manifest.json'))


@pytest.mark.parametrize('damage',['table','account_root'])
def test_existing_corrupt_account_is_not_silently_restored_or_dropped(tmp_path,monkeypatch,damage):
    import quant_research.adapters.central as central
    from quant_research.continuity.delivery import progress
    ledger,adapter,root=campaign_case(tmp_path/'original',monkeypatch)
    run(ledger,adapter,root);review_all(ledger)
    body,_,_=session.load_session(ledger);state=ledger.status()['state']
    before=progress(body,state,ledger.workspace)
    archive=tmp_path/'objects';archive_fixture_refs(before['evidence_refs'],archive)
    spec=body['comparisons'][0]
    # Preserve the damaged original for diagnosis; NAS must not mask the gap.
    table=Path(spec['account_root'])/'accounts'/spec['accounts']['candidate']['account_id']/'daily_equity.parquet'
    missing=table if damage=='table' else Path(spec['account_root'])
    missing.rename(missing.with_suffix('.preserved'))
    monkeypatch.setattr(central,'resolve_evidence',fixture_resolver(archive))
    after=progress(body,state,ledger.workspace)
    assert (after['N'],after['M'],after['R'])==(0,1,0)
    assert after['candidates'][0]['errors'] or after['candidates'][0]['missing_roles']
    assert not missing.exists()


def test_two_partial_reviews_restore_all_observed_books_after_retirement(tmp_path,monkeypatch):
    import quant_research.adapters.central as central
    from quant_research.continuity.delivery import progress
    original=tmp_path/'original'
    ledger,adapter,root=campaign_case(original,monkeypatch)
    execute=runner.execute_account
    for stop in (2,3):
        calls=[]
        def interrupted(*args,**kwargs):
            calls.append(args[3])
            if len(calls)==stop:raise RuntimeError('next native account interrupted')
            return execute(*args,**kwargs)
        monkeypatch.setattr(runner,'execute_account',interrupted)
        with pytest.raises(RuntimeError,match='next native'):run(ledger,adapter,root)
        body,_,_=session.load_session(ledger);spec=body['comparisons'][0]
        failure=[row for row in body['deliveries'] if row.get('comparison_id')==spec['comparison_id']][-1]
        report=original/f'partial-{stop}.md';report.write_text('Review all currently saved native accounts; comparison remains incomplete.',encoding='utf-8')
        ref=session.economic_review(ledger,comparison_id=spec['comparison_id'],report_ref=session.reference(report),
            analysis={name:'Partial actual fixture '+name for name in ANALYSIS_FIELDS},
            evidence_refs=[failure['result_ref'],spec['plan_ref'],spec['workload_ref']],output=original/f'partial-{stop}.json')
        session.record_delivery(ledger,item_id=f'partial-review-{stop}',comparison_id=spec['comparison_id'],
            classification='new',status='blocked',result_ref=failure['result_ref'],economic_review_ref=ref)
    body,_,_=session.load_session(ledger);state=ledger.status()['state']
    before=progress(body,state,original)
    assert (before['N'],before['M'],before['R'])==(0,1,1)
    assert len(list((Path(spec['account_root'])/'accounts').glob('*/manifest.json')))==2
    archive=tmp_path/'objects';archive_fixture_refs(before['evidence_refs'],archive)
    original.rename(tmp_path/'retired')
    fresh=tmp_path/'fresh';fresh.mkdir()
    monkeypatch.setattr(central,'resolve_evidence',fixture_resolver(archive))
    after=progress(body,state,fresh)
    assert (after['N'],after['M'],after['R'])==(0,1,1)
    assert after['candidates']==before['candidates']
    assert len(list((fresh/'artifacts/research-sessions/campaign-round/readback').rglob('manifest.json')))==2


def test_real_nonalias_base_identity_reaches_bound_pool_only_in_continuity_mode(tmp_path, monkeypatch):
    """Use prepare_base's actual nonalias NI, then test the parent transport brake."""
    import quant_research.continuity.provider_binding as transport
    from quant_research.continuity.campaign_delivery import prepare_base
    from quant_research.core.experiment import canonical_hash

    ledger, adapter, root = campaign_case(tmp_path, monkeypatch, base='ACTUAL_BASE')
    serial = run(ledger, adapter, root)[0]
    plan = read_json(root/adapter.lane/'plan.json')
    native = {role: {'identity': row['identity'], 'account_id': row['account_id']}
              for role, row in serial['accounts'].items()}
    bases, base_work, aliases = prepare_base(ledger, adapter, plan, adapter.specs[0], native)
    assert bases and not aliases
    work = {role: {'identity': row['identity']} for role, row in native.items()}
    work.update({role: {**base_work[role]['prepared'], 'identity': row['identity']}
                 for role, row in bases.items()})
    base_provider = plan['delivery_contract']['base_provider']
    base_role = next(iter(bases))
    native_role = next(iter(native))
    base_identity = bases[base_role]['identity']
    runtime = {key: value for key, value in base_identity['computation_files'].items()
               if key != 'provider'}
    assert base_identity['computation_files'] == {
        **runtime, 'provider': canonical_hash(base_provider)}
    assert all(canonical_hash(row['identity']) not in
               {canonical_hash(n['identity']) for n in native.values()} for row in bases.values())

    class ReachedPool(Exception):
        pass

    class Pool:
        calls = 0
        def run(self, job_refs, *, validate, pilot, resume_ref=None):
            self.calls += 1
            assert resume_ref is None
            assert not pilot and len(job_refs) == len({canonical_hash(row['identity'])
                                                       for row in work.values()})
            raise ReachedPool

    provider_pool = Pool()
    job_refs = {}
    for index, (role, row) in enumerate(work.items()):
        is_base = role.startswith('base:')
        job = {'computation_mode': 'continuity' if is_base else 'native',
               'request': {'account_cache': None, 'runtime': runtime},
               'provider': base_provider,
               'scenarios': [{'expected_identity': row['identity']}]}
        path = tmp_path/f'parent-job-{index}.json'
        write_json(path, job)
        job_refs[role] = transport.reference(path)

    def attempt(refs):
        inventory = {'comparisons': {'original-comparison': {'jobs': refs}}}
        monkeypatch.setattr(transport, 'require_binding',
                            lambda *_args, **_kwargs: ({'pilot': False}, provider_pool, inventory))
        return transport.campaign_accounts({}, {'purpose': 'engineering_fixture'}, tmp_path,
            'original-comparison', work, RunStore(tmp_path/'bound-cache'),
            tmp_path/'bound-output', account_cache=None)

    with pytest.raises(ReachedPool):
        attempt(job_refs)
    assert provider_pool.calls == 1

    def changed(role, update):
        value = read_json(job_refs[role]['path'])
        update(value)
        path = tmp_path/f'bad-parent-job-{role.replace(":", "-")}-{len(list(tmp_path.glob("bad-parent-job-*")))}.json'
        write_json(path, value)
        refs = dict(job_refs)
        refs[role] = transport.reference(path)
        return refs

    with pytest.raises(EvidenceError, match='continuity identity'):
        attempt(changed(native_role, lambda value: value.update(computation_mode='continuity')))
    with pytest.raises(EvidenceError, match='native mode cannot replace'):
        attempt(changed(base_role, lambda value: value.update(computation_mode='native')))
    with pytest.raises(EvidenceError, match='continuity identity'):
        attempt(changed(base_role, lambda value: value['provider'].update(config={'different': True})))
    missing = dict(job_refs); missing.pop(base_role)
    with pytest.raises(EvidenceError, match='controls and true Base'):
        attempt(missing)
    assert provider_pool.calls == 1
