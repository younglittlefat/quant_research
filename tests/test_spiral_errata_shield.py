from ops.live_shortlist import nomination_lists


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

