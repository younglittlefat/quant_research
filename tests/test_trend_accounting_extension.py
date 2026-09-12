import pandas as pd
import pytest

from trend_history_accounting_extension import mapping_tail, merge_financial, pit_tail


def test_original_strict_publication_and_reporting_period_selector():
    raw = pd.DataFrame([
        ('000001.SH', '20260601', '20260603', '20260331', '1', 2.),
        ('000001.SH', '20260530', '20260530', '20251231', '1', 1.),
        ('000002.SH', '20260601', '20260601', '20260331', '2', 9.),
        ('000003.SH', '20200101', '20200101', '20191231', '1', 8.),
    ], columns=['ts_code', 'ann_date', 'f_ann_date', 'end_date', 'report_type', 'value'])
    result = pit_tail(raw, pd.DatetimeIndex(['2026-06-03', '2026-06-04']), list(raw.ts_code))
    assert result.ts_code.eq('000001.SH').all()
    assert result.value.tolist() == [1., 2.]
    assert result.visible.lt(result.formation_date).all()


def test_index_snapshot_is_strictly_before_formation_and_age_bounded():
    original = pd.DataFrame([('ETF', 'IDX')], columns=['etf_code', 'index_code'])
    weights = pd.DataFrame([('IDX', '20260601', '000001.SH', 100.), ('IDX', '20260603', '000002.SH', 100.)],
                           columns=['index_code', 'trade_date', 'con_code', 'weight'])
    result = mapping_tail(original, weights, pd.DatetimeIndex(['2026-06-03', '2026-06-04', '2027-01-01']))
    assert result.con_code.tolist() == ['000001.SH', '000002.SH']
    assert result.constituent_weight.eq(1).all()


def test_current_financial_merge_keeps_distinct_versions_and_rejects_conflicts():
    columns = ['ts_code', 'ann_date', 'f_ann_date', 'end_date', 'report_type', 'update_flag', 'value']
    old = pd.DataFrame([('A', '20260601', '20260601', '20260331', '1', '0', 1.),
                        ('A', '20260501', '20260501', '20260331', '1', '0', .5)], columns=columns)
    new = old.iloc[:1].copy()
    new['value'] = 2.
    merged, receipt = merge_financial(old, new, ['value'])
    assert merged.value.tolist() == [.5, 2.] and receipt['old_key_rows_replaced'] == 1
    with pytest.raises(AssertionError, match='conflicting numeric versions'):
        merge_financial(old, pd.concat([old.iloc[:1], new]), ['value'])
