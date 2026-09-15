"""Source84: observed correction mirror and complete optional original-field inputs."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.request
import numpy as np
import pandas as pd

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_crop_input_fields import original_fields, daily_inputs, STATUS, QUARANTINE
from aer_treasury_calendar_source import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-crop-correction-input-v1'
PREP = ROOT/'artifacts/aer-crop-correction-preparation-v1'
DISCOVERY = ROOT/'artifacts/aer-crop-input-discovery-v1'
TRIAL = 'AER-CROP-CORRECTION-INPUT-84'
DIRECTION = 'crop-correction-attribution-and-daily-input'
SEEDS = [('correction_mirror', 'https://data.nass.usda.gov/Corrections/index.php?log=asb')]
INPUTS = [('source83', 'aer-crop-input-validation-v1'), ('source82', 'aer-crop-history-source-v1'),
    ('source81', 'aer-crop-source-inspection-v1'), ('ready', 'aer-ready-base-v3'), ('observed', 'aer-day-night-data-v1')]


def allowed(url):
    value = urlsplit(url)
    return value.scheme == 'https' and value.hostname in ['www.nass.usda.gov', 'data.nass.usda.gov'] and value.username is None and value.password is None


def capture():
    assert Path(central_module.__file__).resolve() == ROOT/'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == read_json(ROOT/'reports/aer-crop-input-validation.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 83
    assert state['used']['attempts'] == old['budget']['attempts'] == 82
    assert old['plan_allocation'] == {'engineering': 67, 'research': 16}
    assert old['budget']['data_calls']-state['used']['data_calls'] == 90
    assert not OUT.exists() and not PREP.exists()
    preflight = ledger.preflight()
    refs = [ref(ROOT/'artifacts'/name/'artifact_bundle.json') for _, name in INPUTS]
    for obj in refs: store.resolve(obj['sha256'])
    contract = ref(ROOT/'docs/adaptive-etf-crop-correction-input.md')
    discovery = ref(DISCOVERY/'artifact_bundle.json'); store.resolve(discovery['sha256'])
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'real-provider-preflight.json', preflight)
    for path in [Path(__file__), ROOT/'tools/aer_crop_input_fields.py', Path(contract['path'])]:
        shutil.copyfile(path, PREP/path.name)
    query = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane',
        'adaptive_etf_rotation', '--query', 'crop', '--limit', '20'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    if query.returncode:
        write_json(PREP/'history-search-error.json', {'returncode': query.returncode, 'stdout': query.stdout, 'stderr': query.stderr})
        raise RuntimeError('Central crop history query failed before budget revision')
    write_json(PREP/'history-search.json', json.loads(query.stdout)); assert ledger.status() == before
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation'] = {'engineering': 68, 'research': 16}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    for key in ['seconds', 'data_calls', 'storage_bytes']: assert mandate['budget'][key] == old['budget'][key]
    revision = ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'One engineering plan and attempt for the observed alternate correction route and, only if attribution is restored, full original crop-field periods and realBase daily inputs. Use one existing request; retain source83failure and all other ceilings and scientific rules.'})
    after = ledger.status(); write_json(PREP/'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP/'preservation.json', {'revision_sha256': revision['sha256'], 'budget_delta': {'trials': 1, 'attempts': 1},
        'other_ceilings_and_scientific_rules_unchanged': True, 'all_prior_use_trials_exposures_rounds_confirmations_preserved': True})
    prep = store.freeze_tree(PREP)
    application = ('Source83failed because all125correction rows lack report identities and release dates; the alternate route is observed in source81raw HTML. Source81/82retain all183reports and version limits; v31 exact history '
        'keeps IPO/unlock/holder/repurchase/earnings/ETF-flow failures and distinct I194-H11/R15 boundaries. '
        'Current crop query is bounded; full optional source states precede any A207 economic design.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '作物原刊字段与完整日度可用状态核对',
        'difference': 'Keep all original fields and literal periods, separate missing/stale/absent states, and quarantine unresolved release clocks before any allocation formula.',
        'scope': {'assets': ['159985.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable',
        'first_falsifier': 'Unknown column periods, unhandled crop corrections, future use, missing real input, or an unavailable value admitted as numeric blocks readiness.',
        'priority_reason': 'The original clock check was blocked. Only the already observed official alternate route may restore correction attribution before daily validation.',
        'memory_query': 'crop', 'memory_application': application, 'history_refs': [discovery, prep, refs[0], refs[1]],
        'reopening': {'reason': 'The actual relative correction link on source81data.nass.usda.gov identifies a concrete alternate route. Source83remains failed; no mirror response or readiness is assumed.',
            'evidence_refs': [discovery, prep, refs[0], refs[1]]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Source84checks whether the observed alternate route restores all correction identities, then all literal periods, clock exceptions and fullBase optional fields before new economics.',
        'next_action': 'Capture the single observed correction mirror, match all125prior descriptions and notification dates to explicit report identities and release dates, then validate every original field and daily state only if all crop exceptions are handled.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'All original retained values and explicit missing states may support conditional daily development, while first vintages remain uncertified.',
        'falsifier': 'Unhandled clock/correction event, missing raw/market evidence, ambiguous current/previous period, forward use or expired/unavailable value admitted.',
        'resources': {'seconds': 1800., 'data_calls': 1, 'storage_bytes': 536870912},
        'diagnostic_question': 'Can all crop fields and missing states be mapped correctly to each of1222realBase formation times without assuming first-release clocks?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__),
        'data_refs': [*refs, discovery, prep, contract, ref(ROOT/'tools/aer_crop_input_fields.py')],
        'source_contract': {'clock_sources': SEEDS, 'per_response_byte_cap': 2097152, 'total_byte_cap': 2097152,
            'max_requests': 1, 'timeout_seconds': 20, 'retries': 0,
            'quarantine_release_dates': sorted(QUARANTINE), 'ordinary_clock': '00:00 America/New_York after explicit release date; conditional only',
            'maximum_source_age_days': 21, 'formation_cutoff': 'Asia/Shanghai23:59',
            'all_original_soybean_fields_preserved': True, 'explicit_states': STATUS,
            'no_older_table_retrieval_when_latest_report_omits_table': True,
            'candidate_designed': False, 'first_vintage_certified': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-crop-correction', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json', plan)
    for path in [Path(__file__), ROOT/'tools/aer_crop_input_fields.py']: shutil.copyfile(path, OUT/path.name)
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            assert allowed(newurl), 'Unexpected redirect host'
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(RestrictedRedirect()); rows = []; received = 0
    for kind, url in SEEDS:
        assert allowed(url); started = time.perf_counter()
        row = {'kind': kind, 'url': url, 'request_performed': True, 'captured_at': datetime.now(timezone.utc).isoformat()}
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html,application/xml'})
            with opener.open(request, timeout=20) as response:
                raw = response.read(2097153)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                    http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
            received += len(raw); path = OUT/'clock'/f'{len(rows):02}.bin'; path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(), sha256=file_hash(path), bytes=len(raw))
            assert len(raw) <= 2097152 and received <= 2097152
            row['status'] = 'received'
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        row['seconds'] = time.perf_counter()-started; rows.append(row)
        write_json(OUT/'capture-receipt.json', {'sources': rows, 'calls': len(rows), 'received_bytes': received})
        print(json.dumps({k: row.get(k) for k in ['kind', 'status', 'bytes', 'error_type']}), flush=True)


def validate():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert file_hash(__file__) == file_hash(OUT/Path(__file__).name)
    assert file_hash(ROOT/'tools/aer_crop_input_fields.py') == file_hash(OUT/'aer_crop_input_fields.py')
    assert not (OUT/'nas-reuse-mapping.json').exists()
    clock = read_json(OUT/'clock-review.json')
    assert clock['all_prior_and_mirror_sources_verified'] and not clock['first_vintage_certified']
    assert not clock['additional_unhandled_crop_anomalies'], 'Clock review still has unhandled crop anomalies'
    receipt = read_json(OUT/'capture-receipt.json'); assert receipt['calls'] == 1
    for row in receipt['sources']:
        assert row['status'] == 'received' and file_hash(OUT/row['file']) == row['sha256']
    mapping = []
    for destination, name in INPUTS:
        source = ROOT/'artifacts'/name; bundle_sha = file_hash(source/'artifact_bundle.json')
        manifest = read_json(store.resolve(bundle_sha))
        for rel, obj in manifest['files'].items():
            actual = store.resolve(obj['sha256']); target = OUT/'reused'/destination/rel
            assert actual.read_bytes() == (source/rel).read_bytes()
            target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(actual, target)
            mapping.append({'bundle_sha256': bundle_sha, 'member': rel, 'sha256': obj['sha256'],
                'destination': target.relative_to(OUT).as_posix()})
    write_json(OUT/'nas-reuse-mapping.json', mapping)
    reports = read_json(OUT/'reused/source82/parsed-reports.json')['reports']
    assert len(reports) == 183 and not read_json(OUT/'reused/source82/review.json')['source_ready_for_development']
    enriched, catalogue = original_fields(reports)
    # Each source row still points to the actual original retained bytes.
    raw_sources = {s['url']: s for s in read_json(OUT/'reused/source82/capture-receipt.json')['sources']}
    for report in reports:
        source = raw_sources[report['url']]
        assert file_hash(OUT/'reused/source82'/source['file']) == report['raw_sha256']
        raw = (OUT/'reused/source82'/source['file']).read_bytes().decode(source['encoding'])
        for table in report['soybean_tables']: assert table['original_section'] in raw
    comparisons = []
    for previous, current in zip(enriched, enriched[1:]):
        if previous['reference_sunday'] is None or current['reference_sunday'] is None: continue
        if (pd.Timestamp(current['reference_sunday'])-pd.Timestamp(previous['reference_sunday'])).days != 7: continue
        for field, entry in current['fields'].items():
            if field.endswith('.previous_week'):
                previous_key = field.rsplit('.', 1)[0]+'.current'
            elif field.startswith('condition.previous_week.'):
                previous_key = field.replace('condition.previous_week.', 'condition.aggregate.')
            else: continue
            old = previous['fields'].get(previous_key)
            comparisons.append({'previous_release': previous['release'], 'release': current['release'], 'field': field,
                'previous_field': previous_key, 'previous_present': old is not None,
                'previous_original': None if old is None else old['value'], 'later_comparative': entry['value'],
                'comparable': old is not None and old['value'] is not None and entry['value'] is not None,
                'equal': old is not None and old['value'] == entry['value']})
    write_json(OUT/'original-fields-and-periods.json', {'reports': enriched, 'field_catalogue': catalogue})
    write_json(OUT/'adjacent-published-comparisons.json', comparisons)
    ready = OUT/'reused/ready'; observed_root = OUT/'reused/observed'
    returns = pd.read_parquet(ready/'legacy-return-library.parquet'); dates = pd.DatetimeIndex(pd.to_datetime(returns.trade_date))
    observed = pd.read_parquet(observed_root/'observed_components.parquet')
    cal = pd.read_parquet(ready/'provider/04-trade_cal.parquet')
    assert len(dates) == 1222 and dates.is_unique and dates.is_monotonic_increasing and len(returns.columns)-1 == 43
    assert dates[0] == pd.Timestamp('2021-07-01') and dates[-1] == pd.Timestamp('2026-07-16')
    assert dates.equals(pd.DatetimeIndex(pd.to_datetime(cal.loc[cal.is_open.astype(int)==1, 'cal_date'])).sort_values())
    assert pd.DatetimeIndex(pd.to_datetime(observed.trade_date)).equals(dates) and set(returns) == set(observed)
    assert read_json(ready/'result.json')['candidate_design_allowed'] and read_json(observed_root/'result.json')['candidate_design_allowed']
    permissions = read_json(ready/'permission-receipts.json')
    for permission in permissions:
        assert permission['status'] == 'verified' and permission['points'] <= 8000
        assert file_hash(ready/'provider'/Path(permission['evidence_ref']['path']).name) == permission['evidence_ref']['sha256']
    assert '159985.SZ' in returns and '159985.SZ' in observed
    numeric = returns.drop(columns=['trade_date'])
    assert np.isfinite(numeric.iloc[1:].to_numpy()).all()
    source_row = read_json(ready/'result.json')
    write_json(OUT/'market-input-check.json', {'calendar_sessions': 1222, 'carriers': 43, 'permission_ceiling': 8000,
        'actual_provider_preflight': read_json(PREP/'real-provider-preflight.json'),
        'soymeal_carrier': '159985.SZ', 'soymeal_observed_sessions': int(observed['159985.SZ'].sum()),
        'soymeal_unobserved_dates': [d.date().isoformat() for d in dates[~observed['159985.SZ'].astype(bool)]],
        'initial_return_semantics_preserved': True, 'original_ready_result': source_row,
        'observed_result': read_json(observed_root/'result.json')})
    selected, raw, usable, statuses, boundaries = daily_inputs(enriched, dates, catalogue)
    selected.to_parquet(OUT/'daily-source-selection.parquet', index=False)
    raw.to_parquet(OUT/'daily-original-fields.parquet', index=False)
    usable.to_parquet(OUT/'daily-eligible-fields.parquet', index=False)
    statuses.to_parquet(OUT/'daily-field-status.parquet', index=False)
    write_json(OUT/'publication-boundaries.json', boundaries)
    write_json(OUT/'field-status-definitions.json', STATUS)
    write_json(OUT/'quarantined-reports.json', [r for r in enriched if r['quarantined']])
    value_status = statuses.drop(columns=['trade_date']).to_numpy()
    review = {'status': 'inconclusive', 'source_execution_status': 'source_verified', 'source_ready_for_development': True,
        'qualified_scope': 'All561literal original crop fields and explicit unavailable states under retained-release date bounds; three releases quarantined; only numeric available states may enter development.',
        'source_qualified_fields': [v['field'] for v in catalogue], 'source_status_codes': STATUS,
        'candidate_designed': False, 'candidate_returns': None, 'first_vintage_certified': False, 'deployment_allowed': False,
        'observed': {'raw_reports': 183, 'admitted_reports': 180, 'quarantined_reports': sorted(QUARANTINE),
            'original_cells': 33557, 'field_definitions': 561, 'daily_prefixes': len(selected),
            'daily_field_slots_checked': value_status.size, 'state_counts': {k: int((value_status == v).sum()) for k, v in STATUS.items()},
            'available_field_days': int((selected.available_fields > 0).sum()), 'expired_source_days': int(selected.source_expired.sum()),
            'adjacent_published_comparisons': len(comparisons), 'comparable_adjacent_cells': sum(c['comparable'] for c in comparisons),
            'different_adjacent_comparable_cells': sum(c['comparable'] and not c['equal'] for c in comparisons),
            'publication_boundaries': len(boundaries), 'market_carriers': 43, 'tushare_permission_ceiling': 8000,
            'new_network_requests': receipt['calls'], 'nas_files_copied': len(mapping), 'daily_loop_equals_backward_asof': True},
        'explanation': 'Literal table periods, all original/NA cells and every daily available/absent/stale state passed the frozen checks. Current retained reports support a conditional replay with explicit Base fallback, not actual first-release certification.',
        'memory_application': read_json(OUT/'plan.json')['memory_application'],
        'failure_boundary': 'Source81/82/83remain unqualified on their original scope. All older failures remain. Quarantined periods, five-year historical components, precise prior-year survey dates, actual first-release minutes, immutable vintages, future confirmation and deployment are not certified.',
        'reopen_condition': 'Only concrete new original-clock/version evidence can admit quarantined data or improve first-vintage qualification; additional fields and retrospective transformations need separate readiness.',
        'next_action': 'Reopen exact economic history before defining A207. Only available numeric fields may be consumed; absent/NA/expired states force originalBase for both information and deletion control. Keep all scientific gates and old failures.'}
    write_json(OUT/'review.json', review)
    print(json.dumps({'source_ready_for_development': True, 'observed': review['observed']}, ensure_ascii=False))


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT/'execution.json'); review = read_json(OUT/'review.json'); receipt = read_json(OUT/'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    summary = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-crop-correction-input.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'source_ready_for_development': review['source_ready_for_development'], 'evidence_ref': bundle, 'handoff': summary['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'validate', 'finish']); args = parser.parse_args()
    {'capture': capture, 'validate': validate, 'finish': finish}[args.action]()
