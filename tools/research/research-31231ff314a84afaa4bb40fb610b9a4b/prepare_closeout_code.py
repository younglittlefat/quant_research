from common import *
import ast
newroot=Path(__file__).parent;oldroot=ROOT/'tools/research/research-4f336a16ee924bf885421c11ba8b3b7d'
text=(oldroot/'stable_seal.py').read_text(encoding='utf-8').replace('research-4f336a16ee924bf885421c11ba8b3b7d',RUN).replace('FIRE75','FIRE76')
ast.parse(text);(newroot/'stable_seal.py').write_text(text,encoding='utf-8')
for name in ('finalize.py','completion.py'):
 text=(newroot/name).read_text(encoding='utf-8').replace("'round':75","'round':76").replace("'batch_round':7","'batch_round':8").replace("'direction-wait'","'direction_waiting'").replace('下一获授权轮新建中央task76','下一获授权轮从中央领取新task')
 ast.parse(text);(newroot/name).write_text(text,encoding='utf-8')
print('FIRE76 closeout helpers actual round/phase source adapted, AST passed; no targets/accounts',flush=True)
