from pathlib import Path
from quant_research.adapters.storage import write_json
root = Path.cwd().resolve()
run = 'research-dbb40c97f2bd47c9bcc902bb4f8ed928'
code = root / 'tools/research' / run
p = code / 'freeze.py'
s = p.read_text(encoding='utf-8-sig')
a = s.index('PARENT = {')
b = s.index('\n\ndef freeze():', a)
replacement = '''PARENT = {
    'financial_attention_bond_core': {
        'old_kind': 'financial_unpriced_attention',
        'provider': 'frozen_AER243_parent_provider',
        'required': {'512800.SH': 'new_trade', '512880.SH': 'new_trade'}},
    'sector_market_tail_budget': {
        'old_kind': 'sector_downside_budget',
        'provider': 'frozen_AER243_parent_provider',
        'required': {'159928.SZ': 'new_trade', '512170.SH': 'new_trade'}},
    'equity_tail_bond_hedge': {
        'old_kind': 'equity_bond_hedge_tenor_low_equity',
        'provider': 'frozen_AER243_07_provider',
        'required': {'159919.SZ': 'holding', '511010.SH': 'new_trade', '511260.SH': 'new_trade'}},
}'''
s = s[:a] + replacement + s[b:]
s = s.replace("history['previous_completed'] == 'research-f6e78889d36b4f6d963e88e31f48b092'", "history['previous_completed'] == 'research-d3d9395c5cd140eb8cfba68941b49a0e'")
s = s.replace("len(history['central_searches']) == 6", "len(history['central_searches']) >= 8")
s = s.replace("history['frozen_AER242_parent_provider']['path'] if old else CODE / 'provider.py'", "history[PARENT[d['kind']]['provider']]['path'] if old else CODE / 'provider.py'")
s = s.replace("history['frozen_AER242_parent_provider']['path']", "history[PARENT[d['kind']]['provider']]['path']")
s = s.replace('AER243', 'AER244').replace('aer243', 'aer244')
s = s.replace('round_number=243', 'round_number=244')
s = s.replace('frozen_AER244_parent_provider', 'frozen_AER243_parent_provider').replace('frozen_AER244_07_provider', 'frozen_AER243_07_provider')
s = s.replace('14 prechecked and 8 actually used by these five frozen rules.', '14 prechecked and 8 actually used by these five frozen rules.')
s = s.replace('same-risk', 'same-risk')
p.write_text(s, encoding='utf-8', newline='\n')
# Shared templates have their own semantic edits below; only the new run id is already replaced.
print('freeze adapted')
