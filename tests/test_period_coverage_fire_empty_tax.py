"""Derived flow fixtures; no funds or research-state mutation."""
from copy import deepcopy
import pandas as pd
import pytest
from quant_research.continuity.period_coverage import analyze


def case():
    days=['2025-12-31','2026-01-05','2026-01-06']
    tables={'daily_equity':pd.DataFrame({'trade_date':days,'daily_return':[0.,0.,0.],
        'nav_cny':[100000.,100000.,100000.],'cash_cny':[100000.,100000.,100000.],
        'withdrawal_cny':[0.,10000.,0.],'unmet_withdrawal_cny':[0.,20000.,0.],
        'reserve_cny':[8000.]*3,'total_wealth_cny':[100000.]*3}),
        'orders':pd.DataFrame({'trade_date':days,'dividend_tax_cny':[0.,0.,0.]}),
        'tax_ledger':pd.DataFrame(),
        'corporate_actions':pd.DataFrame({'trade_date':days,'phase':['pay_close','pay_close','record_close'],
                                         'cash':[100.,3461.58,900.]}),
        'positions':pd.DataFrame({'trade_date':days,'ts_code':['fixture']*3,
                                 'position_before':[0.]*3,'pnl_contribution_cny':[0.]*3}),
        'accounting':pd.DataFrame({'trade_date':days,'cash_before':[100000.]*3})}
    plan={'sessions':days,'as_of':'2026-01-06T16:00:00+08:00','plan_sha256':'fixture',
          'regimes':[{'id':'late','start':days[1],'end':days[2]}]}
    return tables,{'initial_cash':100000.,'fire':True},plan


@pytest.mark.parametrize('taxes',[pd.DataFrame(),pd.DataFrame(columns=['trade_date','tax_cny'])])
def test_present_native_empty_tax_is_zero_with_zero_order_evidence(taxes):
    tables,identity,plan=case();tables['tax_ledger']=taxes
    before=deepcopy(tables);out=analyze(tables,identity,plan)
    row=out['periods']['year_2026']
    assert row['flow_totals']['dividend_tax_cny']==0.
    assert row['flow_totals']['paid_distribution_cny']==3461.58
    assert row['flow_totals']['net_paid_distribution_cny']==3461.58
    assert row['net_paid_distribution_to_requested_withdrawal']==pytest.approx(.115386)
    assert not row['missing_fire_fields']
    for name in tables:pd.testing.assert_frame_equal(tables[name],before[name])


def test_missing_tax_table_retains_unknown_coverage():
    tables,identity,plan=case();del tables['tax_ledger']
    row=analyze(tables,identity,plan)['periods']['continuous']
    assert 'dividend_tax_cny' not in row['flow_totals']
    assert 'net_paid_distribution_cny' not in row['flow_totals']
    assert row['net_paid_distribution_to_requested_withdrawal'] is None
    assert 'missing tax_ledger' in row['missing_fire_fields']


def test_normal_nonzero_tax_is_cut_by_actual_payment_and_tax_dates():
    tables,identity,plan=case()
    tables['tax_ledger']=pd.DataFrame({'trade_date':['2025-12-31','2026-01-05','2026-01-05'],
                                      'tax_cny':[7.,10.,3.]})
    tables['orders']['dividend_tax_cny']=[7.,13.,0.]
    out=analyze(tables,identity,plan)['periods']
    assert out['continuous']['flow_totals']['dividend_tax_cny']==20.
    assert out['year_2025']['flow_totals']['net_paid_distribution_cny']==93.
    assert out['year_2026']['flow_totals']['net_paid_distribution_cny']==pytest.approx(3448.58)
    assert out['regime_late']['flow_totals']['dividend_tax_cny']==13.
    assert out['year_2026']['net_paid_distribution_to_requested_withdrawal']==pytest.approx(3448.58/30000.)


@pytest.mark.parametrize('taxes',[pd.DataFrame({'bad':[1]}),
    pd.DataFrame({'trade_date':['bad'],'tax_cny':[0.]}),
    pd.DataFrame({'trade_date':['2026-01-05'],'tax_cny':[float('nan')]}),
    pd.DataFrame({'trade_date':['2026-01-05'],'tax_cny':pd.Series([pd.NA],dtype='Float64')})])
def test_bad_nonempty_tax_schema_or_values_do_not_become_zero(taxes):
    tables,identity,plan=case();tables['tax_ledger']=taxes
    row=analyze(tables,identity,plan)['periods']['continuous']
    assert 'dividend_tax_cny' not in row['flow_totals']
    assert row['net_paid_distribution_to_requested_withdrawal'] is None
    assert any(x.startswith('invalid tax_ledger') for x in row['missing_fire_fields'])


@pytest.mark.parametrize('values',[[1.,0.,0.],[1.,-1.,0.],[float('nan'),0.,0.],
                                  pd.Series([pd.NA,0.,0.],dtype='Float64')])
def test_empty_tax_conflicting_or_invalid_orders_stays_unknown(values):
    tables,identity,plan=case();tables['orders']['dividend_tax_cny']=values
    row=analyze(tables,identity,plan)['periods']['year_2026']
    assert 'net_paid_distribution_cny' not in row['flow_totals']
    assert row['net_paid_distribution_to_requested_withdrawal'] is None
    assert any(x.startswith('empty tax_ledger') for x in row['missing_fire_fields'])


def test_empty_tax_without_order_evidence_stays_unknown_but_no_orders_is_zero():
    tables,identity,plan=case();tables.pop('orders')
    row=analyze(tables,identity,plan)['periods']['continuous']
    assert row['net_paid_distribution_to_requested_withdrawal'] is None
    tables['orders']=pd.DataFrame()
    row=analyze(tables,identity,plan)['periods']['continuous']
    assert row['flow_totals']['dividend_tax_cny']==0.
    assert row['flow_totals']['net_paid_distribution_cny']==3561.58
