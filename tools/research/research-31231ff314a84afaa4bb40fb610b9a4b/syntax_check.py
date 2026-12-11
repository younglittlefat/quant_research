from pathlib import Path
import ast
p=Path(__file__).parent
for f in sorted(p.glob('*.py')):ast.parse(f.read_text(encoding='utf-8-sig'),filename=str(f));print('AST',f.name,flush=True)
