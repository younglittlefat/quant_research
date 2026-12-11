"""Freeze and form C2 follow-up close targets; never read results or submit accounts."""
import argparse
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import time

import pandas as pd

from prepare_targets import (ROOT,OUT,REPORT,checked,encoded,bytes_ref,dense,AERETF,
                             keyed,real_scores,run_signal,VaultSpec,D3,E4,CAMPAIGN)
from reentry import apply_reentry
from v1_accounts import archive,load
from ops.backtest_service.admit_research_orders import store_for
from ops.blind_oracle.etf_orders import EngineeringInputs
from ops.blind_oracle.aer_orders import account_market
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_backtest_service.daily import daily_release
from quant_research_backtest_service.protocol import PlanRegistry
from quant_research.core.experiment import canonical_hash
from quant_research_blind_oracle.ledger import Ledger,identity
from quant_research_blind_oracle.anonymizer import blind
from review_accounts import HELPER

FOLLOW=OUT/'followup'
RESTORED=Path('D:/quant-engineering/blind-oracle-r108-20261211/delivery/root-o1-restored/validation')
CONT_MARKET={'sha256':'e5bb768fffea3840076f3680a102000542d3e3b67cbd4a44c43e00dbdedfd939','bytes':23346}
WINDOWS={'early':('2015-01-05','2017-12-29'), 'recent':('2025-01-02','2026-12-07'),
         'continuous':('2018-01-02','2026-12-07')}


def source_plans(store,release,settings,definitions):
    """Select metadata/spec columns only: no feedback, summary, NAV, result or attestation."""
    ledger=Ledger(store)
    fields=('vault','definition','spec','receipt','status')
    projections=','.join("JSON_EXTRACT(body,'$."+f+"')" for f in fields)
    with ledger.transaction() as (sql,_):
        raw=sql(f"SELECT {projections} FROM {ledger.trial} WHERE cid=? AND JSON_UNQUOTE(JSON_EXTRACT(body,'$.vault')) IN ('V3-Early','V3-Recent') ORDER BY id",(CAMPAIGN,)).fetchall()
    rows=[dict(zip(fields,[json.loads(v) for v in row])) for row in raw]
    registry=PlanRegistry([],plan_dir=release/'plans'); sources=[]
    for row in rows:
        if row['definition'] not in definitions: continue
        assert row['status']=='done' and identity(row['spec'])==row['definition']
        run,artifact=row['receipt'].split('/')
        with store.connection() as con,con.cursor() as cur:
            cur.execute(f"SELECT JSON_UNQUOTE(JSON_EXTRACT(body,'$.trial_id')),JSON_UNQUOTE(JSON_EXTRACT(body,'$.definition_sha256')),JSON_UNQUOTE(JSON_EXTRACT(body,'$.plan_sha256')),state FROM {store.prefix}backtest_job WHERE environment=%s AND run_id=%s",(settings['environment'],run))
            trial,digest,plan_sha,state=cur.fetchone()
        plan=registry.get(trial,digest,'research')
        assert state=='succeeded' and canonical_hash(plan)==plan_sha
        admission_ref=plan['execution']['admission_ref']; admission=json.loads(checked(store,admission_ref))
        sources.append(dict(row,run_id=run,artifact_sha256=artifact,plan_sha256=plan_sha,
            admission_ref=admission_ref,formation_ref=admission['formation_ref'],
            strategy_ref=admission['strategy_ref'],market_ref=admission['market_ref']))
    assert len(sources)==6
    return sources


def freeze(store,release,settings):
    FOLLOW.mkdir(parents=True,exist_ok=True)
    initial=json.loads(checked(store,load(REPORT/'freeze-ref.json')))
    original=json.loads(checked(store,initial['sources_ref']))
    defs={s['definition'] for s in original['selected']}
    sources=source_plans(store,release,settings,defs)
    continuous_path=RESTORED/'d-continuous-targets.json'
    continuous_ref=bytes_ref(continuous_path.read_bytes())
    assert checked(store,continuous_ref)==continuous_path.read_bytes()
    continuous=json.loads(continuous_path.read_bytes())
    assert continuous['campaign_id']==CAMPAIGN
    assert {x['definition'] for x in continuous['finalists']}==defs
    top=json.loads(checked(store,load(REPORT/'top-three-ref.json')))
    assert top['finalists']==['R06','R02','R04']
    paths=[Path(__file__).resolve(),Path(__file__).resolve().with_name('reentry.py'),REPORT/'followup-design.md',
           ROOT/'ops/blind_oracle/aer_orders.py',ROOT/'src/quant_research_blind_oracle/adapters/market.py',
           ROOT/'src/quant_research_blind_oracle/adapters/trend_etf.py',ROOT/'src/quant_research_blind_oracle/sandbox.py']
    code={p.relative_to(ROOT).as_posix():archive_approved_bytes(store,p.read_bytes()) for p in paths}
    frozen=dict(schema='qr-r109-c2-followup-freeze-v1',frozen_at=datetime.now(timezone.utc).isoformat(),
        top_three_ref=load(REPORT/'top-three-ref.json'),active_targets_ref=json.loads(checked(store,load(REPORT/'r06-close-only-ref.json')))['target_ref'],
        source_spec_ref=initial['sources_ref'],sources=sources,continuous_original_ref=continuous_ref,
        continuous_market_ref=CONT_MARKET,windows=WINDOWS,continuous_account_start='2020-01-02',
        selected=top['finalists'],code=code,execution_owner='O1',accounts_submitted=0,results_read=False)
    ref=archive(store,FOLLOW/'freeze.json',frozen); (REPORT/'followup-freeze-ref.json').write_bytes(encoded(ref))
    print(json.dumps({'freeze_ref':ref,'source_target_plans':len(sources)}),flush=True)


class Continuous(AERETF):
    def window(self,vault):
        assert vault.name=='V1'
        return WINDOWS['continuous']


def form(store):
    start=time.perf_counter(); frozen_ref=load(REPORT/'followup-freeze-ref.json')
    frozen=json.loads(checked(store,frozen_ref))
    for path,ref in frozen['code'].items(): assert bytes_ref((ROOT/path).read_bytes())==ref,path
    sources=json.loads(checked(store,frozen['source_spec_ref']))
    v1=json.loads(checked(store,frozen['active_targets_ref']))
    initial_v1=json.loads(checked(store,v1['original_targets_ref']))
    cont=json.loads(checked(store,frozen['continuous_original_ref']))
    acceptance=load(ROOT/'reports/blind-oracle-r108-20261211/r108d-root-acceptance.json')
    key=Path(acceptance['key_file']).read_bytes()
    assert keyed(key,'identity',CAMPAIGN).hex()==sources['config']['key_id']
    seed=keyed(key,'campaign',CAMPAIGN); windows={}
    for name,bounds in WINDOWS.items():
        clock=time.perf_counter()
        vault=VaultSpec('V1','contaminated_retest') if name=='continuous' else VaultSpec('V3-Early' if name=='early' else 'V3-Recent','contaminated_retest',view='original' if name=='early' else '')
        adapter=Continuous() if name=='continuous' else AERETF()
        codes=tuple(sorted(adapter.universe(CAMPAIGN,vault)))
        raw=adapter.features(CAMPAIGN,vault,codes,seed)
        tensor,order=blind({k:raw[k] for k in sources['config']['features']},codes,seed)
        days=list(adapter._session.last[0].index); assert (days[0],days[-1])==tuple(bounds)
        grids={}; evidence={}; q=None
        for item in sources['selected']:
            label='D3' if item['definition']==D3 else 'E4' if item['definition']==E4 else 'P'
            canary=int.from_bytes(keyed(seed,'canary',item['definition'])[:8],'big')
            scores=real_scores(run_signal(item['spec']['signal_code'],tensor,canary),order)
            target=adapter.target_weights(CAMPAIGN,vault,codes,scores,item['spec']['construction'],base_policy='broad_liquid_20')
            grids[label]=target.grid
            if 'base' in grids: assert grids['base']==target.base
            grids['base']=target.base
            if label=='P': q={d:{s:float(scores[days.index(d),j]) for j,s in enumerate(codes)} for d in target.grid}
            if name=='continuous':
                prior,=[r for r in cont['finalists'] if r['definition']==item['definition']]
                for role,grid in [('candidate',target.grid),('base',target.base)]:
                    assert {d:w for d,w in grid.items() if d>='2020-01-02'}==prior['roles'][role]
                for d,w in initial_v1['grids'][label if label!='P' else 'D3'].items():
                    if label!='P': assert target.grid[d]==w
                evidence[label]=dict(continuous_original_ref=frozen['continuous_original_ref'],all_account_events_exact=True)
            else:
                src,=[r for r in frozen['sources'] if r['definition']==item['definition'] and r['vault']==vault.name]
                admission=json.loads(checked(store,src['admission_ref']))
                formation,frames=HELPER.read_frozen_targets(store,admission)
                for role,grid in [('candidate',target.grid),('base',target.base)]:
                    pd.testing.assert_frame_equal(dense(grid,frames[role].index,frames[role].columns),frames[role],check_exact=True,check_dtype=False,check_names=False)
                    events=HELPER.read_parquet_ref(store,formation['roles'][role]['formation_receipt']['ref'])
                    assert set(pd.to_datetime(events.loc[events.risk_ready,'formation_date']))=={pd.Timestamp(d) for d in grid}
                evidence[label]=dict(admission_ref=src['admission_ref'],formation_ref=src['formation_ref'],target_exact=True,event_exact=True)
        assert q is not None
        traces={}; starting_states={}
        cutoff='2020-01-02' if name=='continuous' else days[0]
        for cid in frozen['selected']:
            grids[cid],traces[cid]=apply_reentry(grids['D3'],q,cid)
            before=[r for r in traces[cid] if r['day']<cutoff]
            after=[r for r in traces[cid] if r['day']>=cutoff]
            starting_states[cid]=dict(last_pre_account_event=before[-1] if before else None,
                first_in_account_event=after[0] if after else None,account_initial_positions={},account_initial_cash=50000,
                inherits_signal_state=bool(before),inherits_account_positions=False)
            if name=='continuous':
                for d,w in v1['grids'][cid].items(): assert grids[cid][d]==w
        if name=='continuous':
            for d,row in initial_v1['parent_q'].items(): assert q[d]==row
        account_days=[d for d in days if d>=cutoff]
        account_grids={k:{d:w for d,w in g.items() if d>=cutoff} for k,g in grids.items() if k!='P'}
        market_ref=CONT_MARKET if name=='continuous' else next(r['market_ref'] for r in frozen['sources'] if r['definition']==D3 and r['vault']==vault.name)
        market=json.loads(checked(store,market_ref)); assert market['sessions']==account_days
        folder=FOLLOW/name; folder.mkdir(parents=True,exist_ok=True)
        inputs=EngineeringInputs(folder); account=account_market(inputs,market,account_days,list(codes))
        market_account_ref=archive(store,folder/'market-account.json',account)
        window=dict(signal_window=list(bounds),account_window=[account_days[0],account_days[-1]],sessions=account_days,
            codes=list(codes),grids=account_grids,full_signal_grids={k:g for k,g in grids.items() if k!='P'},
            traces=traces,parent_q=q,initial_states=starting_states,source_parity=evidence,
            market_ref=market_ref,market_account_ref=market_account_ref,window_machine_seconds=time.perf_counter()-clock,
            original_v1_prefix_exact=name=='continuous',new_accounts=0,returns_read=False,
            first_formation={k:next(iter(g)) for k,g in account_grids.items()},
            startup_cash_sessions={k:account_days.index(next(iter(g))) for k,g in account_grids.items()})
        ref=archive(store,folder/'targets.json',window); windows[name]=dict(targets_ref=ref,market_ref=market_ref,market_account_ref=market_account_ref,
            sessions=len(account_days),formations={k:len(g) for k,g in account_grids.items()},
            first_formation=window['first_formation'],startup_cash_sessions=window['startup_cash_sessions'],
            machine_seconds=window['window_machine_seconds'])
        print(json.dumps({'window':name,**windows[name]}),flush=True)
    handoff=dict(schema='qr-r109-c2-followup-handoff-v1',freeze_ref=frozen_ref,selected=frozen['selected'],
        definitions=[d for d in v1['definitions'] if d['candidate_id'] in frozen['selected']],windows=windows,
        exposure='contaminated_retest',source_account_initial_cash=50000,execution_owner='O1',
        new_accounts=0,returns_read=False,total_machine_seconds=time.perf_counter()-start,
        completed_at=datetime.now(timezone.utc).isoformat())
    ref=archive(store,FOLLOW/'handoff.json',handoff); (REPORT/'followup-handoff-ref.json').write_bytes(encoded(ref))
    print(json.dumps({'handoff_ref':ref,'new_accounts':0,'returns_read':False}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=['freeze','form'])
    args=parser.parse_args(); release=daily_release(); settings=load(release/'installation.json'); store=store_for(settings)
    if args.action=='freeze': freeze(store,release,settings)
    else: form(store)
