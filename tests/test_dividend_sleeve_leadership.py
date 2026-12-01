from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from quant_research_signals.dividend_sleeve_leadership import blend, paired_windows, sleeve_leadership_weights
from quant_research_signal_runtime.dividend_sleeve_leadership_features import DividendSleeveLeadershipFormations


BASKETS = {name: {name: 1.} for name in 'KVGU'}
R = {'R': 1.}


def test_joint_coverage_uses_same_dates_and_window_contains_initial_peak():
    history = [dict(K=-.1, V=.1), dict(K=None, V=.5), dict(K=.03, V=None), dict(K=.05, V=0.)]
    assert not paired_windows(history, ('K', 'V'), 4, 3)
    stats = paired_windows(history, ('K', 'V'), 4, 2)
    assert stats['K'].wealth == pytest.approx(.945)
    assert stats['K'].drawdown == pytest.approx(.10)
    assert stats['K'].from_peak == pytest.approx(.055)
    assert stats['K'].downside == pytest.approx(.10 / np.sqrt(2))
    assert stats['V'].drawdown == 0.


def test_unseen_history_and_conditional_protection_and_rank():
    cold = sleeve_leadership_weights(R, BASKETS, [])
    assert cold['DSP01'] == {'K': .5, 'V': .5} and cold['control_DSP01'] == R
    assert cold['DSP02'] == BASKETS['K'] and cold['DSP03'] == cold['DSP05'] == BASKETS['V']
    history = [dict(K=-.001, V=.002 if i % 2 else -.0005, G=.004 if i % 2 else -.001, U=.002)
               for i in range(126)]
    results = sleeve_leadership_weights(R, BASKETS, history)
    assert results['DSP01'] == results['DSP02'] == BASKETS['V']
    assert results['DSP04'] == {'K': .25, 'V': .75}
    assert results['DSP05'] == BASKETS['U'] and results['control_DSP05'] == BASKETS['V']
    assert results['control_DSP03'] == {'G': 2 / 3, 'V': 1 / 3}
    assert all(sum(weights.values()) == pytest.approx(1.) for weights in results.values())
    assert blend(((Fraction(1, 3), {'x': .5, 'y': .5}), (Fraction(2, 3), {'x': 1.}))) == {'x': 5/6, 'y': 1/6}


def test_new_anchor_only_applies_after_the_marked_close(monkeypatch):
    from quant_research_signal_runtime import dividend_sleeve_leadership_features as mod
    from quant_research_signal_runtime.dividend_profit_leader_features import DividendProfitLeaderFormations
    observer = object.__new__(DividendSleeveLeadershipFormations)
    observer.calendar = pd.Index(['20200129','20200130','20200131','20200203'])
    observer._prior = {key: {'old': 1.} for key in 'KVGU'}
    observer.last_day = '20200129'
    observer._recent = []
    observer._base_actions = {}
    observer.base_close = observer.base_reference = pd.Series([1.]*4)
    marks = []

    class Quote:
        def __init__(self, code): self.code = code
        def advance(self, day):
            marks.append((self.code, day))
            self.gross = [1.01 if self.code == 'old' else 1.02] * 4

    observer.stock = Quote
    monkeypatch.setattr(mod, '_economic_history', lambda *args: (pd.Series([0.]), None, None))
    def update(self, day, *unused):
        self.last_day = day
        self._prior = {key: {'new': 1.} for key in 'KVGU'}
    monkeypatch.setattr(DividendProfitLeaderFormations, 'observe', update)
    observer.observe('20200131', None, None, None)
    observer.observe('20200203', None, None, None)
    assert marks == [('old','20200130'), ('old','20200131'), ('new','20200203')]
    assert [row['K'] for row in observer._recent] == pytest.approx([.01,.01,.02])
