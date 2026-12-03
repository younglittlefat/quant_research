"""Eight-ETF close-observed signal boundary for the optional US broad-market ETF.

The original seven-ETF mechanisms retain their own seven-column input view.
This module only supplies the explicitly frozen eight-column order and the
same-cohort passive comparator; it never executes an account.
"""

import pandas as pd

from quant_research_signals.trend_spiral import SYMBOLS, calculate_trend_targets


EIGHT_SYMBOLS = (*SYMBOLS, '513500.SH')


def calculate_eight(values, rule, *, role, policy_config_sha256,
                    source_gate_sha256, max_leg_weight=1.0):
    """Run a named eight-asset pure rule on the original 20-session clock."""
    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256,
                                   max_leg_weight=max_leg_weight, symbols=EIGHT_SYMBOLS)


def passive_eight(values, *, role='passive8', policy_config_sha256='', source_gate_sha256=''):
    """Reserve one eighth for each ETF; a not-yet-listed slot stays in cash."""
    def rule(view, day):
        available = view['prices'].loc[day].gt(0)
        target = pd.Series(0.0, index=EIGHT_SYMBOLS)
        target.loc[available] = 1.0 / len(EIGHT_SYMBOLS)
        return target, {'available_count': int(available.sum()),
                        'reserved_slot_weight': 1.0 / len(EIGHT_SYMBOLS)}

    return calculate_eight(values, rule, role=role,
                           policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


EIGHT_RULES = (passive_eight,)
