"""Frozen pre-EP implementations used as test oracles (EP-6).

The reference is loaded verbatim from the Git object of commit REFERENCE_COMMIT, so no engine
code is duplicated in the repository. The reference weight account imports the reference
weight integrity module, never the current one.
"""
import subprocess
import sys
import types
from functools import lru_cache
from pathlib import Path

REFERENCE_COMMIT = '15f8603c37c16c79d2010b7c2326c5015ee0a715'
ROOT = Path(__file__).resolve().parents[1]


def _source(path):
    return subprocess.check_output(['git', 'show', f'{REFERENCE_COMMIT}:{path}'], cwd=ROOT).decode('utf-8')


def _module(name, path, replacements=(), package=None):
    text = _source(path)
    for old, new in replacements:
        assert old in text, (path, old)
        text = text.replace(old, new)
    module = types.ModuleType(name)
    module.__file__ = f'{REFERENCE_COMMIT[:9]}:{path}'
    module.__package__ = package  # relative imports resolve to the current helper modules
    sys.modules[name] = module
    exec(compile(text, module.__file__, 'exec'), module.__dict__)
    return module


@lru_cache(maxsize=None)
def reference():
    integrity = _module('ep_reference_weight_integrity', 'src/quant_research/markets/weight_integrity.py')
    account = _module('ep_reference_weight_account', 'src/quant_research/markets/weight_account.py',
                      [('from quant_research.markets.weight_integrity import (',
                        'from ep_reference_weight_integrity import (')])
    market = _module('ep_reference_signal_market', 'src/quant_research_signal_runtime/market.py')
    successor = _module('ep_reference_share_exchange_audit', 'src/quant_research/core/share_exchange_audit.py',
                        package='quant_research.core')
    return types.SimpleNamespace(integrity=integrity, account=account, market=market, successor=successor)


@lru_cache(maxsize=None)
def lane_reference():
    """EP phase 2 oracles: the cash account and market inputs as of REFERENCE_COMMIT (unchanged until phase 2).

    The reference cash account calls the reference execution-policy module, so the
    incremental policy history is checked against the original merge as well.
    """
    policy = _module('ep_reference_execution_policy', 'src/quant_research/markets/execution_policy.py')
    cash = _module('ep_reference_cash_account', 'src/quant_research/markets/cash_account.py',
                   [('from quant_research.markets.execution_policy import ', 'from ep_reference_execution_policy import ')])
    inputs = _module('ep_reference_market_inputs', 'src/quant_research/adapters/market_inputs.py',
                     [('from .storage import', 'from quant_research.adapters.storage import')])
    return types.SimpleNamespace(policy=policy, cash=cash, inputs=inputs)
