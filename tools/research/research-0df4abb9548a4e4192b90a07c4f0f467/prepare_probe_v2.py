"""Create versioned target probe after the preserved return-blind lot failure."""
from pathlib import Path

folder = Path('tools/research/research-0df4abb9548a4e4192b90a07c4f0f467')
source = (folder / 'probe.py').read_text(encoding='utf-8')
replacements = [
    ('from provider import generate,REQUIRED',
     'from provider import generate as original_generate,REQUIRED\nfrom provider_v2 import generate as revised_generate'),
    ("ART/'frozen-designs.json'", "ART/'frozen-designs-v2.json'"),
    ("  targets,receipt=generate(base,r,seen,d['kind']);ready=receipt.loc[receipt.risk_ready,'formation_date']",
     "  generator=revised_generate if d['item_id']=='AER230-01' else original_generate\n"
     "  targets,receipt=generator(base,r,seen,d['kind']);ready=receipt.loc[receipt.risk_ready,'formation_date']"),
    ("short,_=generate(base.iloc[:cut],r,seen,d['kind'])",
     "short,_=generator(base.iloc[:cut],r,seen,d['kind'])"),
    ("plan=read_json(dest/'probe-plan.json');providers=read_json(dest/'providers.json');direction=read_json(dest/'direction-input.json')",
     "suffix='-v2' if d['item_id']=='AER230-01' else ''\n"
     "  plan=read_json(dest/('probe-plan'+suffix+'.json'));providers=read_json(dest/('providers'+suffix+'.json'));direction=read_json(dest/('direction-input'+suffix+'.json'))"),
    ("ref(CODE/'probe.py')", "ref(CODE/'probe_v2.py')"),
]
for old, new in replacements:
    assert source.count(old) == 1, (old, source.count(old))
    source = source.replace(old, new)
source += ("\n active=dict(defs)\n"
           " active['definitions']=[dict(x) for x in defs['definitions']]\n"
           " active['definitions'][0]['probe_plan_ref']=ref(ART/'candidates/AER230-01/probe-plan-v2.json')\n"
           " write_json(ART/'active-designs.json',active)\n")
(folder / 'probe_v2.py').write_text(source, encoding='utf-8')
print('probe_v2.py written')
