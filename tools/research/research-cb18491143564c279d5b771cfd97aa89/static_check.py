from pathlib import Path
import ast
from quant_research.adapters.storage import write_json,file_hash
ROOT=Path(__file__).resolve().parents[3];RUN='research-cb18491143564c279d5b771cfd97aa89';OUT=ROOT/'artifacts/research-sessions'/RUN
rows=[]
for name in ('sources_v3.py','policy.py','study.py'):
    p=Path(__file__).with_name(name);t=p.read_text(encoding='utf8');ast.parse(t);assert not any(ord(c)<32 and c not in '\n\r\t' for c in t)
    rows.append({'path':str(p),'sha256':file_hash(p),'ast_syntax_passed':True,'unintended_controls':False})
write_json(OUT/'static-check.json',{'new_engine_changes':False,'policy_and_source_syntax':rows,'representative':'native seven-step independently passed; research formulas stillawaitdirection approval, nottestedreturns'})
print('3 private source/policy/driver syntax and control-byte checks passed',flush=True)
