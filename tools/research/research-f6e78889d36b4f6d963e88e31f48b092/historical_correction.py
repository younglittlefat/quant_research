"""Append a sourced AER242-04 reflection correction without rewriting frozen evidence."""
from pathlib import Path
import json

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

root = Path.cwd().resolve()
run = 'research-f6e78889d36b4f6d963e88e31f48b092'
report = root / 'reports' / run
art = root / 'artifacts/research-sessions' / run
trial = read_json(art / 'active-designs.json')['definitions'][3]['trial_id']
addendum = report / 'candidates/AER242-04/historical-comparison-correction.md'
review = report / 'candidates/AER242-04/review.md'
strong = report / 'receipts/strong-reference-summary.json'
old_book = art / 'strong-readback/AER240-05/development-review.json'
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=root)
with session.session_scope(ledger) as timer, timer.stage('historical_comparison_correction'):
    previous = ledger.status()['state']['trials'][trial]['reflection']
    previous_refs = previous.get('learning_refs', [])
    refs = previous_refs + [session.reference(p) for p in (addendum, review, strong, old_book)]
    correction = (
        'Correct AER240-05 historical comparator: old information fixed 70/30 mainland/Hang Seng '
        'lost to its own old matched mainland control in normal/cost/T+2, but lost to actual Base '
        'only in normal/T+2; it beat Base by about 0.305 percentage point in cost. '
        'Old matched is a different native account from AER242-04 matched. '
        'AER242-04 itself has only one target/effective event versus its necessary control, '
        'and its cost scenario loses that control; no qualification or deployment claim follows. '
        'The frozen definition, original review and accounts remain unchanged; see sourced addendum.'
    )
    payload = {**previous, 'trial_id': trial,
               'observed': correction,
               'explanation': correction,
               'memory_application': correction + ' Original review retained by SHA for provenance.',
               'failure_boundary': correction,
               'next_action': 'Preserve the original exposed-window evidence; reopen only on a prespecified independent cohort with sufficient distinct events, three-scenario control/Base improvement, PIT and capacity checks.',
               'learning_refs': refs}
    outcome = ledger.reflect(payload)
    write_json(report / 'candidates/AER242-04/historical-correction-receipt.json', {
        'trial_id': trial, 'addendum_ref': session.reference(addendum),
        'original_review_ref': session.reference(review),
        'old_account_summary_ref': session.reference(old_book),
        'strong_summary_ref': session.reference(strong),
        'central_reflection_revision': outcome.get('revision') if isinstance(outcome, dict) else None,
        'scope': 'Append-only correction of an old-comparator sentence; no frozen design, account, review, or result rewrite.'})
print(json.dumps({'trial_id': trial, 'corrected': True}, ensure_ascii=False))
