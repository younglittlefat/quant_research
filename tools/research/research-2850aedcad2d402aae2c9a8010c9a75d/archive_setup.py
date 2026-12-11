from common import *
import sys
p=CODE/'archive_completion.py';s=p.read_text(encoding='utf8').replace("'round_number':252","'round_number':253").replace("'batch_round':'8/10'","'batch_round':'9/10'");p.write_text(s,encoding='utf8',newline='\n')
p=CODE/'final_receipts_readback.py';s=p.read_text(encoding='utf8').replace("'period-and-role-scope-note.json'","'target-first-lot-scope-note.json'").replace(",REPORT/'period-and-role-scope-note.md'",'').replace('period/role note originalSHA','first-lot mode scope note originalSHA');p.write_text(s,encoding='utf8',newline='\n')
