from quant_research_observatory.live import classify_live


def test_configured_is_not_live_and_shadow_stays_shadow():
    config = dict(strategy_id='s', enabled=True, signal_level='production_signal')
    assert classify_live(config)['status'] == 'configured'
    proof = dict(source='ths_portfolio_sync', ledger_scope='s', ledger_trade_count=3)
    assert classify_live(config, proof)['status'] == 'live_evidence'
    assert classify_live(config, {**proof, 'ledger_scope': 'other'})['status'] == 'configured'
    assert classify_live({**config, 'signal_level': 'research_shadow_signal'}, proof)['status'] == 'shadow'
    assert classify_live({**config, 'enabled': False}, proof)['status'] == 'historical_live'
