"""Source78: verify retained H.4.1 inputs before any new economic design."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-fed-input-validation-v1'
PREP = ROOT/'artifacts/aer-fed-input-preparation-v1'
HIST = ROOT/'artifacts/aer-fed-history-source-v1'
CLOCK = ROOT/'artifacts/aer-fed-clock-source-v1'
READY = ROOT/'artifacts/aer-ready-base-v3'
OBSERVED = ROOT/'artifacts/aer-day-night-data-v1'
TRIAL = 'AER-FED-INPUT-VALIDATION-78'
DIRECTION = 'fed-balance-retained-input-validation'
FIELDS = {'Reserve Bank credit': 'reserve_bank_credit', 'Total factors supplying reserve funds': 'reserve_supply',
    'Currency in circulation': 'currency', 'Reverse repurchase agreements': 'rrp_total',
    'Foreign official and international accounts': 'rrp_foreign', 'Others': 'rrp_other',
    'U.S. Treasury, General Account': 'treasury_general_account',
    'Total factors, other than reserve balances, absorbing reserve funds': 'reserve_absorption',
    'Reserve balances with Federal Reserve Banks': 'reserve_balances'}
COLUMNS = ['weekly_average', 'published_week_change', 'published_year_change', 'wednesday_stock']


def run():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before['sha256'] == read_json(ROOT/'reports/aer-fed-clock-source.json')['handoff']['ledger_sha256']
    assert state['lease'] is None and state['used']['trials'] == 77 and state['used']['attempts'] == 76
    assert old['budget']['trials'] == 77 and old['budget']['attempts'] == 76
    assert old['plan_allocation'] == {'engineering': 62, 'research': 15}
    assert not OUT.exists() and not PREP.exists() and not ledger.handoff(compact=True)['pending_trials']
    preflight = ledger.preflight()
    roots = [HIST, CLOCK, READY, OBSERVED, ROOT/'artifacts/aer-history-v29']
    refs = [ref(p/'artifact_bundle.json') for p in roots]
    manifests = {str(p): read_json(store.resolve(obj['sha256'])) for p,obj in zip(roots,refs)}
    contract = ref(ROOT/'docs/adaptive-etf-fed-input-validation.md')
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'real-provider-preflight.json', preflight)
    shutil.copyfile(__file__, PREP/Path(__file__).name); shutil.copyfile(contract['path'], PREP/'source-contract.md')
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation'] = {'engineering': 63, 'research': 15}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    for key in ['seconds', 'data_calls', 'storage_bytes']: assert mandate['budget'][key] == old['budget'][key]
    revision = ledger.revise({'mandate': mandate,
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Add one engineering plan and one attempt for a no-network completeBase retained-release input validation after actual RSS timing inspection. Preserve all other ceilings and scientific rules; unresolvedJan2remains quarantined.'})
    after = ledger.status(); write_json(PREP/'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions'] and len(after['state']['versions']) == len(state['versions'])+1
    write_json(PREP/'preservation.json', {'revision_sha256': revision['sha256'], 'budget_delta': {'trials': 1, 'attempts': 1},
        'old_use_trials_exposures_rounds_confirmations_scientific_rules_and_other_ceilings_preserved': True})
    prep = store.freeze_tree(PREP)
    application = ('Retain complete75/76table coverage and77actualApr17restoration. January2has only a delay notice and is quarantined. '
        'The conditional latest-known policy uses declared release-date bounds and exposes stale source identity; it does not claim immutable first publication, repair missing values with zeros or design A206.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': '美联储保留发布版本的全区间数据准入验证',
        'difference': 'Verify all adjacent-release values and actual Base latest-known input prefixes under a predeclared conservative date policy with one quarantined report.',
        'scope': {'assets': ['513100.SH', '513500.SH'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Numeric versions conflict beyond rounding, any Base date lacks a timely admitted report or original8000point real-source conditions fail.',
        'priority_reason': 'Complete retained reports and an actual restoration event now permit a finite source-only full-prefix test.',
        'memory_query': 'H.4.1', 'memory_application': application, 'history_refs': [*refs, prep],
        'reopening': {'reason': 'Follow observed77timestamp evidence with conservative complete-input validation; no economic hypothesis is registered.', 'evidence_refs': [refs[0], refs[1], prep]}})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': 'Verify frozen source consistency and fullBase inputs before economic design.',
        'next_action': 'Read NAS actual bytes, check consecutive-release quantities, then run independently matched daily as-of selection and source-age limits.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Retained-release conditional inputs may cover every Base date while January2is explicitly quarantined; first-vintage and deployment qualification remain absent.',
        'falsifier': 'Any inconsistent numeric vintage, future selection, missing daily input, source older than21days or failed real-source preflight prevents development readiness.',
        'resources': {'seconds': 1800., 'data_calls': 0, 'storage_bytes': 536870912},
        'diagnostic_question': 'Are the fixed retained-release fields complete and usable under explicit conservative knowledge times across every realBase formation date?',
        'memory_application': application, 'diagnostic_code_ref': ref(__file__), 'data_refs': [*refs, prep, contract],
        'source_contract': {'fields': FIELDS, 'columns': COLUMNS, 'unit': 'million_USD', 'adjacent_average_difference_tolerance': 2,
            'ordinary_available_at': '00:00 America/New_York immediately after explicit declared ReleaseDate, converted to Asia/Shanghai',
            'explicit_restoration_rule': 'Use the later of declared-date bound and actual data-available event.',
            'quarantine_release_dates': ['2025-01-02'], 'daily_selection': 'latest admitted available_at <= Asia/Shanghai23:59 formation cutoff',
            'maximum_source_age_days': 21, 'candidate_designed': False, 'immutable_first_vintage_certified': False,
            'qualification_scope_if_passed': 'Only conditional retained-release latest-known history, with explicit stale identity and quarantine.'}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-fed-input', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json', plan); shutil.copyfile(__file__, OUT/Path(__file__).name)
    mapping = []
    def copy(root, name, alias):
        obj = manifests[str(root)]['files'][name]; source = store.resolve(obj['sha256'])
        assert source.read_bytes() == (root/name).read_bytes()
        target = OUT/alias/name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
        mapping.append({'source_bundle_sha256': file_hash(root/'artifact_bundle.json'), 'source_member': name,
            'sha256': obj['sha256'], 'destination': target.relative_to(OUT).as_posix()})
        return target
    for name in ['parsed-reports.json', 'inspection.json', 'capture-receipt.json', 'frozen-queue.json', 'raw/catalog.json']:
        copy(HIST, name, 'reused-history')
    reports = read_json(OUT/'reused-history/parsed-reports.json')['reports']; assert len(reports) == 289
    for report in reports: copy(HIST, report['raw_file'], 'reused-history')
    for name in ['xml-inspection.json', 'notice-alignment.json', 'h41.xml', 'review.json']: copy(CLOCK, name, 'reused-clock')
    for name in ['result.json', 'legacy-return-library.parquet', 'permission-receipts.json', 'provider/04-trade_cal.parquet']:
        copy(READY, name, 'reused-ready')
    permissions = read_json(OUT/'reused-ready/permission-receipts.json')
    for permission in permissions:
        assert permission['status'] == 'verified' and permission['points'] <= 8000
        name = Path(permission['evidence_ref']['path']).relative_to(READY).as_posix()
        assert manifests[str(READY)]['files'][name]['sha256'] == permission['evidence_ref']['sha256']
        if name != 'provider/04-trade_cal.parquet': copy(READY, name, 'reused-ready')
    for name in ['result.json', 'observed_components.parquet']: copy(OBSERVED, name, 'reused-observed')
    write_json(OUT/'nas-reuse-mapping.json', mapping)
    differences = []
    for previous, current in zip(reports, reports[1:]):
        assert (pd.Timestamp(current['report_date'])-pd.Timestamp(previous['report_date'])).days == 7
        assert set(current['rows']) == set(previous['rows']) == set(FIELDS)
        for label in FIELDS:
            old_values = previous['rows'][label]['values_million_usd']; values = current['rows'][label]['values_million_usd']
            residual = values[0]-values[1]-old_values[0]
            differences.append({'previous_release': previous['explicit_release_date'], 'release': current['explicit_release_date'],
                'field': label, 'previous_average': old_values[0], 'current_implied_previous_average': values[0]-values[1],
                'residual_million_usd': residual, 'within_rounding': abs(residual) <= 2,
                'prior_sha256': previous['source_sha256'], 'current_sha256': current['source_sha256']})
    write_json(OUT/'adjacent-release-comparisons.json', differences)
    contradictions = [r for r in differences if not r['within_rounding']]
    if contradictions:
        write_json(OUT/'review.json', {'status': 'blocked_qualification', 'source_ready_for_development': False,
            'candidate_designed': False, 'candidate_returns': None,
            'observed': {'comparisons': len(differences), 'contradictions': contradictions, 'nas_files_copied': len(mapping)},
            'explanation': 'Adjacent retained report vintages disagree beyond the frozen rounding bound. Daily readiness is not granted.',
            'memory_application': application, 'failure_boundary': 'Original values remain as separately captured vintages; no replacement or date fitting.',
            'next_action': 'Inspect the exact source values and revision notices for the recorded conflicts before granting any input qualification.',
            'reopen_condition': 'Concrete original-field or actual correction evidence can resolve the recorded vintage conflicts; do not relax tolerance after observing results.'})
        print(json.dumps({'stage': 'blocked_before_daily_replay', 'conflicts': len(contradictions)}), flush=True); return
    notices = read_json(OUT/'reused-clock/xml-inspection.json')['items']; by_id = {r['id']: r for r in notices}
    assert by_id['3710']['dc_date'] == '2025-04-17T16:35:00-04:00' and 'now available' in by_id['3710']['title']
    accepted = []; quarantine = []
    for report in reports:
        release = report['explicit_release_date']
        record = {k: report[k] for k in ['explicit_release_date', 'report_date', 'source_sha256', 'url', 'captured_at']}
        for label, slug in FIELDS.items():
            values = report['rows'][label]['values_million_usd']; assert len(values) == 4
            for column, value in zip(COLUMNS, values): record[slug+'_'+column] = value
        if release == '2025-01-02':
            quarantine.append({**record, 'available_at': None, 'reason': 'Only delay notice3628; no verified data-available event.'}); continue
        date_bound = (pd.Timestamp(release)+pd.Timedelta(days=1)).tz_localize('America/New_York')
        available = date_bound; record['clock_kind'] = 'conditional_declared_release_date_bound'
        if release == '2025-04-17':
            available = max(date_bound, pd.Timestamp(by_id['3710']['dc_date']))
            record['restoration_notice_id'] = '3710'; record['clock_kind'] = 'later_of_date_bound_and_actual_restoration'
        record['available_at'] = available.tz_convert('Asia/Shanghai').tz_localize(None)
        record['first_vintage_certified'] = False; accepted.append(record)
    assert len(accepted) == 288 and len(quarantine) == 1
    frame = pd.DataFrame(accepted); assert frame.available_at.is_monotonic_increasing and frame.available_at.is_unique
    write_json(OUT/'quarantined-reports.json', quarantine); frame.to_parquet(OUT/'release-based-input.parquet', index=False)
    returns = pd.read_parquet(OUT/'reused-ready/legacy-return-library.parquet')
    dates = pd.DatetimeIndex(pd.to_datetime(returns.trade_date))
    assert len(dates) == 1222 and dates.is_unique and dates.is_monotonic_increasing and len(returns.columns)-1 == 43
    assert dates[0] == pd.Timestamp('2021-07-01') and dates[-1] == pd.Timestamp('2026-07-16')
    cal = pd.read_parquet(OUT/'reused-ready/provider/04-trade_cal.parquet')
    assert dates.equals(pd.DatetimeIndex(pd.to_datetime(cal.loc[cal.is_open.astype(int)==1,'cal_date'])).sort_values())
    observed = pd.read_parquet(OUT/'reused-observed/observed_components.parquet')
    assert pd.DatetimeIndex(pd.to_datetime(observed.trade_date)).equals(dates) and set(observed) == set(returns)
    assert read_json(OUT/'reused-ready/result.json')['candidate_design_allowed']
    assert read_json(OUT/'reused-observed/result.json')['candidate_design_allowed']
    selected = []; boundaries = []; value_columns = [s+'_'+c for s in FIELDS.values() for c in COLUMNS]
    for date in dates:
        cutoff = date+pd.Timedelta(hours=23, minutes=59); known = frame.loc[frame.available_at <= cutoff]; assert not known.empty
        r = known.iloc[-1]; age = (cutoff-r.available_at).total_seconds()/86400; assert 0 <= age <= 21
        selected.append({'trade_date': date, 'cutoff': cutoff, 'available_at': r.available_at,
            'explicit_release_date': r.explicit_release_date, 'report_date': r.report_date, 'source_sha256': r.source_sha256,
            'source_age_days': age, **{k: r[k] for k in value_columns}})
    daily = pd.DataFrame(selected)
    other = pd.merge_asof(daily[['trade_date','cutoff']], frame, left_on='cutoff', right_on='available_at', direction='backward', allow_exact_matches=True)
    for column in ['available_at','explicit_release_date','report_date','source_sha256',*value_columns]: assert daily[column].equals(other[column]), column
    for r in frame.itertuples():
        at = r.available_at; prior = frame.loc[frame.available_at < at]
        assert frame.loc[frame.available_at <= at-pd.Timedelta(nanoseconds=1)].equals(prior)
        eligible = dates[dates+pd.Timedelta(hours=23, minutes=59) >= at]
        boundaries.append({'release': r.explicit_release_date, 'available_at': at.isoformat(),
            'first_Base_formation_date': eligible[0].date().isoformat() if len(eligible) else None,
            'prior_release_before_timestamp': None if prior.empty else prior.iloc[-1].explicit_release_date})
    daily.to_parquet(OUT/'daily-known-input.parquet', index=False); write_json(OUT/'publication-boundaries.json', boundaries)
    affected = daily.loc[(daily.trade_date >= '2025-01-03') & (daily.trade_date <= '2025-01-10'),
        ['trade_date','explicit_release_date','report_date','available_at','source_age_days','source_sha256']]
    affected.to_parquet(OUT/'quarantine-affected-dates.parquet', index=False)
    review = {'status': 'inconclusive', 'source_execution_status': 'source_verified', 'source_ready_for_development': True,
        'qualified_scope': 'Only retained-release conditional latest-known fields; Jan2quarantined, original declared-date bounds retained.',
        'candidate_designed': False, 'candidate_returns': None, 'source_qualified_fields': value_columns,
        'observed': {'reports_parsed': 289, 'admitted_reports': 288, 'quarantined_reports': 1, 'adjacent_release_comparisons': len(differences),
            'maximum_adjacent_residual_million_usd': max(abs(r['residual_million_usd']) for r in differences),
            'daily_prefixes': len(daily), 'publication_boundaries': len(boundaries), 'source_age_days': [float(daily.source_age_days.min()),float(daily.source_age_days.max())],
            'quarantine_affected_Base_dates': len(affected), 'carriers': 43, 'tushare_permission_ceiling': 8000, 'new_network_requests': 0,
            'nas_files_copied': len(mapping), 'actual_provider_preflight': preflight, 'daily_loop_equals_backward_asof': True},
        'explanation': 'The fixed retained-release latest-known input has complete1222day coverage, consistent adjacent numeric versions, no forward selection and source age within the frozen21day limit. This grants only conditional historical development fields, not immutable first vintages.',
        'memory_application': application,
        'failure_boundary': 'January2values remain quarantined and are never marked current or zero. Ordinary timestamps are explicit conservative declared-date bounds, not reconstructed actual release hours. No first-vintage, minute depth, future confirmation or deployment certification. No economic formula or return replay.',
        'next_action': 'Reopen precise economic history before any new formula; keep these conditional field, timing and quarantine constraints, and register a bounded independent research definition only after its required data is covered.',
        'reopen_condition': 'Only actual new publication/version evidence may admit quarantined data or improve first-vintage status; additional fields require separate source readiness.',
        'first_vintage_certified': False, 'deployment_allowed': False}
    write_json(OUT/'review.json', review)
    print(json.dumps({'source_ready_for_development': True, 'observed': review['observed']}, ensure_ascii=False), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT/'execution.json'); review = read_json(OUT/'review.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running' and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': 0, 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed','explanation','memory_application','failure_boundary','next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    result = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    write_json(ROOT/'reports/aer-fed-input-validation.json', result)
    print(json.dumps({'evidence_ref': bundle, 'ledger_sha256': result['handoff']['ledger_sha256'], 'budget_remaining': result['handoff']['budget_remaining']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['run','finish']); args = parser.parse_args()
    (run if args.action == 'run' else finish)()
