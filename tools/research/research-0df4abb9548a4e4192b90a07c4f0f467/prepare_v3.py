"""Build separate provider for cash-cushion revision, preserving v1 and v2."""
from pathlib import Path

folder = Path('tools/research/research-0df4abb9548a4e4192b90a07c4f0f467')
source = (folder / 'provider_v2.py').read_text(encoding='utf-8')
replacements = [
    ("'information': {CN: 'new_trade', BOND: 'new_trade'},",
     "'information': {CN: 'new_trade'},"),
    ("'matched': {CN: 'holding', BOND: 'holding'},",
     "'matched': {CN: 'holding'},"),
    ('weights = {CN: equity_share, BOND: 1.0 - equity_share}',
     'weights = {CN: equity_share}'),
    ('parent = {CN: 0.5, BOND: 0.5}',
     'parent = {CN: 0.5}'),
    ("parent='fixed_half_stock_bond'", "parent='fixed_half_stock_cash'"),
]
for old, new in replacements:
    assert source.count(old) == 1, (old, source.count(old))
    source = source.replace(old, new)
(folder / 'provider_v3.py').write_text(source, encoding='utf-8')
print('provider_v3.py written')
