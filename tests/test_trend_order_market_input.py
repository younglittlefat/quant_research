from collections import Counter

from ops.backtest_service import form_trend_orders as form


def test_market_projection_reuses_only_shared_adapter_and_scenario(tmp_path, monkeypatch):
    calls = Counter()

    def project(account, scenario):
        calls[account, scenario] += 1
        return {'sessions': account.sessions, 'delay': 2 if scenario == 'delay' else 1,
                'initial_cash': account.initial_cash,
                'slippage_bps': 50 if scenario == 'cost' else 25}

    monkeypatch.setattr(form, 'market', project)

    class Account:
        def __init__(self, sessions, cash=100_000.):
            self.sessions, self.initial_cash = sessions, cash

    account = Account(['2020-01-02', '2020-01-03'])
    another_cohort = Account(['2021-01-04', '2021-01-05'])
    different_capital = Account(account.sessions, 200_000.)
    equal_market = Account(account.sessions)
    scopes, files = {}, {}

    def prepare(adapter, scenario):
        return form.market_input(adapter, scenario, tmp_path, scopes, files)

    normal, first = prepare(account, 'normal')
    assert not first and prepare(account, 'normal') == (normal, True)
    distinct = [prepare(account, 'cost'), prepare(account, 'delay'),
                prepare(another_cohort, 'normal'), prepare(different_capital, 'normal')]
    assert all(not reused and entry[1] != normal[1] for entry, reused in distinct)
    assert prepare(equal_market, 'normal') == (normal, False)
    assert sum(calls.values()) == 6 and len(files) == 5
    assert all(count == 1 for count in calls.values())
    for path, ref in files.values():
        assert path.stat().st_size == ref['bytes']
