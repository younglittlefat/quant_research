"""Prepare remaining target probe, preserving completed 01-03 return-blind receipts."""
from pathlib import Path

folder = Path('tools/research/research-0df4abb9548a4e4192b90a07c4f0f467')
source = (folder / 'probe_v2.py').read_text(encoding='utf-8')
replacements = [
    ('from provider_v2 import generate as revised_generate',
     'from provider_v3 import generate as cash_generate'),
    ("ART/'frozen-designs-v2.json'", "ART/'frozen-designs-v3.json'"),
    ("base=base_p['targets'];rows=[]",
     "base=base_p['targets'];rows=[read_json(ART/'candidates'/f'AER230-{i:02d}'/'target-probe.json') for i in (1,2,3)]"),
    ("for d in defs['definitions']:", "for d in defs['definitions'][3:]:"),
    ("generator=revised_generate if d['item_id']=='AER230-01' else original_generate",
     "generator=cash_generate if d['item_id']=='AER230-04' else original_generate"),
    ("suffix='-v2' if d['item_id']=='AER230-01' else ''",
     "suffix='-v3' if d['item_id']=='AER230-04' else ''"),
    ("ref(CODE/'probe_v2.py')", "ref(CODE/'probe_v3.py')"),
    (" active['definitions'][0]['probe_plan_ref']=ref(ART/'candidates/AER230-01/probe-plan-v2.json')",
     " active['definitions'][0]['probe_plan_ref']=ref(ART/'candidates/AER230-01/probe-plan-v2.json')\n"
     " active['definitions'][3]['probe_plan_ref']=ref(ART/'candidates/AER230-04/probe-plan-v3.json')"),
]
for old, new in replacements:
    assert source.count(old) == 1, (old, source.count(old))
    source = source.replace(old, new)
(folder / 'probe_v3.py').write_text(source, encoding='utf-8')
print('probe_v3.py written')
