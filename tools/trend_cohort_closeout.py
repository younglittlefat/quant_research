"""Archive and reflect the completed, fixed 17-cohort historical validation."""
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-continuous-v1'
REPORT=ROOT/'reports/trend-continuous-v1'
TRIAL='TREND-COHORT-VALIDATION-19'


def ref(path):
    return {'path':str(Path(path).resolve()),'sha256':file_hash(path)}


def main():
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    state=ledger.status()['state'];trial=state['trials'][TRIAL]
    assert state['lease'] is None and trial['status']=='completed'
    assert trial['reflection'].get('pending'), 'Review already resolved; inspect before appending another interpretation'
    latest=read_json(OUT/'cohort-validation-latest.json')
    assert latest['finding']['execution_status']=='completed' and latest['finding']['accounts']==204
    folder=OUT/'reviews'/TRIAL
    summary=read_json(folder/'summary.json')
    rows=read_json(folder/'cohort-summary.json')
    attribution=read_json(folder/'cohort-attribution.json')
    assert len(rows)==17 and len(summary['three_paths_and_controls_windows'])==6
    shutil.copyfile(REPORT/'cohort-review.md',folder/'cohort-review.md')
    reflection={
        'trial_id':TRIAL,
        'observed':'17 independent10000-CNY starts/204 accounts audited and archived. Raw return-volatility-drawdown dominance11/17; normal four numerical gates10/17; all three paths and cash/no-trend screens6/17. Formal replacement0.',
        'explanation':'Most of the full-supported Base gap already exists in same-asset no-trend allocation. Trend adds1.81pp annual over that control, but fails it in both recent starts. Lower commission and different asset exposures are material; candidate actual gross37.70% exceeds Base16.46%, so lower gross than Base is not the explanation.',
        'next_action':'Preserve all cohort and control failures; do not select only winning windows or change the frozen formula. Any resumed exploration must first recall central history and verify the next declared allocation can execute at10000-CNY lot/ticket granularity before registration.',
        'memory_application':'One parent mechanism, same round43;17 historical cohorts add no independent economic mechanisms, no new OOS and no future confirmation. Keep failed17, repaired18, prior iter42 and all earlier unknown-history boundaries.',
        'asset_attribution':{'full_supported':attribution['full_supported'],'all_cohort_ref':ref(folder/'cohort-attribution.json')},
        'regime_attribution':'2022 official window profit345.82CNY with soymeal466.06 offsetting other losses;2023 official profit285.95 with Japan+gold465.12.2024 nonoverlap08 loses in soymeal/energy/metals. Two recent starts hold only HK/metals/soymeal, despite seven declared asset targets.',
        'bad_windows':[{'window_id':r['window_id'],'candidate_total_return':r['candidate_total_return'],'base_total_return':r['base_total_return'],'failed_checks':r['failed_checks']} for r in rows if not r['three_paths_and_controls']],
        'concentration':'Gold974.42CNY and Japan675.16CNY supply62.67% of full-supported net2632.29CNY. Recent starts cannot reproduce the same holdings under lot and500-CNY minimum-order rules; exact initial feasibility is archived.',
        'information_clock':'Original252-session positive trend/63-session risk/every20 global sessions; independent initial balances and last-known target, next raw open or statefulT+2. Current-revision historical bars, without original publication certification.',
        'control_findings':{'full_supported_no_trend_annual_return':rows[0]['candidate_annual_return']-rows[0]['no_trend_annual_gap'],
            'normal_trend_increment_by_cohort':{r['window_id']:r['no_trend_annual_gap'] for r in rows},
            'qualified_numeric_windows':summary['three_paths_and_controls_windows']},
        'failure_boundary':'Full-supported power9.13% at the frozen1pp annual effect remains below80%; all17 windows lack formal replacement qualification. Numerical failures are valid historical counterexamples; they are not source errors. Source/capacity/future/shadow/switching limitations remain. No production change.',
        'learning_refs':[ref(folder/'cohort-summary.json'),ref(folder/'cohort-attribution.json'),ref(folder/'initial-lot-feasibility.json'),ref(folder/'cohort-review.md')]
    }
    write_json(folder/'reflection.json',reflection)
    review_bundle=CentralStore().freeze_tree(folder)
    ledger.reflect(reflection)
    ledger.converge({'direction_id':trial['direction_id'],'verdict':'inconclusive',
        'reason':'Completed all17 historical cohorts: only6 pass numerical paths and controls; no formal replacement qualification.',
        'failure_boundary':reflection['failure_boundary'],
        'reopen_condition':'New predeclared evidence or an explicitly different mechanism after central history recall; no best-window or post-outcome threshold selection.',
        'next_action':reflection['next_action']})
    ledger.decide({'mode':'paused','reason':'The app research goal is paused; this bounded cohort follow-up is complete. No pending trials or lease.',
        'next_action':reflection['next_action'],'resume_condition':'Resume the continuous research goal or provide another explicit research instruction; retain cumulative budget and all failures.'})
    handoff=ledger.handoff(compact=True)
    write_json(REPORT/'handoff-20260911-cohort-review.json',handoff)
    index=read_json(REPORT/'evidence-index.json')
    index.update(research_status='One fully reviewed economic mechanism;17 independent-start cohorts/204 accounts complete;10 normal gates and6 all-path/control screens pass; formal replacement0. Research goal paused, no lease or pending trial.',
        first_candidate_review=ref(OUT/'reviews/TREND-CROSSASSET-18/review.json'),
        cohort_validation={'execution':latest,'review_bundle':review_bundle,'reflection_ref':ref(folder/'reflection.json'),
            'handoff_ref':ref(REPORT/'handoff-20260911-cohort-review.json')})
    write_json(REPORT/'evidence-index.json',index)
    print('Cohort reflection archived; central mode',handoff['mode'],'lease',handoff['lease'],'pending',handoff['pending_trials'])
    print('Review bundle',review_bundle['sha256'])


if __name__=='__main__':main()
