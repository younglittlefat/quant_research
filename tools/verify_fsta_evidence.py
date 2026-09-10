"""Strictly read every account and bind reviewed decisions to the completed round."""
from collections import Counter
from pathlib import Path
import shutil
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.fsta_definitions import LANE

ROOT=Path(__file__).resolve().parents[1];RUN=ROOT/'artifacts/runs/fsta-round02';REPORT=ROOT/'reports/fsta-round02'
plan=read_json(RUN/LANE/'plan.json');store=RunStore(RUN/'_accounts')
files=sorted((RUN/LANE/'items').glob('*/result.json'))
assert len(files)==15
unique={};roles=0;rows=0;tables_count=0;code_root=RUN/'runtime-source/quant_research'
for name,digest in plan['code_files'].items():
    path=code_root/name
    if not path.exists():
        source=ROOT/'src/quant_research'/name
        assert file_hash(source)==digest,'Freeze executed source before changing version'
        path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,path)
    assert file_hash(path)==digest
for f in files:
    result=read_json(f);assert result['status']=='completed'
    assert result['plan_id']==canonical_hash(plan)
    assert set(result['accounts'])==set(plan['roles'])
    for role,ref in result['accounts'].items():
        roles+=1;identifier=ref['account_id']
        assert canonical_hash(ref['identity'])==identifier
        assert file_hash(store.root/'accounts'/identifier/'manifest.json')==ref['manifest_sha256']
        assert ref['audit']['status']=='passed'
        if identifier in unique:continue
        frames,manifest=store.load_account(identifier,ref['identity'],required=True)
        unique[identifier]=manifest
        tables_count+=len(frames);rows+=sum(len(f) for f in frames.values())
details=read_json(REPORT/'deep_evidence.json')['items'];assert len(details)==15
maximum=0.;windows=0
for d in details:
    for role in ['candidate','control']:maximum=max(maximum,d[role]['max_pnl_reconciliation_error_cny'])
    w=read_json(ROOT/d['trace']['windows']);assert len(w)==5
    windows+=sum(x['status']=='reconstructed' for x in w)
    for x in w:
        if x['status']!='reconstructed':continue
        for name in ['candidate_entry','base_entry']:
            t=x[name]
            if t['status']!='reconstructed':continue
            assert t['formation_date']<t['entry_date']
            assert t['entry_order']['fill_quantity']>0
            assert t['latest_filled_order']['formation_date']<t['latest_filled_order']['trade_date']
assert maximum<1e-5
events=[]
for f in [RUN/LANE/'events.jsonl',RUN/'_accounts/events.jsonl']:
    if f.exists():
        import json
        events.extend(json.loads(line) for line in f.read_text(encoding='utf-8').splitlines() if line)
timings={}
for e in events:
    if e['phase']=='completed':timings.setdefault(e['stage'],[]).append(e['elapsed_seconds'])
receipt={'status':'passed','items':15,'account_roles':roles,'unique_accounts':len(unique),'tables':tables_count,'rows':rows,
         'reconstructed_windows':windows,'max_daily_pnl_reconciliation_error_cny':maximum,'source_identity':plan['source_identities'],
         'timings':{k:{'calls':len(v),'total_seconds':sum(v),'mean_seconds':sum(v)/len(v)} for k,v in timings.items()},
         'executed_source_files':len(plan['code_files']),'plan_sha256':file_hash(RUN/LANE/'plan.json')}
write_json(REPORT/'evidence_verification.json',receipt);print(receipt)
