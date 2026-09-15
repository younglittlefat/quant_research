"""Source169: freeze complete source fields and prepare the actual Base first."""
from copy import deepcopy
from pathlib import Path
import json
import shutil
import subprocess
import time
import traceback
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_capacity_source import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-capacity-input-source-v1'; PREP = ROOT/'artifacts/aer-capacity-input-preparation-v1'
RECOVERY = ROOT/'artifacts/aer-capacity-input-inventory-recovery-v1'
BEFORE = '2f5956bb9328102590da2cec35e1d1abc5d57b4c6aebcf1be32d3f07cf4bb761'
PARENT = '05dd381444e494cf5bba77a555d050b846f694c4'
TRIAL = 'AER-INDUSTRIAL-CAPACITY-INPUT-SOURCE-169'; DIRECTION = 'nbs-industrial-capacity-actual-daily-input'
OLD_DIRECTION = 'nbs-industrial-capacity-clock-alias-source'
SECONDS = 600; CAP = 300*1024**2; EXTRA_STORAGE = 256*1024**2
PERIODS = [f'{y}Q{q}' for y in range(2021, 2027) for q in range(1, 5) if (y, q) <= (2026, 2)]
FIELDS = [f'row_{i:02}_{suffix}' for i in range(1, 20) for suffix in ['quarter_pct', 'quarter_yoy_pp']]
ADMITTED_FIELDS = FIELDS[2:]
CODE = ['tools/aer_capacity_input_source.py', 'tools/aer_capacity_input_prepare.py', 'tools/aer_safe_input_prepare.py',
    'tools/aer_capacity_source.py', 'tools/aer_household_survey_source.py', 'tools/aer_energy_output_source.py', 'tools/aer_treasury_calendar_source.py',
    'docs/adaptive-etf-capacity-input-source.md']


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT); before = l.status(); state = before['state']; h = l.handoff(compact=True)
    assert before['sha256'] == BEFORE and h['mode'] == 'waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 216
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == PARENT and not OUT.exists() and not PREP.exists()
    recovery = ref(RECOVERY/'artifact_bundle.json'); assert recovery['sha256'] == 'e43cd758195a77247cd243793c438b22d558429939f6773029abbdea639689bd'
    assert read_json(RECOVERY/'lane-after-failed-preflight.json') == before
    for name, obj in read_json(s.resolve(recovery['sha256']))['files'].items(): assert (RECOVERY/name).read_bytes() == s.resolve(obj['sha256']).read_bytes()
    prior = read_json(ROOT/'reports/aer-capacity-clock-review.json'); assert prior['ledger_sha256'] == BEFORE
    assert s.get('history_review', prior['history_review_key']) == (prior['central_body'], prior['history_review_revision'])
    pm = read_json(s.resolve('d6c4e41713816d45301e54735035726e8c7e63f84c3e943dcc88ae623848932f'))['files']
    accepted = read_json(s.resolve(pm['validation.json']['sha256'])); assert accepted['git_head'] == PARENT and accepted['ledger_sha256'] == BEFORE and accepted['git_clean']
    sources = {'market164': state['trials']['AER-HOUSEHOLD-INPUT-RECOVERY-164']['outcome']['evidence_refs'][0],
        'source167': prior['readback']['source167_ref'], 'source168': prior['source_ref'], 'review167': prior['readback']['review167_ref'], 'review168': prior['review_ref']}
    assert sources['market164']['sha256'] == 'afa30e12a2c3dedb4660e3580c4eeb1ac83cd293accd4ec836bc1d47a14334bc'
    manifests = {k: read_json(s.resolve(obj['sha256']))['files'] for k, obj in sources.items()}
    market = read_json(s.resolve(manifests['market164']['market-validation.json']['sha256']))
    selections = {'market150': {n: o for n, o in manifests['market164'].items() if n.startswith('inputs/market150/')},
        'source167': {n: o for n, o in manifests['source167'].items() if n.startswith('raw/') or n.startswith('reused/source166/raw/')},
        'source168': {n: o for n, o in manifests['source168'].items() if n.startswith('raw/')},
        'review167': {n: manifests['review167'][n] for n in ['readback.json', 'period-panel.json', 'original-review.json', 'original-statistics.json']},
        'review168': {n: manifests['review168'][n] for n in ['readback.json', 'clock-inventory.json']}}
    assert len(selections['market150']) == 565 and sum(o['byte_size'] for o in selections['market150'].values()) == 193932447
    assert len(selections['source167']) == 175 and len(selections['source168']) == 14 and sum(len(v) for v in selections.values()) == 760
    target_obj = next(o for o in selections['market150'].values() if o['sha256'] == 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225')
    targets = pd.read_parquet(s.resolve(target_obj['sha256'])); dates = pd.to_datetime(targets.formation_date)
    window = {'start': dates.min().strftime('%Y-%m-%d'), 'end': dates.max().strftime('%Y-%m-%d')}
    assert window == {'start': '2021-07-01', 'end': '2026-07-16'} and len(dates) == 1222 and targets.shape[1] == 45
    panel = read_json(s.resolve(selections['review167']['period-panel.json']['sha256']))['periods']
    clocks = read_json(s.resolve(selections['review168']['clock-inventory.json']['sha256']))['periods']; assert [r['period'] for r in clocks] == PERIODS
    originals = []
    for r in clocks:
        group = next(k for k in ['source167', 'source168'] if sources[k]['sha256'] == r['source_bundle']['sha256'])
        primary = Path(r['fields_from_original_source167']).as_posix(); clock = Path(r['source_folder']).as_posix()
        assert primary+'/response.body' in selections['source167'] and clock+'/response.body' in selections[group]
        originals.append({'period': r['period'], 'primary_group': 'source167', 'primary_folder': primary, 'clock_group': group, 'clock_folder': clock, 'own_page_clock': r['own_page_clock'], 'original_inventory_entry': r})
    registry = []
    for i, row in enumerate(panel['2021Q1']['numbers'], 1):
        variants = sorted({panel[p]['numbers'][i-1][0] for p in PERIODS}); assert len(variants) == (2 if i == 1 else 1)
        assert all(len(panel[p]['numbers'][i-1]) == (3 if p.endswith('Q1') else 5) for p in PERIODS)
        registry.append({'numeric_row': i, 'field_prefix': f'row_{i:02}', 'label_variants': variants, 'stable_literal_label': row[0] if i > 1 else None,
            'quarter_unit': 'percent', 'quarter_yoy_unit': 'percentage_point', 'conditionally_admitted': i > 1,
            'scope': 'Original reported same-industry quarter values and published year-over-year change; no constant population or physical capacity assertion.' if i > 1 else 'Literal total row retained as original observation only; changing labels are not normalized or admitted as one economic input.'})
    assert len(registry) == 19 and len(FIELDS) == 38 and len(ADMITTED_FIELDS) == 36
    old = deepcopy(l.mandate(state)); assert state['used']['trials'] == old['budget']['trials'] == 168 and state['used']['attempts'] == old['budget']['attempts'] == 167
    assert old['plan_allocation'] == {'engineering': 143, 'research': 25} and h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['data_calls'] == 0
    assert h['budget_remaining']['storage_bytes']+EXTRA_STORAGE >= CAP
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1; mandate['budget']['storage_bytes'] += EXTRA_STORAGE; mandate['plan_allocation']['engineering'] += 1
    mandate['requirements_ref'] = ref(ROOT/CODE[-1]); PREP.mkdir()
    write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h); write_json(PREP/'mandate.json', mandate)
    pf = {'inventory_recovery_ref': recovery, 'sources': sources, 'selections': selections, 'market': market, 'originals': originals, 'field_registry': registry, 'raw_quarter_fields': FIELDS,
        'admitted_quarter_fields': ADMITTED_FIELDS, 'actual_window': window, 'original_target_ref': target_obj, 'source168_record': prior, 'source168_post': accepted,
        'code_refs': {n: ref(ROOT/n) for n in CODE}, 'git_parent': PARENT,
        'tracked_source_hashes': {n: file_hash(ROOT/n) for n in subprocess.check_output(['git', 'ls-files', 'src'], cwd=ROOT, text=True).splitlines()}}
    write_json(PREP/'preflight.json', pf)
    write_json(PREP/'continuation-notes.json', {'previous_goal_turn': 'Progress: Source168 completed exact clock repair, all22 own-page clocks and 05dd381 accepted post. No verified process remains live.',
        'read_only_rough_edges': ['Initial PowerShell rg tools/aer_household_input*.py literal wildcard path produced OS error123; corrected to rg -g filename patterns and explicit reads. No lane/input/execution mutation.', 'Combined long source reads were display-truncated; exact market(), daily view, recovery and audit sections reread before implementation.'],
        'skill_scope': 'Routine existing-lane input preparation; no generic quant library, delegation, new engine or browser used.'})
    for name in CODE:
        p = PREP/'code'/name; p.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, p)
    prep = s.freeze_tree(PREP); memory = state['trials']['AER-INDUSTRIAL-CAPACITY-CLOCK-SOURCE-168']['reflection']['memory_application']
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check', 'window': window,
        'resources': {'seconds': float(SECONDS), 'data_calls': 0, 'storage_bytes': CAP},
        'expected': 'All actual Base inputs and latest original quarter observations are computable before economic design, with precise field admission and distinct retained-page/capture views.',
        'falsifier': 'Any raw field/clock mismatch, missing/stale input, changed stable literal industry label, permission or actual Base parity failure blocks declared qualification.',
        'diagnostic_question': 'Can the complete real Base and all frozen quarter fields be prepared on every actual formation day, preserving original population, units and version boundaries?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': [*sources.values(), recovery, prep, mandate['requirements_ref']],
        'source_contract': {'periods': PERIODS, 'field_registry': registry, 'raw_quarter_fields': FIELDS, 'admitted_quarter_fields': ADMITTED_FIELDS,
            'max_publication_age_calendar_days': 120, 'cutoff': '23:59 Asia/Shanghai', 'GETs': 0, 'actual_market_members': 565,
            'selection': 'Latest visible REPORT PERIOD, not latest capture event; absent/future/stale values remain NaN with reason. No extra lag, differencing or total/cumulative-field admission.',
            'page_clock': 'Actual own-page or verified same-report alias publication clock, conditional on retained page version.',
            'captured_version_clock': 'Maximum of own publication, primary and clock source capture endings and every valid HTTP Last-Modified; no historical first-vintage assertion.',
            'scope': 'All1444original values retained;38quarter fields projected,36stable-literal industry fields conditionally admitted. Two changing total fields remain raw observations only; cumulative fields remain period-specific original evidence.',
            'candidate_designed': False, 'new_accounts': 0, 'first_vintage_certified': False}}
    assert l.status() == before
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Source167/168 complete originals and clocks permit zero-GET full actual input preparation. Add one engineering plan/attempt and256MiB for760restored members and daily projections; existing time/call ceilings and all old charges/science preserved.'})
    changed = l.status()['state']; directions = deepcopy(state['directions'])
    for d in directions.values():
        if d['status'] in ['active', 'proposed', 'converged_positive']: d['status'] = 'prior_mandate'
    assert changed['directions'] == directions and changed['versions'][:-1] == state['versions']
    for key in ['used', 'trials', 'exposures', 'rounds', 'confirmations']: assert changed[key] == state[key]
    direction = {k: deepcopy(state['directions'][OLD_DIRECTION][k]) for k in ['mechanism', 'scope', 'data_status']}
    direction.update(direction_id=DIRECTION, difference='Same-source complete actual input qualification, not an economic design or retuning.', first_falsifier=plan['falsifier'], priority_reason=plan['expected'],
        memory_query='产能利用率', memory_application=memory, history_refs=plan['data_refs'], reopening={'reason': 'All22 original clocks are independently verified; now prepare explicit original fields and full actual Base before economic proposal.', 'evidence_refs': [prior['source_ref'], prior['review_ref'], prep]})
    l.direction(direction); l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'], 'next_action': 'Restore all frozen inputs, actually prepare full Base, then independently validate fields and both daily version views.'}); l.plan(plan)
    token = l.claim(TRIAL, owner='primary-agent-capacity-input', lease_seconds=900)['token']; started = time.perf_counter(); OUT.mkdir()
    write_json(OUT/'execution.json', {'token': token}); write_json(OUT/'plan.json', plan); shutil.copytree(PREP, OUT/'provenance/preparation')
    try:
        from aer_capacity_input_prepare import execute
        execute(s, pf, plan)
    except Exception as exc:
        error = f'{type(exc).__name__}: {str(exc) or "No exception message"}'
        write_json(OUT/'execution-failure.json', {'error_type': type(exc).__name__, 'error': error, 'traceback': traceback.format_exc()})
        write_json(OUT/'review.json', {'status': 'blocked_qualification', 'execution_completed': False, 'source_ready_for_development': False, 'candidate_designed': False, 'new_accounts': 0, 'candidate_full_return': None,
            'observed': 'Actual input preparation stopped with preserved error, no candidate or refund.', 'explanation': error, 'memory_application': memory,
            'failure_boundary': 'Preserve every source and old failure; no false full-input qualification.', 'reopen_condition': 'Exact failed stage and frozen code/data independently reviewed before bounded recovery.',
            'next_action': 'Audit preserved execution failure and input evidence; repair only actual defect before any A216 design.'})
    for name, obj in pf['code_refs'].items(): assert file_hash(ROOT/name) == obj['sha256']
    for name, digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/name) == digest
    result = read_json(OUT/'review.json'); bundle = s.freeze_tree(OUT)
    usage = {'seconds': time.perf_counter()-started, 'data_calls': 0, 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]}, usage=usage, reflection={k: result[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    if result['source_ready_for_development']:
        l.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': result['explanation'], 'failure_boundary': result['failure_boundary'], 'reopen_condition': result['reopen_condition'], 'next_action': result['next_action']})
    else: l.decide({'mode': 'waiting_data', 'reason': result['explanation'], 'next_action': result['next_action'], 'resume_condition': result['reopen_condition'], 'evidence_refs': [bundle]})
    report = {'result': result, 'evidence_ref': bundle, 'preparation_ref': prep, 'usage': usage, 'handoff': l.handoff(compact=True)}
    p = ROOT/'reports/aer-capacity-input-source.json'; write_json(p, report); obj = s.stage_object(p); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256'], 'source_ready': result['source_ready_for_development']}), flush=True)


if __name__ == '__main__': run()
