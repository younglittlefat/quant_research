"""Read frozen Base and correlation-parent source for final economic description."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.contracts import verify_ref, require
from quant_research.continuity.session import reference
from workflow_v2 import context
root,out,report,ledger=context('D:/git/quant-research-worktrees/sep26-trend61')
m=read_json(out/'mandate-before.json')
b=m['benchmarks']['deployed']
gate=read_json(verify_ref(b['config']['admission_ref'],root))
runtime=read_json(verify_ref(gate['runtime_ref'],root))
print('RUNTIME_KEYS',list(runtime))
config_ref={'path':runtime['configuration'],'sha256':runtime['configuration_sha256']}
config=read_json(verify_ref(config_ref,root))
print('CONFIG',json.dumps(config,ensure_ascii=False))
parent=ledger.status()['state']['trials']['TREND-R5-CORRELATION-BUDGET']['candidate']
source=verify_ref(parent['entrypoint'],root)
print('PARENT_CONFIG',json.dumps(parent['config'],ensure_ascii=False))
print('PARENT_CODE',source.read_text(encoding='utf8'))
path=out/'base-and-parent-source.json'
require(not path.exists(),'preserve source evidence')
write_json(path,{'base_provider_ref':b['entrypoint'],'admission_ref':b['config']['admission_ref'],'runtime_ref':gate['runtime_ref'],'configuration_ref':config_ref,'configuration':config,'parent_provider_ref':parent['entrypoint'],'parent_config':parent['config']})