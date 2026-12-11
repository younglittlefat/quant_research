"""Preserve R03, freeze Root-approved R06, and inspect only its formation targets."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time

from prepare_targets import ROOT, OUT, REPORT, D3, checked, encoded, bytes_ref, save, dense
from reentry import apply_reentry
from ops.backtest_service.admit_research_orders import store_for
from quant_research.adapters.central import installed_publications
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.ledger import identity
import pandas as pd

ACTIVE = ('R01','R02','R04','R05','R06')
DEPENDENCIES = (
    'src/quant_research_blind_oracle/adapters/market.py',
    'src/quant_research_blind_oracle/adapters/aer_etf.py',
    'src/quant_research_blind_oracle/adapters/trend_etf.py',
    'src/quant_research_blind_oracle/anonymizer.py',
    'src/quant_research_blind_oracle/sandbox.py',
    'tools/research/blind-oracle-r108-20261211/freeze_abd_continuous_targets.py',
    'tools/research/blind-oracle-r108-20261211/review_accounts.py',
    'tools/research/blind-oracle-r107-20261211/review_a_accounts.py',
    'ops/blind_oracle/aer_orders.py',
)


def freeze(store):
    old_ref=json.loads((REPORT/'freeze-ref.json').read_bytes())
    old=json.loads(checked(store,old_ref))
    close_ref=json.loads((REPORT/'close-only-ref.json').read_bytes())
    close=json.loads(checked(store,close_ref))
    assert close['variants']['R03']['changed_events_vs_d3']==0 and not close['economics_computed']
    code={}
    paths=[Path(__file__).resolve(),Path(__file__).resolve().with_name('reentry.py'),
           Path(__file__).resolve().with_name('test_reentry.py'),REPORT/'r06-amendment.md']
    for path in paths:
        code[path.relative_to(ROOT).as_posix()]=archive_approved_bytes(store,path.read_bytes())
    dependencies={p:archive_approved_bytes(store,(ROOT/p).read_bytes()) for p in DEPENDENCIES}
    spec=dict(parent=D3,rule='successor_after_old_ineligible',
              formation_source=old['sources_ref'],
              implementation_ref=code[Path(__file__).resolve().with_name('reentry.py').relative_to(ROOT).as_posix()],
              contract_ref=code['reports/blind-oracle-r109-20261211/reentry/r06-amendment.md'])
    now=datetime.now(timezone.utc).isoformat()
    frozen=dict(schema='qr-r109-c2-r06-freeze-v1',frozen_at=now,original_freeze_ref=old_ref,
                original_close_only_ref=close_ref,original_targets_ref=close['target_ref'],code=code,
                dependencies=dependencies,dependencies_capture='after original close-only, before R06 formation',
                candidate_id='R06',definition_sha256=identity(spec),spec=spec,
                active_variants=list(ACTIVE),invalid_definitions={'R03':'exact D3 targets; no account rerun'},
                prior_results_visible=installed_publications('adaptive_etf_rotation',now),
                release='Root approved R06 freeze only; no live service registration or submission')
    ref=save(store,'r06-freeze.json',frozen)
    (REPORT/'r06-freeze-ref.json').write_bytes(encoded(ref))
    print(json.dumps({'r06_freeze_ref':ref,'definition_sha256':frozen['definition_sha256']}),flush=True)


def form(store):
    start=time.perf_counter()
    frozen_ref=json.loads((REPORT/'r06-freeze-ref.json').read_bytes())
    frozen=json.loads(checked(store,frozen_ref))
    for rel,ref in {**frozen['code'],**frozen['dependencies']}.items():
        assert bytes_ref((ROOT/rel).read_bytes())==ref,rel
    old=json.loads(checked(store,frozen['original_targets_ref']))
    q,parent=old['parent_q'],old['grids']['D3']
    # Reuse exact original scores, grids and event clocks; no new price-panel work.
    grids={k:old['grids'][k] for k in ('D3','E4','base','R01','R02','R04','R05')}
    grid,trace=apply_reentry(parent,q,'R06')
    grids['R06']=grid
    assert list(grid)==list(parent) and all(grid[d] in ({},parent[d]) for d in parent)
    for v in ('R01','R02','R04','R05'):
        assert apply_reentry(parent,q,v)[0]==grids[v]
    # Every actual prefix; shifted calendars and renamed identities preserve all targets.
    for n in range(1,len(grid)+1):
        prefix=list(grid)[:n]
        assert apply_reentry({d:parent[d] for d in prefix},{d:q[d] for d in prefix},'R06')==({d:grid[d] for d in prefix},trace[:n])
    rename=lambda w:{'x'+s:v for s,v in w.items()}
    shifted=apply_reentry({'shift'+d:rename(w) for d,w in parent.items()},
                          {'shift'+d:rename(w) for d,w in q.items()},'R06')[0]
    assert shifted=={'shift'+d:rename(w) for d,w in grid.items()}
    frames={k:dense(g,pd.to_datetime(old['days']),old['codes']) for k,g in grids.items()}
    pairwise={a+'/'+b:int((frames[a]!=frames[b]).any(axis=1).sum()) for i,a in enumerate(grids) for b in list(grids)[i+1:]}
    stats=dict(changed_events_vs_d3=sum(grid[d]!=parent[d] for d in grid),
               changed_days_vs_d3=pairwise['D3/R06'],cash_events=sum(not w for w in grid.values()),
               restart_admissions={b:sum(r['admitted'] and r['branch']==b for r in trace) for b in ('same','successor')},
               blocked_events={b:sum(r['blocked'] and r['branch']==b for r in trace) for b in ('same','successor')},
               event_sha256=sha256(encoded(grid)).hexdigest(),dense_sha256=sha256(frames['R06'].to_numpy().tobytes()).hexdigest())
    ready=all(pairwise['D3/'+v]>0 for v in ACTIVE) and all(
        not frames[a].equals(frames[b]) for i,a in enumerate(ACTIVE) for b in ACTIVE[i+1:])
    definitions=json.loads(checked(store,json.loads((REPORT/'freeze-ref.json').read_bytes())))['definitions']
    definitions=[d for d in definitions if d['candidate_id'] in ACTIVE]
    definitions.append({k:frozen[k] for k in ('candidate_id','definition_sha256','spec')})
    targets=dict(schema='qr-r109-c2-active-targets-v1',original_targets_ref=frozen['original_targets_ref'],
                 r06_freeze_ref=frozen_ref,days=old['days'],codes=old['codes'],grids=grids,
                 source_evidence=old['source_evidence'],definitions=definitions,
                 original_trace_ref=frozen['original_targets_ref'],r06_trace=trace,
                 active_variants=list(ACTIVE),invalid_definitions=frozen['invalid_definitions'])
    target_ref=save(store,'active-targets.json',targets)
    result=dict(schema='qr-r109-c2-r06-close-only-v1',r06_freeze_ref=frozen_ref,target_ref=target_ref,
                active_variants=list(ACTIVE),r06=stats,pairwise_changed_days=pairwise,
                original_four_unchanged=True,all_85_actual_prefixes_exact=True,
                renamed_shifted_targets_exact=True,ready_for_root_review=ready,
                new_economic_outcomes=False,service_registered=False,
                machine_seconds=time.perf_counter()-start,
                reuse={'original_targets_from_nas':1,'new_price_panel_formations':0,'new_account_computations':0})
    ref=save(store,'r06-close-only.json',result)
    (REPORT/'r06-close-only-ref.json').write_bytes(encoded(ref))
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['freeze','form'])
    args=parser.parse_args()
    store=store_for(json.loads((daily_release()/'installation.json').read_bytes()))
    (freeze if args.action=='freeze' else form)(store)
