from pathlib import Path
root=Path('D:/git/quant-research')
p=root/'tools/research/all-lane-research-20260926/refresh_implementation_runtime.py';s=p.read_text(encoding='utf-8-sig')
s=s.replace('Bind pre-calendar and private-source repair checks without changing economic contracts.', 'Bind the exact native FSTA month-end schedule without changing economic contracts.')
s=s.replace('from quant_research.adapters.storage import write_json','from quant_research.adapters.storage import write_json, read_json')
s=s.replace('receipts/implementation-calendar-runtime.json','receipts/fsta-monthly-runtime.json')
s=s.replace('current = runtime_identity()', "current = runtime_identity()\nprevious = read_json(ROOT/'reports/all-lane-research-20260926/receipts/implementation-calendar-runtime.json')['runtime_identity']")
s=s.replace("    old = before['versions'][before['active_version']]", "    old = before['versions'][before['active_version']]\n    assert old['runtime'] == previous")
s=s.replace("['continuity/campaign_delivery.py', 'continuity/implementation.py']", "['continuity/implementation.py']")
s=s.replace('implementation-calendar-fix.md','fsta-monthly-fix.md')
s=s.replace('Preserve the adjacent pre-calendar signal and allow verified private source references in wholly unexecuted campaign repairs; every frozen economic term remains unchanged.', 'Validate FSTA original exact month-end dates instead of treating nominal 21 sessions as a fixed interval; source, economics and scientific gates unchanged.')
s=s.replace("write_json(OUT, {'lanes': rows, 'runtime_identity': current,", "write_json(OUT, {'lanes': rows, 'previous_runtime_identity': previous, 'runtime_identity': current,")
s=s.replace('Equity56 continues its existing zero-account task. AER224, FIRE48 and Trend61 closed records stay unchanged. FSTA9 will start under this runtime. No account replay or production change.', 'FSTA9 continues its existing zero-account task. AER224, FIRE48, Trend61 and Equity56 closed records stay unchanged. No account replay or production change.')
(root/'tools/research/all-lane-research-20260926/refresh_fsta_monthly_runtime.py').write_text(s,encoding='utf-8',newline='\n')
p=root/'tools/research/all-lane-research-20260926/finish.py';b=p.read_bytes()
a=b"continuation = read_json(REPORT / 'receipts/implementation-calendar-runtime.json')"
z=b"continuation = read_json(REPORT / 'receipts/fsta-monthly-runtime.json')\nassert continuation['previous_runtime_identity'] == read_json(REPORT / 'receipts/implementation-calendar-runtime.json')['runtime_identity']"
assert b.count(a)==1;b=b.replace(a,z)
a=b"ROOT / 'tests/test_pre_calendar_signal.py', ROOT / 'tests/test_campaign_repair.py']"
z=b"ROOT / 'tests/test_pre_calendar_signal.py', ROOT / 'tests/test_campaign_repair.py',\n         ROOT / 'tests/test_fsta_monthly_implementation.py']"
assert b.count(a)==1;b=b.replace(a,z);p.write_bytes(b)
