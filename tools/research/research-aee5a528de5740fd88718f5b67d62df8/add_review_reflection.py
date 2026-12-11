from pathlib import Path
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';p=ROOT/'tools/research'/RUN/'review.py'
text=p.read_text(encoding='utf-8');anchor="  write_json(report/'result-reference.json',read_json(folder/'evaluation-receipt.json'))"
extra="""  original=l.status()['state']['trials'][d['trial_id']]['reflection']
  reflection={**original,'trial_id':d['trial_id'],'observed':analysis['controls_and_qualification'],
    'explanation':analysis['decision'],'memory_application':d['history']+' Current evidence: '+analysis['decision'],
    'next_action':'Preserve frozen result; only a new prespecified independent source-qualified observation meeting original gates can reopen this exact definition.',
    'failure_boundary':analysis['decision'],'learning_refs':[review_ref,session.reference(report/'review.md')]}
  l.reflect(reflection)
"""
assert anchor in text;text=text.replace(anchor,extra+anchor);p.write_text(text,encoding='utf-8')
