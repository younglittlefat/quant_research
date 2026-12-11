"""Seal the parent's FIRE73 human interpretation and narrow rights/tie checks."""
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
BATCH = 'fire-ten-rounds-20261002'
RUN = 'research-4d4f36dbb67c48f2b42c3bfbf5176a46'
CHILD = Path('D:/git/quant-research-fire-ten-20261002-05')
SOURCE = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / BATCH


def main():
    destination = REPORT / 'receipts/round-05/human-interpretation-check.json'
    assert not destination.exists()
    first = ROOT / 'artifacts' / BATCH / 'round-05-first-metric-check.json'
    rest = ROOT / 'artifacts' / BATCH / 'round-05-remaining-metric-check.json'
    receipts = [read_json(first), read_json(rest)]
    records = [row for receipt in receipts for row in receipt['records']]
    native = {row['comparison']['item_id']: row for receipt in receipts for row in receipt['native_comparisons']}
    assert len(records) == 155 and len(native) == 5
    assert all(row['status'] == 'passed' for row in records)
    assert sum(row['nonBase_participation_checked'] for row in records) == 130
    assert sum(row['cash_coverage_checked'] for row in records) == 60
    store = CentralStore()
    session, revision = store.get('research_session', 'bank_fire_cashflow/' + RUN)
    current = {row['item_id']: row for row in session['comparisons']}
    refs = [reference(Path(__file__)), reference(first), reference(rest),
            reference(REPORT / 'round-05-economic-interpretation.md')]
    for item, row in native.items():
        assert current[item]['accounts'] == row['comparison']['accounts']
        assert current[item]['account_root'] == row['comparison']['account_root']
        assert row['observed']['complete'] and not row['observed']['errors']
        refs.append(reference(CHILD / 'reports' / RUN / 'candidates' / item / 'review.md'))
        for name in ('metrics.json', 'source-diagnostic.json', 'selected-source-counts.json',
                     'qualification.json', 'active-window.json', 'reserve-semantics.json'):
            refs.append(reference(SOURCE / 'analysis' / item / name))
        for name in ('company-action-note.json', 'company-action-date-correction.json'):
            path = SOURCE / 'analysis' / item / name
            if path.exists():
                refs.append(reference(path))
    corporate = []
    for item, role in (('FIRE73-04', 'reverse'), ('FIRE73-05', 'candidate'),
                       ('FIRE73-05', 'candidate_cost'), ('FIRE73-05', 'candidate_delay'),
                       ('FIRE73-05', 'candidate_withdrawal'), ('FIRE73-05', 'candidate_withdrawal_cost')):
        comp = current[item]
        account = comp['accounts'][role]
        tables, _ = RunStore(comp['account_root']).load_account(account['account_id'], account['identity'], required=True)
        positions = tables['positions']
        zero = positions.loc[positions.position_after.gt(0) & positions.market_value.eq(0)]
        codes = sorted(zero.ts_code.unique())
        expected = ['601028.SH'] if item == 'FIRE73-04' else ['002013.SZ', '601028.SH']
        assert codes == expected
        assert len(zero) == (150 if item == 'FIRE73-04' else 829)
        assert zero.trade_date.nunique() == (150 if item == 'FIRE73-04' else 679)
        details = []
        for code in codes:
            subset = zero.loc[zero.ts_code.eq(code)]
            fills = tables['orders'].loc[tables['orders'].ts_code.eq(code) & tables['orders'].fill_quantity.gt(0)]
            if code == '002013.SZ':
                assert not fills.empty and str(fills.trade_date.min().date()) > '2022-10-26'
            details.append({'ts_code': code, 'zero_mark_rows': len(subset),
                            'first_zero_date': str(subset.trade_date.min().date()),
                            'positive_fill_dates': sorted(str(day.date()) for day in fills.trade_date.unique()),
                            'net_contribution_cny': float(positions.loc[positions.ts_code.eq(code), 'pnl_contribution_cny'].sum())})
        corporate.append({'item': item, 'role': role, 'account_id': account['account_id'],
                          'zero_mark_rows': len(zero), 'distinct_zero_mark_sessions': int(zero.trade_date.nunique()),
                          'codes': details})
    selected_path = SOURCE / 'analysis/FIRE73-05/selected-source-counts.json'
    selected = read_json(selected_path)
    ties = [row for row in selected['run_boundary_ties'] if row['role'] == 'candidate']
    assert len(ties) == 15
    assert sum(row['unselected_names_at_score'] > 0 for row in ties) == 14
    assert sum(len(row['selected_at_score']) for row in ties) == 116
    originals_path = SOURCE / 'company-action-originals/index.json'
    originals = read_json(originals_path)
    assert len(originals['originals']) == 4
    refs.append(reference(originals_path))
    refs.append(reference(CHILD / 'reports' / RUN / 'receipts/issuer-originals-archive.json'))
    for row in originals['originals']:
        ref = row['original_ref']
        assert file_hash(Path(ref['path'])) == ref['sha256']
        refs.append(ref)
    refs.extend(reference(path) for path in (CHILD / 'reports' / RUN).rglob('*correction*.json'))
    refs = list({(ref['path'], ref['sha256']): ref for ref in refs}.values())
    archive = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    result = {'run_id': RUN, 'session_revision_at_check': revision, 'status': 'passed',
              'human_reviews_read': sorted(native), 'native_roles': 155, 'native_period_summaries': 310,
              'nonBase_participation': 130, 'cash_checks': 60, 'parent_backtests': 0,
              'company_action_book_checks': corporate, 'public_originals_read': originals['originals'],
              'tie_check': {'candidate_formations': 15, 'forms_with_unselected_same_score': 14,
                            'selected_boundary_seats': 116, 'total_selected_seats': 150,
                            'limitation': 'Code ascending and industry cap affect selection; seats are repeated, not independent events.'},
              'conclusion': '01-04 exact upgrade claims closed; 05 retains only a descriptive local return clue under frozen valuations. No formal replacement or certified Base. Rights and corporate-action mapping remain incomplete; no addback or hypothetical repaired account.',
              'refs': refs, 'archive': archive, 'NAS_readback': True}
    write_json(destination, result)
    store.archive_evidence([reference(destination)], ROOT)
    store.resolve(reference(destination)['sha256'])
    print('FIRE73 human interpretation, six affected roles, four official originals and tie evidence verified and archived.', flush=True)


if __name__ == '__main__':
    main()
