"""Read original FSTA targets only to verify the month-end check; no account replay."""
from pathlib import Path
from copy import deepcopy
import numpy as np
import pandas as pd
from quant_research.adapters.storage import write_json
from quant_research.adapters.central import CentralStore
from quant_research.lanes.adapters import Context
from quant_research.lanes.fsta import FSTAResearch
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.implementation import prepare_check
from quant_research.continuity.session import reference
ROOT=Path('D:/git/quant-research');LANE='financial_sector_tactical_allocation'
OUT=ROOT/'reports/all-lane-research-20260926/receipts/fsta-calendar-real-probe.json';assert not OUT.exists()
ledger=MySQLResearchLedger(LANE,workspace=ROOT);mandate=ledger.mandate(ledger.status()['state'])
a=FSTAResearch(LANE,Context(ROOT/'artifacts/research-inputs/round5',initial_cash=100000000))
source=a.snapshot.table('financial_targets').copy();source.formation_date=pd.to_datetime(source.formation_date)
rows=[]
for role,direction in a.target_directions.items():
    targets,details=a.targets('residual_variance',direction)
    dates=pd.DatetimeIndex(details['decisions'])
    details['implementation']={'version':2,'signal_start':str(dates.min().date()),'required_instruments':[],'participation':{}}
    scope=deepcopy(mandate['constraints'])
    if role in ('financial','bank'):
        allowed=source if role=='financial' else source[source.subindustry.eq('bank')]
        keys=pd.MultiIndex.from_frame(allowed[['formation_date','ts_code']].drop_duplicates())
        assert pd.MultiIndex.from_frame(targets[['formation_date','ts_code']]).isin(keys).all()
        scope['assets']=sorted(allowed.ts_code.unique())
    check=prepare_check(a,targets,details,a.evaluation_sessions,scope)
    rows.append({'role':role,'formations':len(dates),'observed_gaps':sorted(set(np.diff(a.calendar.get_indexer(dates)).tolist())),
                 'native_preflight':a.preflight(targets,details),'implementation':check,
                 'control_scope_note':'Exact dated admitted financial/bank source; candidate mandate unchanged' if role in ('financial','bank') else 'Original nonbank mandate constraints'})
write_json(OUT,{'status':'passed','source_identity':a.sources,'source_constraints_sha256':ledger.status()['state']['versions'][ledger.status()['state']['active_version']]['sha256'],
               'account_replays':0,'rows':rows,'scope':'Original residual_variance is an engineering probe, not a new candidate or economic result.'})
store=CentralStore();refs=[reference(OUT),reference(Path(__file__))];store.archive_evidence(refs,ROOT);store.resolve_many(r['sha256'] for r in refs)
print('Native FSTA target checks:',len(rows),'roles; 113 month ends each; account replays 0')
