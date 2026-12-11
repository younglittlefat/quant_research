from pathlib import Path
folder = Path('tools/research/research-0df4abb9548a4e4192b90a07c4f0f467')
s = (folder / 'probe_v3.py').read_text(encoding='utf-8')
a = 'from provider import generate as original_generate,REQUIRED'
assert s.count(a) == 1
s = s.replace(a, 'from provider import generate as original_generate\nfrom provider_v3 import REQUIRED')
a = "ref(CODE/'probe_v3.py')"
assert s.count(a) == 1
s = s.replace(a, "ref(CODE/'probe_v3b.py')")
(folder / 'probe_v3b.py').write_text(s, encoding='utf-8')
print('probe_v3b.py written')
