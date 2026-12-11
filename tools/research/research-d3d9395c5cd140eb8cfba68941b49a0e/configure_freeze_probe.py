"""Update reused freeze/probe scaffolds to AER243 definitions."""
from pathlib import Path
ROOT = Path.cwd().resolve()
CODE = ROOT / 'tools/research/research-d3d9395c5cd140eb8cfba68941b49a0e'

def update(name, pairs):
    path = CODE / name
    s = path.read_text(encoding='utf-8-sig')
    for old, new in pairs:
        assert old in s, (name, old)
        s = s.replace(old, new)
    path.write_text(s, encoding='utf-8', newline='\n')

update('freeze.py', [
    ('Freeze five AER242', 'Freeze five AER243'),
    ('AER242', 'AER243'),
    ('aer242_', 'aer243_'),
    ("'bond_drawdown_gold': {'old_kind': 'duration_gold_substitute',\n"
     "                           'required': {'511260.SH': 'holding', '518880.SH': 'new_trade'}},\n"
     "    'size_hysteresis': {'old_kind': 'size_reversion',\n"
     "                        'required': {'159919.SZ': 'new_trade', '510500.SH': 'new_trade'}},",
     "'style_with_bond_core': {'old_kind': 'size_hysteresis',\n"
     "                             'required': {'159919.SZ': 'new_trade', '510500.SH': 'new_trade'}},\n"
     "    'financial_unpriced_attention': {'old_kind': 'financial_attention',\n"
     "                                   'required': {'512800.SH': 'new_trade', '512880.SH': 'new_trade'}},"),
    ("'frozen_AER241_parent_provider'", "'frozen_AER242_parent_provider'"),
    ('Nine actually used mechanism carriers', 'Eight actually used mechanism carriers'),
    ('14 prechecked and 9 actually used', '14 prechecked and 8 actually used'),
    ('9 used source-qualified ETF carriers', '8 used source-qualified ETF carriers'),
    ('== (609, 44, 36, 14, 9)', '== (609, 44, 36, 14, 8)'),
    ("len(history['central_searches']) == 8", "len(history['central_searches']) == 6"),
    ('round_number=242', 'round_number=243'),
    ('aer242-', 'aer243-'),
])
update('probe.py', [
    ('AER242', 'AER243'),
    ("prior = {'bond_drawdown_gold': 'duration_gold_substitute', 'size_hysteresis': 'size_reversion'}",
     "prior = {'style_with_bond_core': 'size_hysteresis',\n"
     "         'financial_unpriced_attention': 'financial_attention'}"),
    ("'frozen_AER241_parent_provider'", "'frozen_AER242_parent_provider'"),
    ("amounts, ranges, locations = quote_panels(quote)", "panels = quote_panels(quote)"),
    ("generate(base, returns, observed, kind, 'information', amounts, ranges, locations)",
     "generate(base, returns, observed, kind, 'information', panels)"),
    ("old.generate(base, returns, observed, old_kind, amounts=amounts)",
     "old.generate(base, returns, observed, old_kind, 'information',\n                                                        panels['amount'], None, None)"),
    ("generate(base, returns, observed, kind, 'matched', amounts, ranges, locations)",
     "generate(base, returns, observed, kind, 'matched', panels)"),
    ("generate(base.iloc[:cut], returns, observed, kind, 'information', amounts, ranges, locations)",
     "generate(base.iloc[:cut], returns, observed, kind, 'information', panels)"),
])
print('freeze/probe edits complete')



