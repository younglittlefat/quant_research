from common import *
p=CODE/'probe.py';s=p.read_text(encoding='utf-8-sig');s=s.replace("for d in defs['definitions']:","for d in defs['definitions']:\n  if d['item_id'] in ('AER250-01','AER250-02'):\n   if (ART/'candidates'/d['item_id']/'target-probe.json').exists():rows.append(read_json(ART/'candidates'/d['item_id']/'target-probe.json'))\n   continue")
(CODE/'probe_remaining.py').write_text(s,encoding='utf8',newline='\n')
print('remaining source/target/causal probes only, no accounts')
