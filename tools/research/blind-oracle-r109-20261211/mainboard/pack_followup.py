"""Prepare the shared native quote packets for the follow-up operator. No accounts."""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

from audit_source import OUTPUT, REPORT, archive, artifact_file_identity, now, save
from form_targets import checked
from form_followup import LOCKED
from ops.blind_oracle.stock_orders import packed_market
from quant_research_blind_oracle.adapters.trend_mainboard import STOCK, SUPPLEMENT


def main(name):
    manifest = json.loads((REPORT/"followup-targets-ref.json").read_bytes())
    record=manifest["windows"][name]
    folder=OUTPUT/("followup-"+name)
    def read(k, filename):
        path=folder/filename
        assert artifact_file_identity(path)==record["refs"][k]
        return json.loads(path.read_bytes())
    target=read("targets","targets.json")
    market=read("runtime","market.json")
    ids=set(LOCKED)|{"M"+e[1:] for e in LOCKED}|{"base"}
    assert set(target["grids"])==ids and target["calendar"]==market["sessions"]
    union=sorted({s for g in target["grids"].values() for w in g.values() for s in w})
    packed_path=folder/"stock-market.zip"
    adapter=SimpleNamespace(stock_path=lambda:OUTPUT/STOCK)
    result=packed_market(packed_path,target["calendar"],union,market,OUTPUT/SUPPLEMENT if name=="early" else None,
                         record["refs"]["runtime"],target["universe"],SimpleNamespace(adapter=adapter,cache={}))
    with ZipFile(packed_path) as packet:
        meta=json.loads(packet.read("metadata.json"))
        assert meta["codes"]==union and meta["sessions"]==market["sessions"]
        assert meta["source_ref"]==(record["refs"]["runtime"] if name=="early" else market["packet"])
        assert all(x["board_lot_rule"]=="main" for x in meta["instruments"])
    assert archive(packed_path)==result
    output=dict(window=name,at=now(),target=record["refs"]["targets"],runtime=record["refs"]["runtime"],
        shared_market=result,union=len(union),slots={k:15 if k=="base" else 5 for k in sorted(ids)},
        program=archive(Path(__file__)))
    save(REPORT/("followup-"+name+"-market-ref.json"),output)
    print(name,output["union"],result,archive(REPORT/("followup-"+name+"-market-ref.json")),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("window",choices=["early","recent","continuous"])
    main(parser.parse_args().window)
