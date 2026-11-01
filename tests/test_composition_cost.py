"""Prevent third-party tools directories from inflating owned maintenance cost."""
from pathlib import Path


def test_cost_classifier_uses_project_ownership_not_tools_substring(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parent/'engineering'))
    from composition_cost import maintained_source
    assert not maintained_source('pandas.core.tools.datetimes', r'D:\python\Lib\site-packages\pandas\core\tools\datetimes.py')
    assert maintained_source('_frozen_study', r'D:\project\tools\research\study.py')
    assert maintained_source('_frozen_study', r'\\NAS\archive\objects\sha256\aa\bb\hash')
    assert maintained_source('quant_research_signals.equity', r'D:\project\src\quant_research_signals\equity.py')
    assert maintained_source('quant_research.lanes.stocks', r'D:\project\src\quant_research\lanes\stocks.py')
    assert not maintained_source('quant_research.markets.cash_account', r'D:\project\src\quant_research\markets\cash_account.py')
