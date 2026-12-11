from pathlib import Path
import py_compile
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
R=Path('D:/git/quant-research');T=R/'tools/research/all-lane-research-20260926';A=R/'artifacts/all-lane-research-20260926';O=R/'reports/all-lane-research-20260926/receipts/fsta-monthly-tests.json'
assert not O.exists()
paths=[R/'src/quant_research/continuity/implementation.py',R/'tests/test_fsta_monthly_implementation.py']+[T/n for n in ['patch_fsta_monthly_check.py','verify_fsta_calendar_source.py','prepare_fsta_runtime_continuation.py','refresh_fsta_monthly_runtime.py','finish.py','seal_fsta_monthly_tests.py']]
for p in paths:
    assert not [b for b in p.read_bytes() if b<32 and b not in (9,10,13)],p
    py_compile.compile(str(p),doraise=True)
logs=[A/'fsta-calendar-before.txt',A/'fsta-calendar-after.txt']
assert '88 passed in 61.24s' in logs[1].read_text(encoding='utf-8-sig')
write_json(O,{'status':'passed','tests':88,'additional_distinct_monthly_tests':11,'seconds':61.24,'source_scan_compile':[reference(p) for p in paths],'logs':[reference(p) for p in logs],'account_replays':0,'counting_note':'88 includes the earlier 77; the initial failed reproduction is not an additional passing test.'})
store=CentralStore();refs=[reference(p) for p in paths+logs]+[reference(O),reference(R/'reports/all-lane-research-20260926/fsta-monthly-fix.md')]
store.archive_evidence(refs,R);store.resolve_many(r['sha256'] for r in refs)
print('FSTA calendar regression evidence archived and read back:',len(refs))
