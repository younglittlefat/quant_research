"""Preserve the entry documents and inspect current central contracts."""
from pathlib import Path
from quant_research.adapters.storage import ResearchTiming, write_json
from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-efficiency-round10'
OUT = ROOT/'reports'/RUN
assert not (OUT/'entry.json').exists()
timer = ResearchTiming(ROOT/'artifacts'/RUN/'timing.jsonl', run_id=RUN, lane='cross_lane')
timer.start_task()
span = timer.start_stage('engineering_and_serial_research')
store = CentralStore()
refs = [reference(ROOT/p) for p in ('AGENTS.md', 'docs/README.md',
    'docs/research-efficiency-usage.md', '.agents/skills/continuous-lane-research/SKILL.md')]
counts = store.archive_evidence(refs, ROOT)
lanes = {}
for lane in ('trend_following','bank_fire_cashflow','adaptive_etf_rotation','equity_market_neutral','financial_sector_tailwind'):
    try:
        ledger = MySQLResearchLedger(lane, workspace=ROOT)
        state = ledger.status()['state']; mandate = ledger.mandate(state)
        lanes[lane] = {'constraints':mandate['constraints'], 'purpose':mandate['purpose'],
            'next_round':state['last_round']+1, 'lease':state['lease'],
            'pending':{k:t['status'] for k,t in state['trials'].items() if t['status'] in ('planned','running','retryable')}}
    except Exception as exc:
        lanes[lane] = {'error':str(exc)}
write_json(OUT/'entry.json', {'source_commit':'cd6f0f0','preserved_refs':refs,
    'archive_counts':counts,'lanes':lanes,'parent_span':span,
    'clock_note':'Initial reading and worktree setup before this timer are unmeasured.'})
store.archive_evidence([reference(OUT/'entry.json')],ROOT)
print(lanes, flush=True)
