"""Record the observed FIRE onboarding failure without erasing central history."""
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger


def main():
    root = Path(__file__).resolve().parents[3]
    receipt = root / 'reports/research-efficiency-round5/receipts/fire-onboarding-block.json'
    if receipt.exists():
        raise SystemExit('Already recorded; inspect the existing receipt before any new action.')
    store = CentralStore()
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=root, store=store)
    run = 'research-45483c7bfbbf429a84db1d2fe63ee8b1'
    body, revision = store.get('research_session', 'bank_fire_cashflow/' + run)
    before = ledger.status()
    state = before['state']
    assert body['status'] == 'active' and body['run_id'] == run
    assert not state['lease'] and not state['trials']
    timer = ResearchTiming(body['timing_path'], run_id=run, lane='bank_fire_cashflow')
    span = 'c583e75bc0034ed78ac5773d07bad801'
    events = timer._read_events()
    started = [e for e in events if e.get('span_id') == span]
    assert started, 'Missing inherited history span; do not invent timing.'
    if not any(e['event'] == 'finished' and e.get('span_id') == span for e in events):
        timer.finish_stage(span, status='blocked', reason='Base provider was initialized before actual execution preflight; no candidate was registered.')
    result = ledger.decide({
        'mode': 'waiting_data',
        'reason': 'Round5 independent acceptance found Base execution preflight incomplete: fixed CNY 50000 and original mandatory Treasury sleeves fail whole-lot feasibility; restored bridge also omits 518880.SH. Earlier init/import-history and unfinished task remain preserved, not validated onboarding.',
        'next_action': 'Use Round6 remediation evidence to resolve the original Base execution contract and exact source/policy bridge, then validate representative delivery before resuming this incomplete research task.',
        'resume_condition': 'Evidence-backed capital/carrier contract within user authorization, complete exact Base adapter preflight and audited representative delivery; preserve 15 historical decisions, original failures and the five-candidate/full-review requirement.'})
    after = ledger.status()
    assert not after['state']['lease'] and not after['state']['trials']
    clock = store.stage_object(Path(body['timing_path']))
    store.register_objects([clock])
    store.resolve(clock['sha256'])
    write_json(receipt, {
        'lane': 'bank_fire_cashflow', 'run_id': run,
        'session_revision': revision, 'task_status': body['status'],
        'before': {k: v for k, v in before.items() if k != 'state'},
        'decision': {k: v for k, v in result.items() if k != 'state'},
        'after': {k: v for k, v in after.items() if k != 'state'},
        'mode': after['state']['mode'], 'lease': None, 'trials': 0,
        'N': 0, 'M': 0, 'R': 0, 'review_rate': None,
        'closed_history_span': span, 'clock_snapshot': clock,
        'first_attempt_failure': 'Parent initially inspected _task_events, which intentionally excludes stage events; missing-span assertion fired before any mutation. Re-read actual clock and used _read_events/finished for the inherited stage.',
        'research_closeout': False,
        'note': 'Preserved init/import-history and incomplete active task. No completion claimed, no successful closeout, no production change. Task clock has not been reset or marked successfully completed.'})
    print({'run_id': run, 'mode': after['state']['mode'], 'trials': 0, 'research_complete': False})


if __name__ == '__main__':
    main()
