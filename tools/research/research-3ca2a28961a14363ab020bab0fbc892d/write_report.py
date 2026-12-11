"""Check final human AER226 report against actual six full attempts and partial debt."""
from pathlib import Path
from quant_research.adapters.storage import read_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-3ca2a28961a14363ab020bab0fbc892d';REPORT=ROOT/'reports'/RUN;ART=ROOT/'artifacts/research-sessions'/RUN
s=read_json(REPORT/'summary.json');p=read_json(ART/'progress.json');content=(REPORT/'README.md').read_text(encoding='utf-8')
assert s['run_id']==RUN and s['round_number']==226 and len(s['full_attempts'])==6
assert (p['N'],p['M'],p['R'],p['ready'])==(5,6,6,True)
assert all(x['item_id'] in content for x in s['full_attempts'])
assert 'N=5、M=6、R=6、ready=true' in content and '旧失败' in content and '首发PIT' in content
assert (REPORT/'candidates/AER226-06/review-initial-failure.md').exists()
print(session.reference(REPORT/'README.md'))
