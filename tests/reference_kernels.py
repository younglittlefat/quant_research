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


def _module(name, path, replacements=()):
    text = _source(path)
    for old, new in replacements:
        assert old in text, (path, old)
        text = text.replace(old, new)
    module = types.ModuleType(name)
    module.__file__ = f'{REFERENCE_COMMIT[:9]}:{path}'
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
    return types.SimpleNamespace(integrity=integrity, account=account, market=market)
