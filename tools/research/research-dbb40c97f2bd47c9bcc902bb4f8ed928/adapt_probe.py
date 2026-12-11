from pathlib import Path
root=Path.cwd().resolve();code=root/'tools/research/research-dbb40c97f2bd47c9bcc902bb4f8ed928';p=code/'probe.py'
s=p.read_text(encoding='utf-8')
a=s.index('old_path = ');b=s.index('\n\ndef main():',a)
s=s[:a]+'''history = read_json(ART / 'history-readback.json')
prior = {
    'financial_attention_bond_core': ('financial_unpriced_attention', 'frozen_AER243_parent_provider'),
    'sector_market_tail_budget': ('sector_downside_budget', 'frozen_AER243_parent_provider'),
    'equity_tail_bond_hedge': ('equity_bond_hedge_tenor_low_equity', 'frozen_AER243_07_provider'),
}
old_modules = {}
for key in {entry[1] for entry in prior.values()}:
    path = Path(history[key]['path'])
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    old_modules[key] = (module, path)
''' + s[b:]
needle="old_kind = prior[kind]\n                old_required = old.REQUIRED[old_kind]['information']\n                old_targets, old_receipt = old.generate(base, returns, observed, old_kind, 'information',\n                                                        panels['amount'], None, None)"
replacement="old_kind, key = prior[kind]\n                old, old_path = old_modules[key]\n                old_required = old.REQUIRED[old_kind]['information']\n                old_targets, old_receipt = old.generate(base, returns, observed, old_kind, 'information', panels)"
assert needle in s
s=s.replace(needle,replacement)
s=s.replace('AER243 target','AER244 target')
p.write_text(s,encoding='utf-8',newline='\n')
print('probe adapted')
