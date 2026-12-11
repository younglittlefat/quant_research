"""Freeze R109 C2, then verify close-only targets. Never registers or submits orders."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'tools/research/blind-oracle-r108-20261211'))
from freeze_abd_continuous_targets import panel, dense, bytes_ref, encoded, checked, write_once
from review_accounts import HELPER
from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.adapters.central import installed_publications
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.adapters.aer_etf import AERETF
from quant_research_blind_oracle.anonymizer import keyed, real_scores
from quant_research_blind_oracle.ledger import identity
from quant_research_blind_oracle.sandbox import run_signal
from quant_research_blind_oracle.schema import VaultSpec
from reentry import VARIANTS, apply_reentry

OUT = Path('D:/quant-engineering/blind-oracle-r109-20261211/reentry')
REPORT = ROOT / 'reports/blind-oracle-r109-20261211/reentry'
D3 = 'd1bdfe2c7c09fe0e50ec3c049804749b699cf0226a81d9ca5a378c44ab2e3a47'
E4 = '83f48f5918f6160a45525c90cb3944b7d7a829c851fa6b300a633f1da96671ba'
CAMPAIGN = 'r108d-aer17-exit-recovery'
VAULT = VaultSpec('V1', 'contaminated_retest')


def save(store, name, value):
    raw = encoded(value)
    ref = archive_approved_bytes(store, raw)
    assert checked(store, ref) == raw
    if (OUT / name).exists():
        if (OUT / name).read_bytes() != raw:
            raise ValueError('Cannot overwrite immutable evidence: '+name)
    else:
        write_once(OUT / name, raw)
    return ref


def freeze(store):
    start = time.perf_counter()
    sources = json.loads(Path('D:/agent-data/tmp/r109-c2/sources.json').read_bytes())
    audit = json.loads(checked(store, sources['audit_ref']))
    for item in sources['selected']:
        assert identity(item['spec']) == item['definition']
        original, = [r for r in audit['trials'] if r['id'] == item['id']]
        assert all(original[k] == item[k] for k in item)
    assert {D3, E4} <= {x['definition'] for x in sources['selected']}
    source_ref = save(store, 'sources.json', sources)
    history_path = Path('D:/agent-data/tmp/r109-c2/history-recovery.json')
    history_ref = archive_approved_bytes(store, history_path.read_bytes())
    assert checked(store, history_ref) == history_path.read_bytes()
    now = datetime.now(timezone.utc).isoformat()
    code = {}
    for folder in (Path(__file__).resolve().parent, REPORT):
        for path in sorted(folder.iterdir()):
            if path.suffix in ('.py', '.md'):
                code[path.relative_to(ROOT).as_posix()] = archive_approved_bytes(store, path.read_bytes())
    definitions = []
    for name, rule in VARIANTS.items():
        spec = dict(parent=D3, rule=rule, formation_source=source_ref,
                    implementation_ref=code[Path(__file__).resolve().with_name('reentry.py').relative_to(ROOT).as_posix()],
                    contract_ref=code['reports/blind-oracle-r109-20261211/reentry/design.md'])
        definitions.append(dict(candidate_id=name, definition_sha256=identity(spec), spec=spec,
                                history_class='variant', parent_definition=D3))
    frozen = dict(schema='qr-r109-c2-freeze-v1', frozen_at=now, lane='adaptive_etf_rotation',
                  campaign_id=CAMPAIGN, sources_ref=source_ref, history_search_ref=history_ref,
                  code=code, definitions=definitions, controls={'D3':D3,'E4':E4,'base':'broad_liquid_20'},
                  window=['2018-01-02','2024-12-31'], initial_cash_cny=50000,
                  scenarios=['normal','cost','delay'], release='close-only; root release required before service registration',
                  prior_results_visible=installed_publications('adaptive_etf_rotation',now),
                  universe_coverage_unknown=True, exposure='contaminated_retest',
                  shortlist_order=['normal_v1_net_cagr_desc','definition_sha256_asc'],
                  machine_seconds=time.perf_counter()-start)
    ref = save(store, 'freeze.json', frozen)
    write_once(REPORT/'freeze-ref.json', encoded(ref))
    print(json.dumps({'freeze_ref':ref, 'candidates':definitions},ensure_ascii=False),flush=True)


def form(store, release):
    start = time.perf_counter()
    frozen = json.loads(checked(store,json.loads((REPORT/'freeze-ref.json').read_bytes())))
    for rel, ref in frozen['code'].items():
        if bytes_ref((ROOT/rel).read_bytes()) != ref:
            raise ValueError('Frozen code differs: '+rel)
    sources = json.loads(checked(store,frozen['sources_ref']))
    acceptance=json.loads((ROOT/'reports/blind-oracle-r108-20261211/r108d-root-acceptance.json').read_bytes())
    key=Path(acceptance['key_file']).read_bytes()
    assert keyed(key,'identity',CAMPAIGN).hex()==sources['config']['key_id']
    seed=keyed(key,'campaign',CAMPAIGN)
    adapter=AERETF()
    codes,tensor,order=panel(adapter,CAMPAIGN,seed,sources['config']['features'])
    feature_seconds=time.perf_counter()-start
    days=list(adapter._session.last[0].index)
    assert [days[0],days[-1]]==frozen['window']
    reconstructed, source_evidence, all_scores = {}, {}, {}
    with ServiceClient(release) as client:
        for item in sources['selected']:
            label='D3' if item['definition']==D3 else 'E4' if item['definition']==E4 else 'P'
            canary=int.from_bytes(keyed(seed,'canary',item['definition'])[:8],'big')
            scores=real_scores(run_signal(item['spec']['signal_code'],tensor,canary),order)
            target=adapter.target_weights(CAMPAIGN,VAULT,codes,scores,item['spec']['construction'],base_policy='broad_liquid_20')
            run,artifact=item['receipt'].split('/')
            job=client.status(run)
            receipt=client.verify(run,job['trial_id'],job['definition_sha256'],tables=True,include_plan=True)
            assert receipt['artifact']['sha256']==artifact
            admission=json.loads(checked(store,receipt['verified_plan']['execution']['admission_ref']))
            formation,original=HELPER.read_frozen_targets(store,admission)
            for role,grid in [('candidate',target.grid),('base',target.base),('neighbor',target.neighbor)]:
                frame=original[role]
                pd.testing.assert_frame_equal(dense(grid,frame.index,frame.columns),frame,check_exact=True,check_dtype=False,check_names=False)
                events=HELPER.read_parquet_ref(store,formation['roles'][role]['formation_receipt']['ref'])
                assert set(pd.to_datetime(events.loc[events.risk_ready,'formation_date']))=={pd.Timestamp(d) for d in grid}
            if 'base' in reconstructed:
                assert reconstructed['base']==target.base
            reconstructed[label],reconstructed['base']=target.grid,target.base
            all_scores[label]={d:{c:float(scores[days.index(d),j]) for j,c in enumerate(codes)} for d in target.grid}
            source_evidence[label]=dict(receipt=item['receipt'],formation_ref=admission['formation_ref'],
                                       strategy_ref=admission['strategy_ref'],market_ref=admission['market_ref'],
                                       verified_original_roles=['candidate','base','neighbor'],event_parity=True,dense_exact=True)
            print('original exact: '+label,flush=True)
    grids={k:reconstructed[k] for k in ('D3','E4','base')}
    traces={}
    for variant in VARIANTS:
        grids[variant],traces[variant]=apply_reentry(grids['D3'],all_scores['P'],variant)
    assert apply_reentry(grids['D3'],all_scores['P'],'D3')[0]==grids['D3']
    # Use numeric dense values for behavioral identity, not strategy names or code hashes.
    frames={k:dense(g,pd.to_datetime(days),codes) for k,g in grids.items()}
    stats={}
    for variant, rows in traces.items():
        grid=grids[variant]
        assert list(grid)==list(grids['D3'])
        assert all(grid[d] in ({},grids['D3'][d]) for d in grid)
        stats[variant]=dict(definition_sha256=next(x['definition_sha256'] for x in frozen['definitions'] if x['candidate_id']==variant),
            changed_events_vs_d3=sum(grid[d]!=grids['D3'][d] for d in grid),
            changed_days_vs_d3=int((frames[variant]!=frames['D3']).any(axis=1).sum()),
            cash_events=sum(not w for w in grid.values()),
            restart_admissions={branch:sum(r['admitted'] and r['branch']==branch for r in rows) for branch in ('same','successor')},
            blocked_events={branch:sum(r['blocked'] and r['branch']==branch for r in rows) for branch in ('same','successor')},
            dense_sha256=sha256(frames[variant].to_numpy().tobytes()).hexdigest(),
            event_sha256=sha256(encoded(grid)).hexdigest())
        for n in (1,10,21,42,len(grid)):
            prefix=list(grid)[:n]
            actual=apply_reentry({d:grids['D3'][d] for d in prefix},{d:all_scores['P'][d] for d in prefix},variant)
            assert actual==({d:grid[d] for d in prefix},rows[:n])
    pairwise={a+'/'+b:int((frames[a]!=frames[b]).any(axis=1).sum()) for i,a in enumerate(grids) for b in list(grids)[i+1:]}
    _,parent_trace=apply_reentry(grids['D3'],all_scores['P'],'D3')
    readiness=len({stats[v]['dense_sha256'] for v in VARIANTS})==5 and all(stats[v]['changed_events_vs_d3']>0 for v in VARIANTS)
    targets=dict(schema='qr-r109-c2-targets-v1',freeze_ref=json.loads((REPORT/'freeze-ref.json').read_bytes()),
                 days=days,codes=list(codes),grids=grids,source_evidence=source_evidence,
                 parent_q=all_scores['P'],traces=traces,parent_trace=parent_trace)
    target_ref=save(store,'targets.json',targets)
    result=dict(schema='qr-r109-c2-close-only-v1',freeze_ref=targets['freeze_ref'],target_ref=target_ref,
                source_evidence=source_evidence,sessions=len(days),formation_events=len(grids['D3']),
                parent_cash_events=sum(not w for w in grids['D3'].values()),
                parent_exits=sum(r['parent_exit'] for r in parent_trace),
                parent_reopenings={b:sum(r['parent_reopening'] and r['branch']==b for r in parent_trace) for b in ('same','successor')},
                variants=stats,pairwise_changed_days=pairwise,ready_for_root_review=readiness,
                economics_computed=False,service_registered=False,
                timings={'features_seconds':feature_seconds,'total_seconds':time.perf_counter()-start},
                reuse={'feature_formations':1,'original_receipts_read':3,'new_account_computations':0,
                       'target_state_passes':5,'nas_readback':True,'os_nas_cache':'unknown'},
                limits=['formation identities, not actual fills','fixed AER17 universe_coverage_unknown','historically exposed V1'])
    ref=save(store,'close-only.json',result)
    write_once(REPORT/'close-only-ref.json',encoded(ref))
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['freeze','form'])
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    release=daily_release()
    store=store_for(json.loads((release/'installation.json').read_bytes()))
    (freeze(store) if args.action=='freeze' else form(store,release))
