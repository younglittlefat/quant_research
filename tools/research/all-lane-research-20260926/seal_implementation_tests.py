from pathlib import Path
import py_compile
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
root=Path('D:/git/quant-research'); report=root/'reports/all-lane-research-20260926'
paths=[root/'src/quant_research/continuity/implementation.py',root/'src/quant_research/continuity/campaign_delivery.py',root/'tests/test_pre_calendar_signal.py',root/'tests/test_campaign_repair.py']
paths += sorted((root/'tools/research/all-lane-research-20260926').glob('*.py'))
for p in paths:
    assert not [b for b in p.read_bytes() if b<32 and b not in (9,10,13)],p
    py_compile.compile(str(p),doraise=True)
log=root/'artifacts/all-lane-research-20260926/calendar-repair-pytest.txt'
assert '77 passed in 60.28s' in log.read_text(encoding='utf-8-sig')
ref=report/'receipts/implementation-calendar-tests.json';assert not ref.exists()
write_json(ref,{'status':'passed','tests':77,'seconds':60.28,'log_ref':reference(log),'source_scan_compile':[reference(p) for p in paths], 'account_replays':0,'note':'The earlier 71-test run is a subset, not additional distinct tests.'})
store=CentralStore();refs=[reference(p) for p in paths]+[reference(log),reference(ref),reference(report/'implementation-calendar-fix.md')]
store.archive_evidence(refs,root);store.resolve_many(r['sha256'] for r in refs)
print('Archived and read back repair sources, tests and receipts:',len(refs))
