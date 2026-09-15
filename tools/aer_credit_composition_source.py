"""Recover printed loan-flow composition without mixing monthly and YTD periods."""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import re
import shutil
import time

import pandas as pd

from aer_pmi_components_source import Page, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('D:/bt_shared_data/agent_reviews/aer193-allocation/expanded193/r01_formal_source_pack_v2')
OUT = ROOT / 'artifacts/aer-credit-composition-source-v1'
TRIAL = 'AER-CREDIT-COMPOSITION-SOURCE-47'
VALUE = r'(增加|减少)([0-9]+(?:\.[0-9]+)?)(万亿元|亿元)'
FIELDS = ['household_total', 'household_short', 'household_long',
          'corporate_total', 'corporate_short', 'corporate_long', 'corporate_bills', 'nonbank']


def amount(text, prefix):
    matches = re.findall(prefix + VALUE, text)
    assert matches and len(set(matches)) == 1, 'absent/conflicting field: ' + prefix
    sign, number, unit = matches[0]
    value = Decimal(number) * (10000 if unit == '万亿元' else 1)
    return float(value if sign == '增加' else -value)


def flow_period(prefix, month):
    # Use the latest stated RMB-loan flow before the department breakdown.
    labels = re.findall(r'(\d+月份?|当月|全年|上半年|前三季度|前[一二两三四五六七八九十]+个月|[一二三四]季度)人民币贷款' + VALUE, prefix)
    assert labels, 'loan-flow reporting period absent'
    label = labels[-1][0]
    number = int(month[-2:])
    if label in ['当月', f'{number}月', f'{number}月份']:
        return 'monthly', number, label
    expected = {'全年': 12, '上半年': 6, '前三季度': 9, '一季度': 3,
                '前两个月': 2, '前三个月': 3, '前四个月': 4, '前五个月': 5,
                '前六个月': 6, '前七个月': 7, '前八个月': 8, '前九个月': 9,
                '前十个月': 10, '前十一个月': 11, '前十二个月': 12}
    assert label in expected and expected[label] == number, 'unrecognized/inconsistent period: ' + label
    return 'year_to_date', 1, label


def extract_loans(raw, month):
    page = Page(); page.feed(raw)
    text = re.sub(r'\s+', '', ''.join(page.text))
    candidates = []
    for match in re.finditer('分部门看[，,]', text):
        block = text[match.end():]
        end = re.search('非银行业金融机构贷款' + VALUE, block)
        assert end, 'nonbank boundary absent'
        block = block[:end.end()]
        split = re.search(r'企[（(]事[）)]业单位贷款|非金融企业及机关团体贷款', block)
        assert split, 'corporate loan boundary absent'
        household, corporate = block[:split.start()], block[split.start():]
        kind, start, label = flow_period(text[:match.start()], month)
        row = {'month': month, 'period_kind': kind, 'period_start': month[:5] + f'{start:02d}',
               'period_end': month, 'period_label': label,
               'household_total': amount(household, r'住户(?:部门)?贷款'),
               'household_short': amount(household, '短期贷款'),
               'household_long': amount(household, '中长期贷款'),
               'corporate_total': amount(corporate, r'(?:企[（(]事[）)]业单位|非金融企业及机关团体)贷款'),
               'corporate_short': amount(corporate, '短期贷款'),
               'corporate_long': amount(corporate, '中长期贷款'),
               'corporate_bills': amount(corporate, '票据融资'),
               'nonbank': amount(corporate, '非银行业金融机构贷款')}
        candidates.append(row)
    assert candidates and all(row == candidates[0] for row in candidates), 'missing/conflicting department breakdown'
    return candidates[0], text


def monthly_changes(frame):
    """Difference only against an available predecessor YTD sum; never backfill."""
    outputs = []; cumulative = None; previous = None
    for row in frame.sort_values('month').to_dict('records'):
        month = pd.Period(row['month'], 'M')
        if previous is None or month != previous + 1 or month.month == 1:
            cumulative = None
        values = {field: row[field] for field in FIELDS}
        result = {key: row[key] for key in ['month', 'available_at', 'release_at', 'original_sha256']}
        if row['period_kind'] == 'monthly' or month.month == 1:
            result.update(values); result['basis'] = 'printed_monthly'
            if month.month == 1: cumulative = values.copy()
            elif cumulative is not None: cumulative = {f: cumulative[f] + values[f] for f in FIELDS}
        elif cumulative is not None:
            result.update({f: values[f] - cumulative[f] for f in FIELDS})
            result['basis'] = 'current_YTD_minus_previously_available_YTD'
            cumulative = values.copy()
        else:
            result.update({f: None for f in FIELDS})
            result['basis'] = 'missing_predecessor_YTD'
            cumulative = values.copy()
        result['previous_observation_month'] = str(previous) if previous is not None else None
        result['revision_boundary'] = 'Cross-release difference can include revisions; it is not certified as an exact unrevised monthly flow.'
        outputs.append(result); previous = month
    return pd.DataFrame(outputs)


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()['state']; mandate = deepcopy(ledger.mandate(before))
    assert before['lease'] is None and TRIAL not in before['trials'] and not OUT.exists()
    assert mandate['plan_allocation'] == {'engineering': 36, 'research': 12}
    mandate['plan_allocation'] = {'engineering': 37, 'research': 11}
    ledger.revise({'mandate': mandate,
        'reason': 'Transfer one unused research slot to verify62 captured PBOC loan compositions and period definitions; total48 and old usage/scientific gates unchanged.',
        'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md')})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']:
        assert before[key] == revised[key], key
    store = CentralStore(); history = store.freeze_tree(ROOT / 'artifacts/aer-history-v14')
    direction = 'pboc-loan-composition-original-release-source'
    ledger.direction({'direction_id': direction,
        'mechanism': '央行已捕获原始发布中住户及企业信贷分项、月度与累计口径的来源核验',
        'difference': 'Source preparation only. New consumed department/loan-maturity fields are not the old M1-M2 or total-social-financing stock formulas.',
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable',
        'first_falsifier': 'Missing raw-byte identity, field, original publication clock or reporting-period identity prevents full source admission.',
        'priority_reason': 'Captured PBOC M2 release pages also print household/corporate/bill financing. A spot check found both monthly and cumulative regimes, requiring explicit normalization.',
        'memory_query': '中长期贷款; M1; credit impulse',
        'memory_application': 'I95/I124 used M1-M2 and aggregate social-financing states. H01 source-pending and A196-06 closed credit-absorption results persist. No globally new alpha or causal credit shock is claimed.'})
    ledger.decide({'mode': 'focused', 'direction_id': direction,
        'reason': 'Read and freeze complete source semantics before any credit-composition trading hypothesis.',
        'next_action': 'Extract all62 releases; preserve original periods and expose gaps in any chronological monthly conversion.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-04-01', 'end': '2026-05-31'},
        'expected': 'The62 captured releases may provide complete printed loan composition. A monthly conversion may remain incomplete because the source begins in April2021.',
        'falsifier': 'Any unknown field, period, date or mismatched hash is retained as a source gap; cumulative values cannot silently become monthly observations.',
        'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 67108864},
        'memory_application': 'This is data preparation and staging of original PBOC bytes previously outside qr_object, not a strategy or a rewrite of old first-vintage claims.',
        'diagnostic_question': 'Are printed loan components, their reporting periods and original publication clocks complete, and which monthly differences can actually be formed?',
        'diagnostic_code_ref': ref(__file__),
        'data_refs': [history, ref(SOURCE / 'documents.json'), ref(SOURCE / 'source_contract.json'),
                      ref(ROOT / 'tools/aer_pmi_components_source.py')],
        'source_contract': {'required_months': 62, 'fields': FIELDS, 'units': 'CNY100million',
            'original_period_required': True, 'network_calls': 0, 'candidate_returns_forbidden': True,
            'monthly_conversion': 'Only use printed monthly flow or current YTD minus an earlier-available YTD/sum; missing predecessor remains missing.',
            'availability': 'Same original publication date20:00 Asia/Shanghai, or actual publication timestamp if later; date-only pages not admitted.'}})
    token = ledger.claim(TRIAL, owner='primary-agent-credit-source', lease_seconds=900)['token']
    OUT.mkdir(); started = time.perf_counter(); finished = False
    try:
        records = [r for r in read_json(SOURCE / 'documents.json')['rows'] if r['series_id'] == 'm2_yoy']
        assert [r['observation_month'] for r in records] == [str(x) for x in pd.period_range('2021-04', '2026-05', freq='M')]
        rows = []; proofs = []; errors = []
        for record in records:
            month = record['observation_month']
            try:
                source = Path(record['path']); assert file_hash(source) == record['sha256'], 'raw hash mismatch'
                raw = source.read_text(encoding='utf-8'); row, text = extract_loans(raw, month)
                timestamp = record['release_timestamp_text']; assert timestamp, 'publication timestamp absent'
                release = pd.Timestamp(timestamp)
                assert re.sub(r'\s+', '', timestamp) in text, 'timestamp not present in raw page'
                assert release > pd.Period(month, 'M').end_time, 'release precedes month end'
                m2 = re.findall(r'广义货币[（(]M2[）)]余额[^%]+?同比增长([0-9.]+)%', text)
                assert m2 and all(float(v) == float(record['initial_value']) for v in m2), 'old M2 identity differs'
                row.update(release_at=release, available_at=max(release, release.normalize() + pd.Timedelta(hours=20)),
                           original_sha256=record['sha256'], url=record['url'])
                dest = OUT / 'raw' / (month + '.html'); dest.parent.mkdir(exist_ok=True)
                shutil.copy2(source, dest); assert file_hash(dest) == record['sha256']
                rows.append(row); proofs.append({**record, 'new_raw_file': dest.relative_to(OUT).as_posix()})
            except (AssertionError, ValueError, OSError) as exc:
                errors.append({'month': month, 'error': type(exc).__name__ + ': ' + str(exc)})
        frame = pd.DataFrame(rows, columns=['month', 'period_kind', 'period_start', 'period_end', 'period_label',
                                         *FIELDS, 'release_at', 'available_at', 'original_sha256', 'url'])
        frame.to_parquet(OUT / 'printed_loan_flows.parquet', index=False)
        monthly = monthly_changes(frame)
        monthly.to_parquet(OUT / 'release_based_monthly_changes.parquet', index=False)
        gaps = monthly.loc[monthly[FIELDS].isna().any(axis=1), 'month'].tolist() if len(monthly) else []
        ready = len(rows) == 62 and not errors
        result = {'status': 'inconclusive' if ready else 'blocked_qualification',
            'printed_source_complete': ready, 'source_ready_for_development': ready and not gaps,
            'required_months': 62, 'recovered_months': len(rows), 'errors': errors,
            'monthly_conversion_gaps': gaps, 'period_counts': frame.period_kind.value_counts().to_dict(),
            'monthly_basis_counts': monthly.basis.value_counts().to_dict() if len(monthly) else {},
            'new_market_calls': 0, 'candidate_designed': False, 'candidate_returns': None,
            'original_panel_scope': 'Existing economic panel consumed M2 headline; this adds explicitly dated department/maturity flow amounts.',
            'limitations': ['Captured original-month official pages were obtained later, not contemporaneously in2021.',
                'Cumulative cross-release differences may include historical revisions and cannot be labelled exact first-release monthly flows.',
                'Loan categories need not exhaust total loans; no accounting residual is forced to zero.',
                'Loan composition does not itself identify credit supply versus demand or qualify H01 social financing.'],
            'next_action': 'Resolve missing source periods and revision semantics before any new economic design; preserve all related closed definitions.'}
        write_json(OUT / 'result.json', result); write_json(OUT / 'source-proofs.json', proofs)
        write_json(OUT / 'allocation-preservation.json', {'old': before['used'], 'unchanged': revised['used'],
                                                        'allocation': mandate['plan_allocation']})
        shutil.copy2(__file__, OUT / Path(__file__).name)
        bundle = store.freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter() - started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': f'Printed loan source{len(rows)}/62; monthly gaps={gaps}; errors={len(errors)}.',
                'explanation': 'Preserving reporting periods separates actual printed observations from cross-release differences and prevents cumulative-monthly splicing.',
                'memory_application': 'Retain I95/I124 aggregate-credit families, H01 pending and old credit-absorption failures; this is no new payoff evidence.',
                'failure_boundary': 'No candidate designed. Formal monthly admission still requires the exposed gaps and source-version interpretation to be resolved.',
                'next_action': result['next_action']})
        finished = True
        ledger.converge({'direction_id': direction, 'verdict': 'inconclusive',
            'reason': 'Printed loan source audit completed; source normalization limits remain explicit.',
            'failure_boundary': 'No economic hypothesis evaluated.', 'reopen_condition': 'Specific missing original source or identified source defect.',
            'next_action': result['next_action']})
        write_json(ROOT / 'reports/aer-credit-composition-source.json', {'result': result, 'evidence_ref': bundle,
                                                                       'handoff': ledger.handoff(compact=True)})
        print(json.dumps(result, ensure_ascii=False))
    except Exception as exc:
        if not finished: ledger.fail(token, kind='implementation', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    main()
