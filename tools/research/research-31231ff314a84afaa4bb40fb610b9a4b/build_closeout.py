"""Prepare read-only/native closeout helpers; counts derive from current frozen jobs."""
from common import *
import ast
oldroot=ROOT/'tools/research/research-7afc15b58d80462b8ad047f3257504db'
newroot=Path(__file__).parent
for name in ('finalize.py','stable_seal.py','final_timing.py','company_action_note_v2.py','issuer_holding_probe.py'):
    text=(oldroot/name).read_text(encoding='utf-8').replace('research-7afc15b58d80462b8ad047f3257504db',RUN).replace('FIRE74','FIRE76').replace('study_v2','study').replace("'round':74","'round':75").replace('task75','task76')
    if name=='finalize.py':
        text=text.replace("ITEMS=[f'FIRE76-{i:02}' for i in range(1,6)]","ITEMS=[f'FIRE76-{i:02}' for i in range(1,6)]\nEXPECTED_CHECKS=sum(len(jobs(k)) for k in policy.KEYS)\nEXPECTED_ROLES=EXPECTED_CHECKS+5*len(ITEMS)")
        text=text.replace('assert len(rows)==125 and checks==100 and len(physical)==125','assert len(rows)==EXPECTED_ROLES and checks==EXPECTED_CHECKS and len(physical)==EXPECTED_ROLES')
        text=text.replace('assert roles==125','assert roles==EXPECTED_ROLES')
        text=text.replace('125 native rolepaths,100 nonBase actualimplementation checks; sharedcache copies are not extra unique accounts. Source/preflight/helper failures and review01 v2 preserved; public12gate and qualification unchanged.','Native rolepaths and nonBase implementation checks derive from frozen jobs; shared-cache copies not extra unique accounts. Source/preflight/helper failures and all corrections preserved; public12gate and qualification unchanged.')
        text=text.replace("'FIRE76 125roles andunique'","'FIRE76 roles andunique'")
        text=text.replace('FIRE76 completed；下一获授权轮新建中央task76，先读五项经济复盘、原 source/target/privategate修复、24必要声明、五项Holm及真实Base/1872参考；保留科学门与当前关闭边界。','FIRE76 completed；下一获授权轮新建中央task76，先读五项经济复盘、实际来源/时点/同分、直接强控制、五项公共Holm和真实Base/1872继承；当前五条冻结路径关闭，原科学门和未执行独立确认保持。')
    if name=='stable_seal.py':
        text=text.replace("assert read_json(REPORT/'receipts/archive.json')['roles_native_readback']==125","assert read_json(REPORT/'receipts/archive.json')['roles_native_readback']==read_json(REPORT/'receipts/account-inventory.json')['role_paths']")
    ast.parse(text);(newroot/name).write_text(text,encoding='utf-8')
print('FIRE76 native closeout helpers AST passed; no accounts created',flush=True)
