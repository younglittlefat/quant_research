from pathlib import Path
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';CODE=ROOT/'tools/research'/RUN
s=(CODE/'probe_extension.py').read_text(encoding='utf-8')
s=s.replace('from provider_v2 import generate,REQUIRED','from provider_v4 import generate,REQUIRED')
s=s.replace("defs=read_json(ART/'frozen-extension.json')","defs={'definitions':[read_json(ART/'frozen-07.json')['definition']],'window':{'start':'2021-07-01','end':'2023-12-29'}}")
s=s.replace("ref(CODE/'probe.py')","ref(Path(__file__))")
s=s.replace("REPORT/'receipts/target-audit-extension.json'","REPORT/'receipts/target-audit-07.json'")
(CODE/'probe07.py').write_text(s,encoding='utf-8')
print('ready')
