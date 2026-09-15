"""Source79: keep separate original release vintages and validate full Base inputs."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import sys
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fed_input_validation import FIELDS, COLUMNS
from aer_fed_balance_inspect import parse_report
from aer_treasury_calendar_source import ref, decode_html

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-fed-vintage-input-v1'
PREP = ROOT/'artifacts/aer-fed-vintage-preparation-v1'
SOURCE = ROOT/'artifacts/aer-fed-input-validation-v1'
TRIAL = 'AER-FED-VINTAGE-INPUT-79'
DIRECTION = 'fed-balance-separate-release-vintages'
AFFECTED = {'Currency in circulation', 'Total factors supplying reserve funds',
    'Total factors, other than reserve balances, absorbing reserve funds'}


def run():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == read_json(ROOT/'reports/aer-fed-clock-input-review.json')['ledger_sha256']
    assert state['lease'] is None and state['used']['trials'] == 78 and state['used']['attempts'] == 77
    assert old['budget']['trials'] == 78 and old['budget']['attempts'] == 77
    assert old['plan_allocation'] == {'engineering': 63, 'research': 15}
    assert not OUT.exists() and not PREP.exists() and not ledger.handoff(compact=True)['pending_trials']
    preflight = ledger.preflight()
    refs = [ref(p/'artifact_bundle.json') for p in [SOURCE, ROOT/'artifacts/aer-fed-clock-input-review-v1', ROOT/'artifacts/aer-history-v29']]
    manifest = read_json(store.resolve(refs[0]['sha256']))
    for obj in refs[1:]: store.resolve(obj['sha256'])
    failed = read_json(store.resolve(manifest['files']['review.json']['sha256']))
    cause = read_json(store.resolve(manifest['files']['conflict-source-review.json']['sha256']))
    assert not failed['source_ready_for_development'] and len(failed['observed']['contradictions']) == 81
    assert cause['summary']['raw_reports_reparsed'] == 44
    contract = ref(ROOT/'docs/adaptive-etf-fed-vintage-input.md')
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'real-provider-preflight.json', preflight)
    shutil.copyfile(__file__, PREP/Path(__file__).name); shutil.copyfile(contract['path'], PREP/'source-contract.md')
    query = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
        '--lane', 'adaptive_etf_rotation', '--query', 'H.4.1', '--limit', '20'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    if query.returncode:
        write_json(PREP/'history-search-error.json', {'returncode': query.returncode, 'stdout': query.stdout, 'stderr': query.stderr})
        raise RuntimeError('Central historical search failed before any budget revision')
    history = json.loads(query.stdout); write_json(PREP/'history-search.json', history)
    assert ledger.status() == before
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation'] = {'engineering': 64, 'research': 15}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    for key in ['seconds', 'data_calls', 'storage_bytes']: assert mandate['budget'][key] == old['budget'][key]
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Add one engineering plan and one attempt for complete separate-vintage input validation using actual estimatedTreasurycurrency evidence. No new network or other ceiling changes; source78fails remain unchanged.'})
    after = ledger.status(); write_json(PREP/'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions'] and len(after['state']['versions']) == len(state['versions'])+1
    write_json(PREP/'preservation.json', {'revision_sha256': revision['sha256'], 'budget_delta': {'trials': 1, 'attempts': 1},
        'all_prior_use_trials_exposures_rounds_confirmations_scientific_rules_and_other_ceilings_preserved': True})
    prep = store.freeze_tree(PREP)
    application = ('Keep source78failed81conflicts and all9fields. Original44reports identify estimatedTreasurycurrency as a possible vintage-gap explanation, '
        'not an independent sample or permission to overwrite earlier releases. CurrentcentralH.4.1search and priorv29history remain bounded with external gaps. '
        'No economic formula before complete conditional original-field data readiness.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '美联储各发布版本独立保留的完整输入验证',
        'difference': 'Keep each report original values, published changes and version gaps distinct; test the specific estimate explanation and entire realBase time prefixes.',
        'scope': {'assets': ['513100.SH', '513500.SH'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Unexplained field gap, missing estimated-footnote source, forward selection, age beyond21days or incomplete realBase input blocks readiness.',
        'priority_reason': 'Actual44report source evidence resolves the next finite falsifier without dropping fields or using candidate returns.',
        'memory_query': 'H.4.1', 'memory_application': application, 'history_refs': [*refs, prep],
        'reopening': {'reason': 'Use explicit estimated-component original bytes to test separate-vintage representation; preserve the78rejected equality assumption.', 'evidence_refs': [refs[0], refs[1], prep]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Verify original release vintages and every realBase input before economic design.',
        'next_action': 'Read NAS actual bytes, retain original conflicts, explain gaps under frozen field rules and run complete daily as-of validation.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Separate retained vintages may permit complete conditional original fields without assuming that old reported levels equal later implied levels.',
        'falsifier': 'Any unaccounted gap, missing source or footer, future value selection, old value overwritten, stale source beyond21days or realBase mismatch.',
        'resources': {'seconds': 1800., 'data_calls': 0, 'storage_bytes': 536870912},
        'diagnostic_question': 'Can all36original fields be represented as separate releases with explicitly bounded conditional availability across1222realBase dates?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__), 'data_refs': [*refs, prep, contract,
            ref(ROOT/'tools/aer_fed_input_validation.py'), ref(ROOT/'tools/aer_fed_balance_inspect.py'), ref(ROOT/'tools/aer_treasury_calendar_source.py')],
        'source_contract': {'fields': FIELDS, 'columns': COLUMNS, 'unit': 'million_USD', 'rounding_tolerance': 2,
            'estimated_component_diagnostic_only': 'Treasury currency outstanding', 'explained_gap_fields': sorted(AFFECTED),
            'other_six_fields_max_absolute_gap': 2, 'quarantine_release_dates': ['2025-01-02'],
            'ordinary_available_at': '00:00 America/New_York immediately after explicit ReleaseDate',
            'explicit_restoration_rule': 'later of date bound and actual data-available event', 'maximum_source_age_days': 21,
            'formation_cutoff': 'Asia/Shanghai23:59', 'prior_values_never_replaced': True, 'source78_remains_failed': True,
            'candidate_designed': False, 'immutable_first_vintage_certified': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-fed-vintages', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json', plan)
    for name in [Path(__file__).name, 'aer_fed_input_validation.py', 'aer_fed_balance_inspect.py', 'aer_treasury_calendar_source.py']:
        shutil.copyfile(ROOT/'tools'/name, OUT/name)
    mapping = []
    names = [n for n in manifest['files'] if n.startswith(('reused-history/', 'reused-clock/', 'reused-ready/', 'reused-observed/'))]
    names += ['review.json', 'conflict-source-review.json', 'adjacent-release-comparisons.json']
    for name in names:
        obj = manifest['files'][name]; actual = store.resolve(obj['sha256'])
        assert actual.read_bytes() == (SOURCE/name).read_bytes()
        target = OUT/'source78'/name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(actual, target)
        mapping.append({'source_bundle_sha256': refs[0]['sha256'], 'source_member': name, 'sha256': obj['sha256'],
            'destination': target.relative_to(OUT).as_posix()})
    write_json(OUT/'nas-reuse-mapping.json', mapping)
    hist = OUT/'source78/reused-history'; reports = read_json(hist/'parsed-reports.json')['reports']; assert len(reports) == 289
    diagnostic = []; enriched = []
    for report in reports:
        path = hist/report['raw_file']; assert file_hash(path) == report['source_sha256']
        body, _ = decode_html(path.read_bytes(), 'text/html; charset=utf-8'); checked, page = parse_report(body)
        assert checked['rows'] == report['rows'] and checked['explicit_release_date'] == report['explicit_release_date']
        rows = [r for t in page.tables for r in t['rows'] if r and r[0]['text'] == 'Treasury currency outstanding']
        assert len(rows) == 1 and len(rows[0]) == 5
        treasury = [int(re.sub(r'[\s,]', '', c['text'])) for c in rows[0][1:]]
        text = re.sub(r'\s+', ' ', ' '.join(page.text)); footnote = re.search(r'Treasury currency outstanding\s+(\d+)\s+', text)
        assert footnote and re.search(r'\b'+footnote.group(1)+r'\. Estimated\.', text)
        enriched.append({'report': report, 'treasury_values': treasury})
        diagnostic.append({'release': report['explicit_release_date'], 'source_sha256': report['source_sha256'],
            'treasury_values': treasury, 'treasury_cells': rows[0], 'estimated_footnote': footnote.group(1)})
    write_json(OUT/'estimated-component-originals.json', diagnostic)
    gaps = []
    for prior, current in zip(enriched, enriched[1:]):
        p = prior['report']; c = current['report']
        assert (pd.Timestamp(c['report_date'])-pd.Timestamp(p['report_date'])).days == 7
        t = current['treasury_values']; tg = t[0]-t[1]-prior['treasury_values'][0]
        for label in FIELDS:
            pv = p['rows'][label]['values_million_usd']; cv = c['rows'][label]['values_million_usd']
            gap = cv[0]-cv[1]-pv[0]; unexplained = gap-tg if label in AFFECTED else gap
            gaps.append({'previous_release': p['explicit_release_date'], 'release': c['explicit_release_date'], 'field': label,
                'previous_average': pv[0], 'current_average': cv[0], 'published_week_change': cv[1],
                'current_implied_previous_average': cv[0]-cv[1], 'residual_million_usd': gap, 'within_rounding': abs(gap) <= 2,
                'prior_sha256': p['source_sha256'], 'current_sha256': c['source_sha256'],
                'treasury_currency_residual_million_usd': tg, 'unexplained_million_usd': unexplained,
                'specific_estimate_explanation_passed': abs(unexplained) <= 2})
    write_json(OUT/'separate-vintage-comparisons.json', gaps)
    originals = read_json(OUT/'source78/adjacent-release-comparisons.json')
    assert [{k: row[k] for k in old_row} for row, old_row in zip(gaps, originals)] == originals and len(gaps) == 2592
    failures = [x for x in gaps if not x['specific_estimate_explanation_passed']]
    if failures:
        review = {'status': 'blocked_qualification', 'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None,
            'observed': {'unexplained_gaps': failures, 'comparisons': len(gaps), 'new_network_requests': 0},
            'explanation': 'Separate-vintage representation still has gaps unexplained by the preregistered estimated component.',
            'memory_application': application, 'failure_boundary': 'No numeric replacement, tolerance relaxation or original-field removal.',
            'next_action': 'Inspect exact original components and publication evidence for the remaining gaps before qualification.',
            'reopen_condition': 'New actual source evidence resolves the remaining explicit conflicts.'}
        write_json(OUT/'review.json', review); print(json.dumps({'stage': 'blocked_before_daily', 'unexplained': len(failures)}), flush=True); return
    by_id = {x['id']: x for x in read_json(OUT/'source78/reused-clock/xml-inspection.json')['items']}
    assert by_id['3710']['dc_date'] == '2025-04-17T16:35:00-04:00' and 'now available' in by_id['3710']['title']
    accepted = []; quarantine = []; value_columns = [s+'_'+c for s in FIELDS.values() for c in COLUMNS]
    for report in reports:
        record = {k: report[k] for k in ['explicit_release_date', 'report_date', 'source_sha256', 'url', 'captured_at']}
        for label, slug in FIELDS.items():
            for column, value in zip(COLUMNS, report['rows'][label]['values_million_usd']): record[slug+'_'+column] = value
        release = report['explicit_release_date']
        if release == '2025-01-02':
            quarantine.append({**record, 'available_at': None, 'reason': 'Only delay notice; no actual restoration event.'}); continue
        date_bound = (pd.Timestamp(release)+pd.Timedelta(days=1)).tz_localize('America/New_York')
        available = max(date_bound, pd.Timestamp(by_id['3710']['dc_date'])) if release == '2025-04-17' else date_bound
        record.update(available_at=available.tz_convert('Asia/Shanghai').tz_localize(None), first_vintage_certified=False,
            clock_kind='later_of_date_bound_and_actual_restoration' if release == '2025-04-17' else 'conditional_declared_release_date_bound')
        accepted.append(record)
    assert len(accepted) == 288 and len(quarantine) == 1
    frame = pd.DataFrame(accepted); assert frame.available_at.is_monotonic_increasing and frame.available_at.is_unique
    write_json(OUT/'quarantined-reports.json', quarantine); frame.to_parquet(OUT/'release-based-input.parquet', index=False)
    links = []
    for previous, current in zip(accepted, accepted[1:]):
        span = (pd.Timestamp(current['report_date'])-pd.Timestamp(previous['report_date'])).days
        for label, slug in FIELDS.items():
            links.append({'previous_release': previous['explicit_release_date'], 'release': current['explicit_release_date'],
                'previous_source_sha256': previous['source_sha256'], 'current_source_sha256': current['source_sha256'], 'field': label,
                'report_interval_days': span, 'known_at': current['available_at'].isoformat(),
                'observed_change_since_previous_admitted_average': current[slug+'_weekly_average']-previous[slug+'_weekly_average'],
                'current_published_week_change': current[slug+'_published_week_change'], 'same_one_week_interval': span == 7})
    write_json(OUT/'admitted-release-version-links.json', links)
    ready = OUT/'source78/reused-ready'; observed_root = OUT/'source78/reused-observed'
    returns = pd.read_parquet(ready/'legacy-return-library.parquet'); dates = pd.DatetimeIndex(pd.to_datetime(returns.trade_date))
    assert len(dates) == 1222 and dates.is_unique and dates.is_monotonic_increasing and len(returns.columns)-1 == 43
    assert dates[0] == pd.Timestamp('2021-07-01') and dates[-1] == pd.Timestamp('2026-07-16')
    cal = pd.read_parquet(ready/'provider/04-trade_cal.parquet')
    assert dates.equals(pd.DatetimeIndex(pd.to_datetime(cal.loc[cal.is_open.astype(int)==1, 'cal_date'])).sort_values())
    observed = pd.read_parquet(observed_root/'observed_components.parquet')
    assert pd.DatetimeIndex(pd.to_datetime(observed.trade_date)).equals(dates) and set(observed) == set(returns)
    assert read_json(ready/'result.json')['candidate_design_allowed'] and read_json(observed_root/'result.json')['candidate_design_allowed']
    for permission in read_json(ready/'permission-receipts.json'):
        assert permission['status'] == 'verified' and permission['points'] <= 8000
        actual = ready/'provider'/Path(permission['evidence_ref']['path']).name
        assert file_hash(actual) == permission['evidence_ref']['sha256']
    selected = []; boundaries = []
    for date in dates:
        cutoff = date+pd.Timedelta(hours=23, minutes=59); known = frame.loc[frame.available_at <= cutoff]; assert not known.empty
        row = known.iloc[-1]; age = (cutoff-row.available_at).total_seconds()/86400; assert 0 <= age <= 21
        selected.append({'trade_date': date, 'cutoff': cutoff, 'available_at': row.available_at,
            'explicit_release_date': row.explicit_release_date, 'report_date': row.report_date, 'source_sha256': row.source_sha256,
            'source_age_days': age, **{k: row[k] for k in value_columns}})
    daily = pd.DataFrame(selected)
    other = pd.merge_asof(daily[['trade_date', 'cutoff']], frame, left_on='cutoff', right_on='available_at', direction='backward', allow_exact_matches=True)
    for column in ['available_at', 'explicit_release_date', 'report_date', 'source_sha256', *value_columns]: assert daily[column].equals(other[column]), column
    for row in frame.itertuples():
        at = row.available_at; prior = frame.loc[frame.available_at < at]
        assert frame.loc[frame.available_at <= at-pd.Timedelta(nanoseconds=1)].equals(prior)
        eligible = dates[dates+pd.Timedelta(hours=23, minutes=59) >= at]
        boundaries.append({'release': row.explicit_release_date, 'available_at': at.isoformat(),
            'first_Base_formation_date': eligible[0].date().isoformat() if len(eligible) else None,
            'prior_release_before_timestamp': None if prior.empty else prior.iloc[-1].explicit_release_date})
    originals_by_date = {r['explicit_release_date']: r for r in reports}
    for row in daily.itertuples():
        original = originals_by_date[row.explicit_release_date]; assert row.source_sha256 == original['source_sha256']
        for label, slug in FIELDS.items():
            for column, value in zip(COLUMNS, original['rows'][label]['values_million_usd']): assert getattr(row, slug+'_'+column) == value
    assert not daily.isna().any().any() and '2025-01-02' not in set(daily.explicit_release_date)
    daily.to_parquet(OUT/'daily-known-input.parquet', index=False); write_json(OUT/'publication-boundaries.json', boundaries)
    affected = daily.loc[(daily.trade_date >= '2025-01-03') & (daily.trade_date <= '2025-01-10'),
        ['trade_date', 'explicit_release_date', 'report_date', 'available_at', 'source_age_days', 'source_sha256']]
    affected.to_parquet(OUT/'quarantine-affected-dates.parquet', index=False)
    review = {'status': 'inconclusive', 'source_execution_status': 'source_verified', 'source_ready_for_development': True,
        'qualified_scope': 'Only36original retained-release conditional latest-known fields. Jan2quarantined; no revision backfill or immutable first-vintage claim.',
        'candidate_designed': False, 'candidate_returns': None, 'source_qualified_fields': value_columns,
        'observed': {'reports_parsed': 289, 'admitted_reports': 288, 'quarantined_reports': 1,
            'adjacent_comparisons': len(gaps), 'source78_conflicts_retained': sum(not x['within_rounding'] for x in gaps),
            'max_abs_unexplained_gap_million_usd': max(abs(x['unexplained_million_usd']) for x in gaps),
            'daily_prefixes': len(daily), 'publication_boundaries': len(boundaries), 'daily_original_cells_checked': len(daily)*len(value_columns),
            'source_age_days': [float(daily.source_age_days.min()), float(daily.source_age_days.max())],
            'nonweekly_admitted_release_links': sorted({(x['previous_release'],x['release'],x['report_interval_days']) for x in links if not x['same_one_week_interval']}),
            'quarantine_affected_Base_dates': len(affected), 'carriers': 43, 'tushare_permission_ceiling': 8000,
            'new_network_requests': 0, 'nas_files_copied': len(mapping), 'actual_provider_preflight': preflight, 'daily_loop_equals_backward_asof': True},
        'explanation': 'All original release fields remain separate and unchanged. The estimated-component explanation covers the observed gaps under the frozen tolerance; all1222daily conditional prefixes match independentas-of and original report cells.',
        'memory_application': application,
        'failure_boundary': 'Source78remains failed and all81conflicts unchanged. Current retained dates are conditional bounds, not recovered actual first-release clocks. January2unavailable values remain diagnostic-only; skipped-report differences retain their true interval. No first-vintage, minute depth, future confirmation or deployment qualification.',
        'next_action': 'Reopen precise economic history before a new formula. Any candidate must use only these qualified original fields and preserve conditional timing, quarantine, realBase and all scientific gates.',
        'reopen_condition': 'Actual new publication/version evidence is required to admit the quarantined report or improve first-vintage status; further fields require separate readiness.',
        'first_vintage_certified': False, 'deployment_allowed': False}
    write_json(OUT/'review.json', review); print(json.dumps({'source_ready_for_development': True, 'observed': review['observed']}, ensure_ascii=False), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT/'execution.json'); review = read_json(OUT/'review.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running' and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': 0, 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-fed-vintage-input.json', result)
    print(json.dumps({'evidence_ref': bundle, 'ledger_sha256': result['handoff']['ledger_sha256'], 'budget_remaining': result['handoff']['budget_remaining']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['run', 'finish']); args = parser.parse_args()
    (run if args.action == 'run' else finish)()
