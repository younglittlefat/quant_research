"""Preserve PBOC flow periods, signed units, and information-time normalization."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest


@pytest.fixture
def source(monkeypatch):
    root = Path(__file__).resolve().parents[1] / 'tools'
    monkeypatch.syspath_prepend(str(root))
    spec = importlib.util.spec_from_file_location('credit_composition_fixture', root / 'aer_credit_composition_source.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize('prefix,kind,start', [
    ('前两个月人民币贷款增加6.37万亿元。', 'year_to_date', '2024-01'),
    ('前两个月人民币贷款增加6.37万亿元。2月份人民币贷款增加1.45万亿元。', 'monthly', '2024-02'),
])
def test_period_binds_to_department_breakdown_and_signed_units(source, prefix, kind, start):
    html = '<p>' + prefix + ('分部门看，住户贷款增加3894亿元，其中，短期贷款减少1340亿元，中长期贷款增加5234亿元；'
        '企（事）业单位贷款增加5.43万亿元，其中，短期贷款增加1.99万亿元，中长期贷款增加4.6万亿元，'
        '票据融资减少1.25万亿元；非银行业金融机构贷款增加4294亿元。</p>')
    row, _ = source.extract_loans(html, '2024-02')
    assert (row['period_kind'], row['period_start']) == (kind, start)
    assert row['household_short'] == -1340 and row['corporate_bills'] == -12500
    assert row['corporate_long'] == 46000 and row['corporate_total'] == 54300


def test_unknown_or_mismatched_reporting_period_is_rejected(source):
    with pytest.raises(AssertionError, match='inconsistent period'):
        source.flow_period('前五个月人民币贷款增加10万亿元。', '2024-04')


def test_no_backfill_across_unknown_ytd_and_future_revision_does_not_change_prior_month(source):
    rows = []
    for month, kind, value in [('2021-04', 'monthly', 4), ('2021-05', 'monthly', 5),
                               ('2021-06', 'year_to_date', 21), ('2021-07', 'monthly', 7),
                               ('2021-08', 'year_to_date', 36), ('2022-01', 'monthly', 10)]:
        rows.append({'month': month, 'period_kind': kind, 'available_at': month + '-28',
                     'release_at': month + '-28', 'original_sha256': month,
                     **{field: value for field in source.FIELDS}})
    frame = pd.DataFrame(rows)
    normal = source.monthly_changes(frame)
    assert normal.loc[2, 'basis'] == 'missing_predecessor_YTD'
    assert pd.isna(normal.loc[2, 'corporate_long'])
    assert normal.loc[4, 'corporate_long'] == 8 and normal.loc[5, 'corporate_long'] == 10
    changed = frame.copy(); changed.loc[4, source.FIELDS] = 100
    pd.testing.assert_frame_equal(normal.iloc[:4], source.monthly_changes(changed).iloc[:4])


@pytest.fixture
def common(monkeypatch):
    root = Path(__file__).resolve().parents[1] / 'tools'
    monkeypatch.syspath_prepend(str(root))
    spec = importlib.util.spec_from_file_location('credit_common_fixture', root / 'aer_credit_common_source.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def test_household_purpose_amounts_are_not_maturity_amounts(common):
    html = ('4月份人民币贷款增加6454亿元。住户贷款减少2170亿元。其中，住房贷款减少605亿元；'
            '不含住房贷款的消费贷款减少1044亿元；经营贷款减少521亿元。'
            '企（事）业单位贷款增加5784亿元，其中，短期贷款减少1948亿元，中长期贷款增加2652亿元，'
            '票据融资增加5148亿元。非银行业金融机构贷款增加1379亿元。')
    row, _ = common.extract_common(html, '2022-04')
    assert row['household_short'] is None and row['household_long'] is None
    assert row['corporate_short'] == -1948 and row['corporate_long'] == 2652
    assert row['household_total'] == -2170 and row['period_kind'] == 'monthly'


def test_derived_month_records_all_predecessor_sources(common):
    frame = pd.DataFrame([
        {'month': '2021-03', 'period_kind': 'year_to_date', 'original_sha256': 'march', 'available_at': '2021-04-12'},
        {'month': '2021-04', 'period_kind': 'monthly', 'original_sha256': 'april', 'available_at': '2021-05-12'},
        {'month': '2021-05', 'period_kind': 'monthly', 'original_sha256': 'may', 'available_at': '2021-06-10'},
        {'month': '2021-06', 'period_kind': 'year_to_date', 'original_sha256': 'june', 'available_at': '2021-07-09'},
    ])
    rows = common.dependencies(frame)
    assert rows[0]['monthly_value_source_sha256'] == []
    assert rows[1]['monthly_value_source_sha256'] == ['april']
    assert rows[3]['monthly_value_source_sha256'] == ['march', 'april', 'may', 'june']
