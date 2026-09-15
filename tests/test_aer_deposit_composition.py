"""Guard the deposit-specific period and original release chronology."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest


@pytest.fixture
def source(monkeypatch):
    root = Path(__file__).resolve().parents[1] / 'tools'; monkeypatch.syspath_prepend(str(root))
    spec = importlib.util.spec_from_file_location('deposit_fixture', root / 'aer_deposit_composition_source.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def test_deposit_period_does_not_follow_loan_period_or_post_breakdown_totals(source):
    html = ('一季度人民币贷款增加10万亿元。一季度人民币存款增加8.35万亿元。'
            '住户存款增加6.68万亿元，非金融企业存款增加2574亿元，财政性存款减少1633亿元，'
            '非银行业金融机构存款增加1.17万亿元。3月份，人民币存款增加3.63万亿元。')
    row, _ = source.extract_deposits(html, '2021-03')
    assert row['period_kind'] == 'year_to_date' and row['period_start'] == '2021-01'
    assert row['household_deposit'] == 66800 and row['fiscal_deposit'] == -1633


def test_interleaved_cumulative_commentary_is_not_a_monthly_category(source):
    html = ('4月份人民币存款增加909亿元。住户存款减少7032亿元，同比少减8677亿元。'
            '非金融企业存款减少1210亿元，同比少减2346亿元。前4个月住户存款和非金融企业存款分别增加7.12万亿元和1.27万亿元。'
            '4月份财政性存款增加410亿元，非银行业金融机构存款增加6716亿元。')
    row, _ = source.extract_deposits(html, '2022-04')
    assert row['period_kind'] == 'monthly' and row['household_deposit'] == -7032
    assert row['fiscal_deposit'] == 410 and row['corporate_deposit'] == -1210
    with pytest.raises(AssertionError, match='period absent'):
        source.deposit_period('4月份人民币贷款增加909亿元。', '2022-04')


def test_unknown_predecessor_and_future_revision_preserved(source):
    frame = pd.DataFrame([{'month': month, 'period_kind': kind, 'original_sha256': month,
        'available_at': month + '-28', 'release_at': month + '-28', **{f: v for f in source.FIELDS}}
        for month, kind, v in [('2021-03', 'year_to_date', 10), ('2021-04', 'monthly', -2),
                              ('2021-05', 'monthly', 3), ('2021-06', 'year_to_date', 20)]])
    result = source.monthly_deposit_changes(frame)
    assert result.loc[0, 'basis'] == 'missing_predecessor_YTD'
    assert pd.isna(result.loc[0, 'fiscal_deposit']) and result.loc[3, 'fiscal_deposit'] == 9
    changed = frame.copy(); changed.loc[3, source.FIELDS] = 1000
    pd.testing.assert_frame_equal(result.iloc[:3], source.monthly_deposit_changes(changed).iloc[:3])
    lineage = source.dependencies(frame)
    assert lineage[3]['monthly_value_source_sha256'] == ['2021-03', '2021-04', '2021-05', '2021-06']
