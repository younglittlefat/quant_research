"""Archive corrected human semantics/cost composition; reuse all account bytes."""
from datetime import datetime,timezone
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json
from publish import ROOT,OUT,REPORT,restore


def main():
    store=CentralStore();bundles={}
    for name,p in [('screen-reviews-cost-split',OUT/'reviews/screen'),('cost-split-reports',REPORT),
                   ('explanation-corrections',OUT/'review-corrections')]:
        bundle=store.freeze_tree(p);bundles[name]={'bundle':bundle,'readback':restore(store,bundle,name)}
    objects=[store.stage_object(ROOT/'tools/research/round7-fire'/name)
             for name in ('hypotheses.py','review_results.py','render_review.py')]
    store.register_objects(objects)
    receipt={'bundles':bundles,'code_refs':objects,'observed_at_utc':datetime.now(timezone.utc).isoformat(),
        'all49_economic_metrics_and_ranking_unchanged':True,'account_replay_count':0,
        'scope':'Original-code six semantics corrections; dailycost split into orderfee and dividendtax; I12A2 direct-parent actual-cost evidence; compactmatrix report.'}
    path=REPORT/'receipts/review-cost-split-archive.json';write_json(path,receipt)
    obj=store.stage_object(path);store.register_objects([obj]);print(obj['sha256'],flush=True)


if __name__=='__main__':main()
