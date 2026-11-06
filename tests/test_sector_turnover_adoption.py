import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.continuity.contracts import environment_identity
from quant_research_signal_runtime import adapter
from quant_research_signals import preparation, sector
from quant_research_signals.model import AdmittedInput, SignalError, SignalSpec


def inputs():
    dates = pd.bdate_range('2020-01-01', periods=65)
    formation = dates[50]
    raw = pd.DataFrame([{'trade_date': day, 'ts_code': code, 'close_price': 10., 'adj_factor': 1.}
                        for day in dates for code in ('A', 'B')])
    daily = pd.DataFrame([{'trade_date': day, 'ts_code': code, 'turnover_rate': value}
                          for day in dates for code, value in (('A', 1.), ('B', 2.))])
    base = pd.DataFrame([{'formation_date': day, 'ts_code': code, 'subindustry': 'broker', 'target_weight': .5}
                         for day in (formation, dates[-1]) for code in ('A', 'B')])
    financial = pd.DataFrame([
        {'formation_date': formation, 'ts_code': 'A', 'subindustry': 'broker', 'target_weight': .5},
        {'formation_date': formation, 'ts_code': 'C', 'subindustry': 'bank', 'target_weight': .5},
    ])
    memberships = pd.DataFrame([
        {'ts_code': code, 'subindustry': 'broker', 'in_date': dates[0], 'out_date': dates[-1]}
        for code in ('A', 'B')
    ])
    return {'raw_daily': raw, 'daily_basic': daily, 'base_targets': base,
            'prices': pd.DataFrame({'trade_date': dates}), 'financial_targets': financial,
            'memberships': memberships}


def test_turnover_formation_and_clipping_are_causal():
    source = inputs()
    prepared = adapter.prepare_sector_turnover(source)
    result = sector.turnover_stability(prepared)
    day = pd.Timestamp(source['base_targets'].formation_date.iloc[0])
    assert result.decisions.tolist() == [day]
    assert result.targets['candidate'].target_weight.tolist() == [.4, .6]
    trace = result.explanation['trace']['candidate']
    assert trace.score.tolist() == [1.01e12, 1.99e12]
    changed = inputs()
    changed['daily_basic'].loc[changed['daily_basic'].trade_date >= day, 'turnover_rate'] = 999.
    later = sector.turnover_stability(adapter.prepare_sector_turnover(changed))
    for role in result.targets:
        pd.testing.assert_frame_equal(result.targets[role], later.targets[role], check_exact=True)
        pd.testing.assert_frame_equal(result.receipts[role], later.receipts[role], check_exact=True)


def test_turnover_rejects_duplicate_source_rows():
    source = inputs()
    source['daily_basic'] = pd.concat([source['daily_basic'], source['daily_basic'].iloc[[0]]], ignore_index=True)
    with pytest.raises(SignalError, match='duplicate daily turnover'):
        adapter.prepare_sector_turnover(source)


def test_turnover_rejects_overlapping_historical_subindustries():
    source = inputs()
    day = source['prices'].trade_date.iloc[10]
    conflict = pd.DataFrame([{'ts_code': 'A', 'subindustry': 'insurer', 'in_date': day, 'out_date': day}])
    source['memberships'] = pd.concat([source['memberships'], conflict], ignore_index=True)
    with pytest.raises(EvidenceError, match='ambiguous historical financial subindustry'):
        adapter.prepare_sector_turnover(source)


def test_public_entry_rejects_skipping_membership_validation():
    source = inputs()
    view = AdmittedInput(source, {}, ())
    definition = {'item_id': 'fixture', 'lane': 'financial_sector_tactical_allocation',
                  'hypothesis': 'fixture', 'formula': 'fixture', 'formula_key': 'fixture',
                  'comparison': 'fixture'}
    spec = SignalSpec(definition, sector.turnover_stability, {},
                      {'prepared_values': adapter.fingerprint(source)}, adapter.source_identity(),
                      {'timezone': 'Asia/Shanghai', 'information_cutoff': '23:59', 'execution': 'T+1'},
                      ('candidate', 'control', 'reverse', 'random', 'financial', 'bank'), (),
                      environment=environment_identity(), preparation=preparation.sector_turnover)
    with pytest.raises(SignalError, match='requires the shared membership validation'):
        adapter.build_signal(spec, view)
