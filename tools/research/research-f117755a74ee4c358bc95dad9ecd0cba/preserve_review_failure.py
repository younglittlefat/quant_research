"""Preserve the failed helper version from its exact original edit and link corrected identity."""
from common import ROOT,OUT,RUN
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference

p=ROOT/'tools/research'/RUN/'review_inputs03.py';text=p.read_text(encoding='utf-8')
text=text.replace('from quant_research.adapters.storage import read_json,write_json\nfrom study import reference\n','from quant_research.adapters.storage import read_json,write_json,reference\n')
lines=text.splitlines(keepends=True)
text=''.join(s for s in lines if 'review_inputs03初次错误从storage导入reference' not in s)
dest=OUT/'failed-code'/'review_inputs03-importerror-v1.py';dest.parent.mkdir(exist_ok=True)
assert not dest.exists();dest.write_text(text,encoding='utf-8')
logs=sorted((OUT/'stdout').glob('*review_inputs03.txt'))
failed=[p for p in logs if 'ImportError' in p.read_text(encoding='utf-8')]
assert len(failed)==1
write_json(OUT/'review-input-correction.json',{'original_executed_path':str(p),'failed_version_ref':reference(dest),'version_preservation':'Exact original edit reconstructed before subsequent mutation: original import line restored, later deviation note removed; original error stdout retained. Not a new execution.', 'failed_stdout_ref':reference(failed[0]),'corrected_version_ref':reference(p),'affected_scope':'Report inputs/registration only; original native accounts unchanged; subsequent missing judgment registration stderr retained','new_account_runs':0})
print('Failed input helper bytes and stdout linked to corrected report-only code',flush=True)
