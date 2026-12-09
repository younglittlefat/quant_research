"""Unit tests for observatory lookahead annotations, dividend deliveries, and R89+ formed reviews."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quant_research_observatory.app import create_app
from quant_research_observatory.data import ObservatoryData, project_index
from quant_research_observatory.lookahead import AER_AUDIT_PATH, FIRE_AUDIT_PATH, comparison_digest, annotate_snapshot, classify_strategy
from test_observatory_app import service
from test_observatory_data import write_ref


WORKSPACE = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(('lane', 'path'), [
    ('adaptive_etf_rotation', AER_AUDIT_PATH), ('bank_fire_cashflow', FIRE_AUDIT_PATH),
])
def test_certificate_is_bound_to_current_owned_comparisons(tmp_path, lane, path):
    import json

    strategy = dict(lane=lane, id='a1', item_id='AER228-05', research_scope='quant_research')
    normal = dict(comparison_id='normal', record_key='task', research_scope='quant_research',
                  result_ref={'sha256': 'a' * 64}, qualification={'formation_authenticated': True})
    blocked = dict(normal, comparison_id='blocked', status='blocked', result_ref={'sha256': 'b' * 64})
    unrelated = dict(normal, research_scope='historical_reference', result_ref={'sha256': 'c' * 64})
    certificate = dict(usable=None, status='audit_limited', badge='证据受限',
                       findings=[dict(label='选择偏差', reason='历史窗口已暴露')])
    path = tmp_path / path
    path.parent.mkdir(parents=True)
    withdrawn = ['blocked'] if lane == 'bank_fire_cashflow' else []
    path.write_text(json.dumps({'strategies': {'a1': {
        'comparison_digest': comparison_digest([normal, blocked], withdrawn=withdrawn),
        'withdrawn_comparisons': withdrawn, 'verdict': certificate}}}), encoding='utf-8')
    assert classify_strategy(strategy, [blocked, unrelated, normal], workspace=tmp_path) == certificate
    assert classify_strategy(strategy, [dict(blocked, status='failed'), normal], workspace=tmp_path) == certificate
    if withdrawn:
        # FIRE47 has a completed central delivery pointing to a blocked withdrawal notice.
        assert classify_strategy(strategy, [normal, dict(blocked, status='completed')], workspace=tmp_path) == certificate
        changed_notice = dict(blocked, result_ref={'sha256': 'e' * 64})
        assert classify_strategy(strategy, [normal, changed_notice], workspace=tmp_path)['status'] == 'audit_pending'
    replaced = dict(normal, result_ref={'sha256': 'd' * 64})
    for comparisons in ([replaced, blocked], [normal], []):
        verdict = classify_strategy(strategy, comparisons, workspace=tmp_path)
        assert verdict['status'] == 'audit_pending'
        assert verdict['usable'] is None
    confirmed = dict(normal, qualification={'limitations': {'opening_full_session_bar_lookahead': {'status': 'confirmed'}}})
    verdict = classify_strategy(strategy, [confirmed, blocked], workspace=tmp_path)
    assert verdict['usable'] is False
    assert verdict['findings'] == certificate['findings']


def test_lookahead_classifies_dividend_trend_and_debiased_rounds():
    div = classify_strategy(
        {'id': 'dividend:DSZ04', 'lane': 'a_share_dividend_income', 'item_id': 'DSZ04', 'aliases': ['DSZ04']},
        workspace=WORKSPACE,
    )
    assert div['usable'] is False
    assert div['status'] == 'unusable_hard_lookahead'
    assert '不可用' in div['badge']

    ts88 = classify_strategy(
        {'id': 'cid88', 'lane': 'trend_following', 'item_id': 'TS88-09', 'aliases': ['TS88-09']},
        workspace=WORKSPACE,
    )
    assert ts88['usable'] is False
    assert ts88['status'] == 'unusable_hindsight_patching'
    assert '不可用' in ts88['badge']

    ts63 = classify_strategy(
        {'id': 'cid63', 'lane': 'trend_following', 'item_id': 'TS63-01', 'aliases': ['TS63-01']},
        workspace=WORKSPACE,
    )
    assert ts63['usable'] is False
    assert ts63['status'] == 'unusable_survivor_exposed'

    ts92 = classify_strategy(
        {'id': 'cid92', 'lane': 'trend_following', 'item_id': 'TS92-04', 'aliases': ['TS92-04']},
        comparisons=[{'qualification': {'formation_authenticated': True}}],
        workspace=WORKSPACE,
    )
    assert ts92['usable'] is True
    assert ts92['status'] == 'verified_debiased'
    assert '无前视认证' in ts92['badge']

    aer = classify_strategy(
        {'id': 'aer228', 'lane': 'adaptive_etf_rotation', 'item_id': 'AER228-05', 'aliases': ['AER228-05']},
        workspace=WORKSPACE,
    )
    assert aer['usable'] is False
    assert aer['status'] == 'unusable_hard_lookahead'

    opening_bug = classify_strategy(
        {'id': 'custom1', 'lane': 'trend_following', 'item_id': 'LEGACY-01', 'aliases': ['LEGACY-01']},
        comparisons=[{'qualification': {'limitations': {'opening_full_session_bar_lookahead': {'status': 'confirmed'}}}}],
        workspace=WORKSPACE,
    )
    assert opening_bug['usable'] is False
    assert opening_bug['status'] == 'unusable_hard_lookahead'


def test_formed_service_r92_review_projection_extracts_metrics_and_nav_refs(tmp_path):
    res_ref = write_ref(tmp_path, 'result.json', {
        'delivery_comparison_id': 'cmp-r92',
        'status': 'completed',
        'deployment_allowed': False,
        'qualification': {'formation_authenticated': True},
        'accounts': {
            'candidate:normal': {'account_id': 'cand_acc', 'manifest_sha256': '1' * 64, 'identity': {'initial_cash': 100000}},
            'Passive-Top20-Liq-20:normal': {'account_id': 'base_acc', 'manifest_sha256': '2' * 64, 'identity': {'initial_cash': 100000}},
        },
    })
    rev_ref = write_ref(tmp_path, 'review.json', {
        'comparison_id': 'cmp-r92',
        'candidate_id': 'cid-r92',
        'complete': True,
        'cohorts': {'Passive-Top20-Liq-20:normal': {'start': '2020-01-02', 'end': '2026-12-07', 'initial_cash': 100000}},
        'comparisons': {
            'Passive-Top20-Liq-20:normal': {
                'candidate': {'annual_return': 0.1228, 'max_drawdown': -0.5085, 'sharpe': 0.52, 'total_return': 1.15, 'sessions': 1679},
                'control': {'annual_return': 0.031, 'max_drawdown': -0.29, 'sharpe': 0.25, 'total_return': 0.22, 'sessions': 1679},
            },
        },
        'account_refs': [
            {'path': str(tmp_path / 'accounts' / 'cand_acc' / 'daily_equity.parquet'), 'sha256': 'a' * 64},
            {'path': str(tmp_path / 'accounts' / 'base_acc' / 'daily_equity.parquet'), 'sha256': 'b' * 64},
        ],
    })
    row = {
        'lane': 'trend_following',
        'comparison_id': 'cmp-r92',
        'candidate_id': 'cid-r92',
        'candidate_role': 'candidate:normal',
        'base_role': ['Passive-Full-Equal-20', 'Passive-Top20-Liq-20'],
        'start': '2020-01-02',
        'end': '2026-12-07',
        'initial_cash': 100000,
        'result_ref': res_ref,
        'economic_review_ref': rev_ref,
    }
    proj = ObservatoryData(store=object())._result_projection(row)
    assert proj['metrics_available'] is True
    assert proj['comparability'] == 'same_cohort_base'
    assert proj['metrics']['annual_return'] == 0.1228
    assert proj['base_metrics']['annual_return'] == 0.031
    assert proj['candidate_account']['nav_ref']['sha256'] == 'a' * 64
    assert proj['base_account']['nav_ref']['sha256'] == 'b' * 64


def test_dividend_delivery_projection_normalizes_drawdown_and_handles_unavailable(tmp_path):
    vr_ref = write_ref(tmp_path, 'review.json', {
        'accounts': {
            'DSZ04': {'normal': {'continuous': {
                'start': '2020-01-02', 'end': '2026-11-30', 'initial_cash': 1_000_000.0,
                'annual_return': 0.1996, 'max_drawdown': 0.1117, 'sharpe': 1.25, 'total_return': 2.35, 'sessions': 1674, 'status': 'verified',
            }}},
            'DSB01': {'normal': {'continuous': {'status': 'unavailable', 'reason': 'fractional bonus unresolved'}}},
            'base': {'normal': {'continuous': {
                'start': '2020-01-02', 'end': '2026-11-30', 'initial_cash': 1_000_000.0,
                'annual_return': 0.085, 'max_drawdown': 0.196, 'sharpe': 0.58, 'total_return': 0.72, 'sessions': 1674, 'status': 'verified',
            }}},
        },
    })
    res_ref = write_ref(tmp_path, 'res.json', {'schema': 'dividend-signed-v1', 'candidate': 'DSZ04'})
    repo = ObservatoryData(store=object())

    ok = repo._result_projection({
        'lane': 'a_share_dividend_income', 'comparison_id': 'div:z:DSZ04:continuous', 'candidate_id': 'dividend:DSZ04',
        'cohort': 'continuous', 'start': '2020-01-02', 'end': '2026-11-30', 'initial_cash': 1_000_000.0,
        'dividend_delivery': True, 'dividend_candidate': 'DSZ04', 'dividend_cohort_key': 'continuous',
        'base_role': 'base', 'result_ref': res_ref, 'dividend_verified_report_ref': vr_ref,
    })
    assert ok['metrics_available'] is True
    assert ok['metrics']['max_drawdown'] == -0.1117
    assert ok['base_metrics']['max_drawdown'] == -0.196
    assert ok['qualified'] is False

    blocked = repo._result_projection({
        'lane': 'a_share_dividend_income', 'comparison_id': 'div:b:DSB01:continuous', 'candidate_id': 'dividend:DSB01',
        'cohort': 'continuous', 'start': '2020-01-02', 'end': '2026-11-30', 'initial_cash': 1_000_000.0,
        'dividend_delivery': True, 'dividend_candidate': 'DSB01', 'dividend_cohort_key': 'continuous',
        'base_role': 'base', 'result_ref': res_ref, 'dividend_verified_report_ref': vr_ref,
    })
    assert blocked['metrics_available'] is False
    assert blocked['status'] == 'blocked'
    assert 'fractional bonus' in blocked['failure_reason']


def test_api_exposes_lookahead_stats_and_recent_spirals():
    task = {
        'record_key': 'trend_following/r92', 'revision': 'rev1', 'lane': 'trend_following', 'run_id': 'r92',
        'scope': 'research', 'started_at': '2026-12-08T15:00:00+00:00', 'round_number': 92,
        'mandate_sha256': 'a' * 64,
        'flow_identity': {k: 'a' * 64 for k in ('runner.py', 'continuity/session.py', 'adapters/storage.py')},
        'period_windows': [{'cohort': 'continuous', 'start': '2020-01-02', 'end': '2026-12-07'}],
    }
    comp = {
        'record_key': 'trend_following/r92', 'candidate_id': 'cid92', 'comparison_id': 'cmp92',
        'item_id': 'TS92-04', 'name': 'TS92-04', 'kind': 'campaign',
        'provider_id': 'b' * 64, 'plan_ref': {'path': 'p', 'sha256': 'c' * 64}, 'workload_ref': {'path': 'w', 'sha256': 'd' * 64},
        'start': '2020-01-02', 'end': '2026-12-07', 'initial_cash': 100000,
    }
    snap = project_index([task], [comp], [], [])
    snap.update(source_revision='rev-x', generated_at='2026-12-08', source={})
    annotate_snapshot(snap, workspace=WORKSPACE)
    svc = service()
    svc.workspace = WORKSPACE
    svc._snapshot = snap
    with TestClient(create_app(svc, start=False)) as client:
        ov = client.get('/api/overview').json()
        assert ov['lookahead_stats']['verified_debiased'] == 1
        assert any(s['id'] == 'trend-R92' for s in ov['recent_spirals'])
        lane = client.get('/api/lanes/trend_following').json()
        assert lane['strategies'][0]['lookahead']['status'] == 'verified_debiased'
        assert lane['strategies'][0]['round_label'] == 'R92'


def test_compute_live_twr_handles_capital_flows_and_short_windows():
    import json
    from quant_research_observatory.live import compute_live_twr

    # 3-day series with a +200,000 capital injection on day 3:
    # Day 1: 50,000 -> 50,500 (+1.0%)
    # Day 2: 50,500 -> 50,000 (-0.9901%)
    # Day 3: +200,000 deposit, equity 252,500 -> (252,500 / 250,000 - 1) = +1.0%
    # TWR = 1.01 * (50000/50500) * 1.01 - 1 = +1.0%
    rows = [
        {'as_of_date': '2026-12-02', 'total_value': 50500.0, 'initial_capital': 50000.0, 'metadata_json': '{}'},
        {'as_of_date': '2026-12-03', 'total_value': 50000.0, 'initial_capital': 50000.0, 'metadata_json': '{}'},
        {'as_of_date': '2026-12-04', 'total_value': 252500.0, 'initial_capital': 50000.0,
         'metadata_json': json.dumps({'capital_flows': [{'effective_date': '2026-12-04', 'amount': 200000.0, 'flow_id': 'f1'}]})},
    ]
    res = compute_live_twr(rows)
    assert res['status'] == 'available'
    assert res['trading_days'] == 3
    assert abs(res['total_return'] - 0.01) < 1e-6
    assert abs(res['max_drawdown'] - (50000.0 / 50500.0 - 1.0)) < 1e-6
    # Under 20 trading days, annual_return and sharpe must stay None
    assert res['annual_return'] is None
    assert res['sharpe'] is None
    assert len(res['nav_series']) == 3


def test_api_live_daily_endpoint():
    svc = service()
    svc.live_daily_loader = lambda: {
        'status': 'available',
        'summary': {'active_count': 1, 'total_contributed_capital': 50000.0, 'total_equity': 51000.0, 'total_pnl': 1000.0},
        'strategies': [{'strategy_id': 'aer228_05_gold_bond', 'name': 'AER228-05 金债轮动'}],
        'shadow_strategies': [],
    }
    with TestClient(create_app(svc, start=False)) as client:
        res = client.get('/api/live-daily')
        assert res.status_code == 200
        body = res.json()
        assert body['summary']['active_count'] == 1
        assert body['strategies'][0]['strategy_id'] == 'aer228_05_gold_bond'


def test_live_daily_backtest_uses_only_debiased_repaired_ledgers():
    """Positive check on real workspace: all 5 live strategies must use repaired ledgers."""
    from quant_research_observatory.live import _load_live_backtest_audit

    audit = _load_live_backtest_audit(WORKSPACE)
    expected_repaired_total = {
        'bank_income_v2_equal_weight': 1.880374758487,      # 2-stock repaired (NOT 6-stock 1.31334)
        'bank_fire_i9a3_exdiv_reentry_margin_veto': 0.8640341240999987,  # PreOpenV2 (NOT old 0.860899)
        'adaptive_etf_rotation_top1': 0.5783548414000097,   # purged+clock (NOT old 0.570007)
        'aer228_05_gold_bond': 0.8965751937999973,          # purged+clock (NOT old 0.888388)
        't43_crossasset_opening': 0.4362329124737514,       # paired guard zero-delta certified
    }
    for sid, expected_tot in expected_repaired_total.items():
        bt = audit[sid]['backtest']
        assert bt is not None, f'missing repaired backtest for {sid}'
        assert bt['debiased_repaired'] is True
        assert bt['source'] == 'reports/live-repaired-ledgers-20261208/summary.json'
        assert abs(bt['total_return'] - expected_tot) < 1e-6


def test_live_daily_counterexample_refuses_pre_repair_lookahead_backtest(tmp_path):
    """Counterexample regression test: when only pre-repair audit summary exists (no repaired
    ledgers), `_load_live_backtest_audit` MUST return backtest=None rather than leaking
    lookahead-contaminated pre-repair numbers or 6-stock proxy metrics.
    """
    import json
    from quant_research_observatory.live import _load_live_backtest_audit

    old_audit = tmp_path / 'reports' / 'live-deployed-strategies-audit-20261208' / 'summary.json'
    old_audit.parent.mkdir(parents=True, exist_ok=True)
    old_audit.write_text(json.dumps({
        'window': {'start': '2020-01-02', 'end': '2026-09-30'},
        'strategies': {
            'bank_income_v2_equal_weight': {'recommendation': 'FIX_OR_REPLACE'},
            'bank_fire_i9a3_exdiv_reentry_margin_veto': {
                'recommendation': 'KEEP_WITH_MONITORING',
                'metrics_and_diagnostics': {'metrics': {'annual_return': 0.10039, 'total_return': 0.86090, 'max_drawdown': -0.06067, 'sharpe': 1.409}},
            },
            'adaptive_etf_rotation_top1': {
                'recommendation': 'FIX_OR_REPLACE',
                'metrics_and_diagnostics': {'metrics': {'annual_return': 0.07195, 'total_return': 0.57001, 'max_drawdown': -0.15259, 'sharpe': 0.754}},
            },
            'aer228_05_gold_bond': {
                'recommendation': 'FIX_OR_REPLACE',
                'metrics_and_diagnostics': {'metrics': {'annual_return': 0.10288, 'total_return': 0.88839, 'max_drawdown': -0.08360, 'sharpe': 1.330}},
            },
            't43_crossasset_opening': {
                'recommendation': 'KEEP_WITH_MONITORING',
                'metrics_and_diagnostics': {'metrics': {'annual_return': 0.05735, 'total_return': 0.43623, 'max_drawdown': -0.05741, 'sharpe': 1.090}},
            },
        },
    }), encoding='utf-8')

    result = _load_live_backtest_audit(tmp_path)
    for sid in (
        'bank_income_v2_equal_weight',
        'bank_fire_i9a3_exdiv_reentry_margin_veto',
        'adaptive_etf_rotation_top1',
        'aer228_05_gold_bond',
        't43_crossasset_opening',
    ):
        assert result[sid]['backtest'] is None, f'pre-repair lookahead backtest leaked for {sid}'


def test_live_daily_counterexample_rejects_archived_clock_and_six_banks_keys(tmp_path):
    """Counterexample regression test: if repaired summary only contains legacy/archived_clock
    or six_banks rows (missing purged/candidate/two_banks), backtest MUST stay None.
    """
    import json
    from quant_research_observatory.live import _load_live_backtest_audit

    repaired = tmp_path / 'reports' / 'live-repaired-ledgers-20261208' / 'summary.json'
    repaired.parent.mkdir(parents=True, exist_ok=True)
    repaired.write_text(json.dumps({
        'accounts': {
            'bank': {'2026-12-07': {'six_banks': {'normal': {'annual_return': 0.19, 'total_return': 1.32, 'max_drawdown': -0.11}}}},
            'fire-prevclose': {'2026-09-30': {'archived_clock': {'normal': {'annual_return': 0.10039, 'total_return': 0.8609, 'max_drawdown': -0.0607}}}},
        },
        'etf_repaired_cells': {
            'top1_archived_clock': {'normal': {'annual_return': 0.07195, 'total_return': 0.5700, 'max_drawdown': -0.1526}},
            'aer228_archived_clock': {'normal': {'annual_return': 0.10288, 'total_return': 0.8884, 'max_drawdown': -0.0836}},
        },
    }), encoding='utf-8')

    result = _load_live_backtest_audit(tmp_path)
    assert result == {}
