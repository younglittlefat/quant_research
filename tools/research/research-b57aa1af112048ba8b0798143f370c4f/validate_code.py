from pathlib import Path
import py_compile,json
from quant_research.adapters.storage import write_json
ROOT=Path(__file__).resolve().parents[3];RUN='research-b57aa1af112048ba8b0798143f370c4f'
paths=sorted((ROOT/'tools/research'/RUN).glob('*.py'));bad={}
for p in paths:
 t=p.read_text(encoding='utf-8-sig');found=[ord(c) for c in t if ord(c)<32 and c not in '\n\r\t']
 if found:bad[str(p)]=found
assert not bad,bad
for p in paths:py_compile.compile(str(p),doraise=True)
write_json(ROOT/'reports'/RUN/'receipts/code-validation-initial.json',{'control_characters':bad,'compiled':[str(p.relative_to(ROOT)) for p in paths]})
print(len(paths),'control-character scan then py_compile passed')
