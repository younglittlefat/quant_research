"""FIRE61 feasibility-classification projection; economic adapter stays v3."""
from pathlib import Path
import argparse

from quant_research.adapters.storage import RunStore, read_json
from quant_research.continuity.session import session_scope
from quant_research.runner import run_campaign

from study_v3 import OUT, adapter, ledger

CLASSIFICATION={
    'FIRE61-02':'variant','FIRE61-03':'new','FIRE61-04':'variant',
    'FIRE61-06':'variant','FIRE61-07':'variant',
}


def feasibility():
    raw=read_json(OUT/'feasibility-v3.json')
    assert set(raw)==set(CLASSIFICATION)
    fixed={}
    for item,card in raw.items():
        fixed[item]={**card,'classification':CLASSIFICATION[item],
                     'research_allocation_label':card['classification']}
    target=OUT/'feasibility-v4.json'
    if target.exists():
        assert read_json(target)==fixed
    else:
        RunStore(OUT).freeze('feasibility-v4.json',fixed)
    return fixed


def main(limit):
    cards=feasibility()
    l=ledger();a=adapter()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=cards,limit=limit)
    print('FIRE61 completed native comparisons',len(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--limit',type=int)
    args=p.parse_args();main(args.limit)
