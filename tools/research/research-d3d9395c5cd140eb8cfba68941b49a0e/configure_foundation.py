"""Local, idempotent AER243 scaffold edits before frozen target generation."""
from pathlib import Path

ROOT = Path.cwd().resolve()
CODE = ROOT / 'tools/research/research-d3d9395c5cd140eb8cfba68941b49a0e'
OLD = 'research-f6e78889d36b4f6d963e88e31f48b092'


def update(name, replacements):
    path = CODE / name
    text = path.read_text(encoding='utf-8-sig')
    for before, after in replacements:
        assert before in text, (name, before)
        text = text.replace(before, after)
    path.write_text(text, encoding='utf-8', newline='\n')


update('bootstrap.py', [
    ('Restore bounded AER242', 'Restore bounded AER243'),
    ("    'AER227-03':", "    'AER242-01': '" + OLD + "',\n"
     "    'AER242-02': '" + OLD + "',\n"
     "    'AER242-03': '" + OLD + "',\n"
     "    'AER242-04': '" + OLD + "',\n"
     "    'AER242-05': '" + OLD + "',\n"
     "    'AER227-03':"),
    ("summary = {'previous_completed': 'research-a0fb832845a44cfcad8f14e8856aaf9e',",
     "summary = {'previous_completed': '" + OLD + "',"),
    ("'central_search_query': 'AER241-05'", "'central_search_query': 'AER242-02'"),
])
update('source.py', [
    ('for AER242.', 'for AER243.'),
    ("chosen = ('159919.SZ', '510500.SH', '159920.SZ', '511260.SH', '518880.SH',\n"
     "          '512800.SH', '512880.SH', '159928.SZ', '512170.SH')",
     "chosen = ('159919.SZ', '510500.SH', '511260.SH', '511010.SH',\n"
     "          '512800.SH', '512880.SH', '159928.SZ', '512170.SH')"),
])
update('history_finalize.py', [
    ('AER241 parent', 'AER242 parent'),
    ("queries = ('AER241-05', 'AER241-02', 'AER240-04', 'AER238-04',\n"
     "           'AER241-04', 'AER227-03', 'AER240-05', 'AER228-05')",
     "queries = ('AER242-02', 'AER242-03', '风格债券组合', '成交额价量背离',\n"
     "           '隔夜日内', '行业回撤修复')"),
    ("path = ROOT / 'tools/research/research-a0fb832845a44cfcad8f14e8856aaf9e/provider.py'",
     "path = ROOT / 'tools/research/" + OLD + "/provider.py'"),
    ("history['frozen_AER241_parent_provider']", "history['frozen_AER242_parent_provider']"),
    ("AER241-05 and AER241-04 controls", "AER242-02 and AER242-03 controls"),
])
print('foundation edits complete')
