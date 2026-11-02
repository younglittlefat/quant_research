import pytest
from pathlib import Path

def test_holdout_can_add_private_recipes_but_not_rewrite_existing_helpers(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parent/'engineering'))
    from composition_release import existing_functions_unchanged
    original = 'def helper(x):\n    return x + 1\n'
    existing_functions_unchanged(original, '# a comment\n'+original+'\ndef new(x):\n    return helper(x)\n')
    with pytest.raises(ValueError, match='helper'):
        existing_functions_unchanged(original, original.replace('x + 1', 'x + 2'))
    with pytest.raises(ValueError, match='helper'):
        existing_functions_unchanged(original, 'def new(x):\n    return x\n')


def test_aer_input_freezer_rejects_non_engineering_root_before_reading_sources(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parent/'engineering'))
    from signal_family_inputs import freeze_aer_selection
    with pytest.raises(ValueError):
        freeze_aer_selection(Path('C:/unsafe-signal-test'), Path('missing-evidence.json'),
                             item_id='A201-01', cohort='cash_start_2025')
