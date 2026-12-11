from pathlib import Path
root=Path('D:/git/quant-research')
source=root/'tools/research/three-lane-research-20260925/refresh_reference_runtime.py'
s=source.read_text(encoding='utf-8')
s=s.replace('Bind the reference-roundoff verification fix without changing economic contracts.', 'Bind pre-calendar and private-source repair checks without changing economic contracts.')
s=s.replace('reports/three-lane-research-20260925/receipts/reference-roundoff-runtime.json', 'reports/all-lane-research-20260926/receipts/implementation-calendar-runtime.json')
s=s.replace("['continuity/reference_delivery.py']", "['continuity/campaign_delivery.py', 'continuity/implementation.py']")
s=s.replace('reports/three-lane-research-20260925/reference-roundoff-fix.md', 'reports/all-lane-research-20260926/implementation-calendar-fix.md')
s=s.replace('Identical reference account hashes exposed annualization roundoff; allow only machine epsilon when rebuilding archived review metrics.', 'Preserve the adjacent pre-calendar signal and allow verified private source references in wholly unexecuted campaign repairs; every frozen economic term remains unchanged.')
s=s.replace('same economic contract; reference-only runtime refreshed', 'same economic contract; boundary-check runtime refreshed')
s=s.replace('FIRE47 continues its existing task. AER223 completed record is unchanged. Trend60 starts under this runtime. No account replay or production change.', 'Equity56 continues its existing zero-account task. AER224, FIRE48 and Trend61 closed records stay unchanged. FSTA9 will start under this runtime. No account replay or production change.')
(root/'tools/research/all-lane-research-20260926/refresh_implementation_runtime.py').write_text(s,encoding='utf-8',newline='\n')
p=root/'tools/research/all-lane-research-20260926/finish.py';data=p.read_bytes()
old=b"assert current_runtime == setup['runtime_identity']"
new=b"continuation = read_json(REPORT / 'receipts/implementation-calendar-runtime.json')\nassert current_runtime == continuation['runtime_identity']\nassert all(row['economic_state_preserved'] for row in continuation['lanes'])"
assert data.count(old)==1;data=data.replace(old,new)
old=b"files = [ROOT / 'AGENTS.md', ROOT / 'docs/README.md']"
new=b"files = [ROOT / 'AGENTS.md', ROOT / 'docs/README.md',\n         ROOT / 'src/quant_research/continuity/implementation.py',\n         ROOT / 'src/quant_research/continuity/campaign_delivery.py',\n         ROOT / 'tests/test_pre_calendar_signal.py', ROOT / 'tests/test_campaign_repair.py']"
assert data.count(old)==1;data=data.replace(old,new);p.write_bytes(data)
