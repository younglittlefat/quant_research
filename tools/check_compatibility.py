"""Current source vs frozen targets; stricter FIRE admission is intentional."""
from pathlib import Path
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.lanes.adapters import Context,REGISTRY
from quant_research.runner import frame_identity
from quant_research.core.experiment import EvidenceError

ROOT=Path(__file__).resolve().parents[1]
context=Context(ROOT/'artifacts/snapshots-v3')
rows=[]
for lane,cls in REGISTRY.items():
    adapter=cls(lane,context)
    for spec,key in zip(adapter.specs,adapter.keys):
        r=read_json(ROOT/'artifacts/runs/initial-v2'/lane/'items'/spec.item_id/'result.json')
        for role,direction in [('candidate',1),('control',0),('reverse',-1)]:
            t,d=adapter.targets(key,direction)
            assert frame_identity(t)==r['accounts'][role]['identity']['targets'],(spec.item_id,role)
            try:
                adapter.preflight(t,d)
                status='admitted'
            except EvidenceError as e:
                if not adapter.is_fire:raise
                status=str(e)
                assert 'required sleeve' in status
            rows.append({'item':spec.item_id,'role':role,'target_identity':'exact','current_admission':status})
        print(spec.item_id,'three target identities exact',flush=True)
write_json(ROOT/'reports/second-pass-v1/compatibility.json',{'comparisons':rows,'targets_exact':len(rows),'scope':'targets unchanged; historical FIRE is now correctly inadmissible at original 50000 capital'})
