from pathlib import Path

from ops.live_shortlist import LIVE_AUDIT_ERRATA, SPIRAL_ERRATA, apply_errata, load_errata, nomination_lists


def test_version_specific_aer_erratum_does_not_invalidate_a_replaced_result():
    original = dict(lane='adaptive_etf_rotation', candidate_id='a', item='same',
                    result_sha256='original', qualified=True)
    replacement = {**original, 'result_sha256': 'new'}
    entry = dict(lane=original['lane'], item='same', role='a', binding='exact_result',
                 result_ref={'sha256': 'original'}, hard_lookahead_contaminated=True)
    old, new = apply_errata([original, replacement], [entry])
    assert old['qualified'] is False and new['qualified'] is True


def test_contaminated_winner_and_its_alias_stay_visible_but_ineligible():
    winner = dict(lane='a_share_dividend_income', item='signed/DSZ04', candidate_id='original',
                  incumbent='live', initial_cash=1e6, end='2026-11-30', sessions=1674, candidate_return=2.,
                  incumbent_return=1., candidate_drawdown=-.10, incumbent_drawdown=-.12, task='z',
                  comparison_id='z4', result_sha256='result', run_id='batch', performance_match=True,
                  qualified=True, reasons=[])
    alias = {**winner, 'item':'old alias', 'result_sha256':'alias', 'comparison_id':'other'}
    clean = {**winner, 'item':'clean', 'candidate_id':'corrected', 'result_sha256':'corrected'}
    loser = {**winner, 'candidate_id':'loser','item':'loser','result_sha256':'loss','performance_match':False,
             'hard_lookahead_contaminated':True}
    entry = dict(lane=winner['lane'], role='DSZ04', item=winner['item'], result_ref={'sha256':'result'},
                 hard_lookahead_status='contaminated_sw2021_taxonomy')
    result = nomination_lists([winner, alias, clean, loser], [entry])
    assert result['eligible'] == [clean]
    assert [r['result_sha256'] for r in result['contaminated']] == ['result','alias','loss']
    assert [r['hard_lookahead_status'] for r in result['requires_nomination_review']] == [entry['hard_lookahead_status']]
    assert result['historical_errata'] == [entry]


def test_research_only_signed_versions_are_disclosed_with_no_deployed_comparison():
    entries = [dict(lane='a_share_dividend_income', role='DSM01', item='M', result_ref={'sha256': sha},
                    hard_lookahead_status='contaminated_sw2021_taxonomy') for sha in ('old', 'corrected_market')]
    report = nomination_lists([], entries)
    assert report['eligible'] == []
    assert report['evaluated_comparisons'] == 0
    assert [row['result_ref'] for row in report['contaminated']] == [e['result_ref'] for e in entries]


def test_live_deployed_audit_errata_loaded_and_shields_aer228():
    assert SPIRAL_ERRATA.is_file() and LIVE_AUDIT_ERRATA.is_file()
    entries = load_errata()
    aer_entry = next(e for e in entries if e['lane'] == 'adaptive_etf_rotation' and e['role'] == 'AER228-05')
    assert aer_entry['hard_lookahead_contaminated'] is True
    row = dict(lane='adaptive_etf_rotation', item='AER228-05', candidate_id='AER228-05',
               incumbent='adaptive_etf_rotation_top1', initial_cash=50000., end='2026-09-30', sessions=1636,
               candidate_return=0.8884, incumbent_return=0.57, candidate_drawdown=-0.0836, incumbent_drawdown=-0.1526,
               task='t', comparison_id='c', result_sha256=aer_entry['result_ref']['sha256'], run_id=None,
               performance_match=True, qualified=True, reasons=[])
    report = nomination_lists([row], entries)
    assert report['eligible'] == []
    assert any(r['candidate_id'] == 'AER228-05' and r['hard_lookahead_contaminated'] for r in report['contaminated'])


def test_spiral_research_skills_preserve_automatic_anti_lookahead_hooks():
    root = Path(__file__).resolve().parents[1]
    shared_skill = (root / '.agents/skills/continuous-lane-research/SKILL.md').read_text(encoding='utf-8')
    trend_skill = (root / '.agents/skills/trend-following-research/SKILL.md').read_text(encoding='utf-8')
    for token in (
        'anti-lookahead-governance-requirements.md',
        'prior_results_visible',
        'PreOpenV2',
        'U4',
        'U6',
        'U7',
        'C1–C10',
        'run_round_lookahead_diagnostics',
        'nomination_decision_v2',
        'FrozenReadback.market_panel',
    ):
        assert token in shared_skill, f'Missing automatic anti-lookahead hook in shared skill: {token}'
    for token in ('A1–A7', 'A7', 'U4/U6/U7', 'PreOpenV2', 'C1–C10', 'C3'):
        assert token in trend_skill, f'Missing automatic anti-lookahead hook in trend skill: {token}'


