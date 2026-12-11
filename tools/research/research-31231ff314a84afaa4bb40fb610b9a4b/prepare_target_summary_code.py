from common import *
import ast
text=(ROOT/'tools/research/research-4f336a16ee924bf885421c11ba8b3b7d/target_summary.py').read_text(encoding='utf-8').replace('research-4f336a16ee924bf885421c11ba8b3b7d',RUN).replace('FIRE75','FIRE76')
ast.parse(text);Path(__file__).with_name('target_summary.py').write_text(text,encoding='utf-8');print('Frozen target-only summary helper AST checked',flush=True)
