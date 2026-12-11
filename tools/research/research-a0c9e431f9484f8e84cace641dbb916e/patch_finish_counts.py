from pathlib import Path
path = Path(__file__).with_name('finish.py')
s = path.read_text(encoding='utf-8')
changes = [
    ('"""Complete round59 only after five original comparisons and every economic review."""',
     '"""Complete round60 only after five original comparisons and every economic review."""'),
    ('summaries=[];readbacks=[];account_ids=set()',
     'summaries=[];readbacks=[];account_ids=set();computed_roles=0;reused_roles=0'),
    ("                account_ids.add(row['account_id'])",
     "                account_ids.add(row['account_id'])\n                computed_roles += int(not row['reused'])\n                reused_roles += int(row['reused'])"),
    ("        'unique_comparison_accounts':len(account_ids),",
     "        'unique_comparison_accounts':len(account_ids),\n        'computed_role_paths':computed_roles,'reused_role_paths':reused_roles,"),
    ("    base=summaries[0]['base'];strong=summaries[0]['parent_corr']",
     "    text+=f'五项共{computed_roles}个新计算角色路径、{reused_roles}个复用角色路径、{len(account_ids)}个唯一账户身份；代表验证另新算1账户。重复身份不记作缓存节省。\\n'\n    base=summaries[0]['base'];strong=summaries[0]['parent_corr']"),
]
for old, new in changes:
    assert old in s, old
    s = s.replace(old, new, 1)
path.write_text(s, encoding='utf-8')
print(path)