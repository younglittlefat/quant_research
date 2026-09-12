"""Register missing reflection fields using the already frozen complete review."""
from pathlib import Path
import json
import shutil
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from trend_history_inventory import ref
from trend_history_finish_pipeline import converge

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
trial='TREND-HISTORY-RECENT-BATCH-50'
old=OUT/'reviews'/trial
folder=OUT/'input-finalization/recent-review-registration-recovery'
folder.mkdir()
shutil.copyfile(__file__,folder/Path(__file__).name)
shutil.copyfile(OUT/'finish-trend_history_supplement_review-review-20260913.log',folder/'original-error.log')
summary=read_json(old/'summary.json')
assets=pd.read_csv(old/'asset-attribution.csv')
concentration=[]
for (did,cid),frame in assets.groupby(['definition_id','window_id'],sort=True):
    concentration.append(dict(definition_id=did,window_id=cid,total_pnl_cny=float(frame.pnl_cny.sum()),
        largest_positive_asset_pnl=frame.nlargest(3,'pnl_cny')[['symbol','pnl_cny']].to_dict(orient='records'),
        largest_average_nav_weight=float(frame.average_nav_weight.max())))
write_json(folder/'concentration.json',concentration)
reflection=read_json(old/'reflection.json')
reflection.update(bad_windows=dict(ref=ref(old/'cohort-metrics.csv'),failed_definition_cohorts=summary['definition_cohorts']-summary['normal_four_pass']),
    concentration=dict(ref=ref(folder/'concentration.json')),information_clock=summary['boundary'],
    control_findings=dict(ref=ref(old/'control-comparisons.csv'),boundary=summary['boundary']))
write_json(folder/'reflection.json',reflection)
ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
write_json(folder/'receipt.json',dict(reason='The frozen review omitted required reflection fields; all account calculations and NAS audits were already complete.',
    original_summary_ref=ref(old/'summary.json'),original_reflection_ref=ref(old/'reflection.json'),
    replacement_reflection_ref=ref(folder/'reflection.json'),candidate_accounts_recomputed=0))
recovery_bundle=ledger.store.freeze_tree(folder)
ledger.reflect(read_json(folder/'reflection.json'))
report=ROOT/'reports/trend-history-capital-v1/recent-review.json'
write_json(report,summary)
obj=ledger.store.stage_object(report);obj['sources']=['quant-research:'+report.relative_to(ROOT).as_posix()]
ledger.store.register_objects([obj])
write_json(OUT/'recent-reviewed-latest.json',dict(trial_id=trial,summary=summary,bundle=read_json(old/'artifact_bundle.json'),
    review_ref=ref(old/'summary.json'),registration_recovery_ref=ref(folder/'receipt.json'),recovery_bundle=recovery_bundle))
converge(ledger,trial)
print(json.dumps(summary),flush=True)
