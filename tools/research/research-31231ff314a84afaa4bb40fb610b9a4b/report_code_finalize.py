"""Reporting helpers only; frozen research code/inputs/targets unchanged."""
from common import *
import ast
root=Path(__file__).parent
p=root/'summary.py';text=p.read_text(encoding='utf-8')
text=text.replace("revision='-v2' if item=='FIRE76-01' else ''", "revision='-v2' if (REPORT/'candidates'/item/'judgment-v2.json').exists() else ''")
text=text.replace("rows[0]['review_ref']=reference(REPORT/'candidates/FIRE76-01/review-v2.md')", "for row in rows:\n latest=REPORT/'candidates'/row['item_id']/'review-v2.md'\n if latest.exists():row['review_ref']=reference(latest)")
text=text.replace("controls='；'.join", "review_name=Path(z['review_ref']['path']).name;controls='；'.join")
text=text.replace("{z['item_id']}/review.md", "{z['item_id']}/{review_name}")
ast.parse(text);p.write_text(text,encoding='utf-8')
p=root/'finalize.py';text=p.read_text(encoding='utf-8').replace("'first-feedback-wait',", "")
ast.parse(text);p.write_text(text,encoding='utf-8')
print('Latest human refs and real stages bound; no frozen primary source/plan/targets modified',flush=True)
