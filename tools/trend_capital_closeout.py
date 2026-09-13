"""Archive and append the completed capital comparison, retaining all history."""
from copy import deepcopy
from pathlib import Path
import shutil

from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require
from trend_capital_validation import ROOT,OLD,OUT,TRIAL,ref

REPORT=ROOT/'reports/trend-capital-v1'


def main():
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=ledger.status()['state'];trial=state['trials'][TRIAL]
    require(state['lease'] is None and trial['status']=='completed' and trial['reflection'].get('pending'),
        'review needs completed, unreflected execution; inspect before repeating')
    used=deepcopy(state['used']);latest=read_json(OUT/'cohort-validation-latest.json')
    admission=read_json(OUT/'capital-admission-latest.json');folder=OUT/'reviews'/TRIAL
    rows=read_json(folder/'cohort-summary.json');summary=read_json(folder/'summary.json')
    attribution=read_json(folder/'cohort-attribution.json');qualifications=read_json(folder/'qualification.json')
    require(len(rows)==17 and latest['finding']['accounts']==204 and summary['formal_replacement_qualified']==0,
        'completed evidence inventory differs')
    by_id={r['window_id']:r for r in rows};full=by_id['full_supported'];detail=attribution['full_supported']['candidate:normal']
    concentration=(detail['pnl_cny']['518880.SH']+detail['pnl_cny']['513520.SH'])/detail['total_pnl_cny']
    for name in ['README.md','cohort-review.md','research-review.md','cohort-metrics.csv','cohort-comparison.png','cohort-comparison.svg']:
        shutil.copyfile(REPORT/name,folder/name)
    reflection={'trial_id':TRIAL,
        'observed':'All17 independent100000-CNY cohorts and204 accounts audited and NAS-archived. Raw return/volatility/drawdown dominance11/17; normal four gates10/17; all three paths and cash/no-trend screens6/17; formal replacement0.',
        'explanation':'Capital materially changes real orders, allocation and relative fees. Full-supported candidate annual return5.8933% versus deployed2.6830%, compared with old4.6929%/-4.0494%. The gap shrinks from8.7422pp to3.2104pp. Same-asset no-trend returns4.7576%, leaving1.1358pp trend increment; both recent starts still fail that control despite holding all seven assets.',
        'next_action':'The user-requested capital standardization and fixed-cohort comparison are complete. Pause. Any explicit resumed research must recall this review, preserve all failing windows and first validate new data/definitions without reusing history as new OOS.',
        'memory_application':'Same parent18, formula and economic round43. Capital selected after seeing old outcomes adds no independent economic mechanism or future confirmation. Retain failed20, successful repair21, failed17/repaired18, old17-cohort evidence, iter42 and unknown earlier-history boundaries.',
        'asset_attribution':{'full_supported':attribution['full_supported'],'all_cohort_ref':ref(folder/'cohort-attribution.json')},
        'regime_attribution':{'2022_official':attribution['wf_02_20220104_20230104']['candidate:normal'],
            '2023_official':attribution['wf_03_20230105_20240105']['candidate:normal'],
            '2024_bad_halfyear':attribution['nonoverlap_08']['candidate:normal'],
            'recent':{k:attribution[k] for k in ['recent_bridge','v1_recent']}},
        'bad_windows':[{'window_id':r['window_id'],'candidate_total_return':r['candidate_total_return'],
            'base_total_return':r['base_total_return'],'failed_checks':r['failed_checks']} for r in rows if not r['three_paths_and_controls']],
        'concentration':{'gold_pnl_cny':detail['pnl_cny']['518880.SH'],'japan_pnl_cny':detail['pnl_cny']['513520.SH'],
            'share_of_net_profit':concentration,'actual_candidate_mean_gross':full['candidate_mean_gross'],
            'actual_deployed_mean_gross':full['base_mean_gross'],
            'recent_held_symbols':{k:attribution[k]['candidate:normal']['held_symbols'] for k in ['recent_bridge','v1_recent']}},
        'information_clock':'Unchanged252-session positive trend,63-session risk and every20 global sessions; known initial target, next raw open or fresh statefulT+2. Candidate/control daily targets match parent exactly. Current-revision historical data have no certified first-publication vintage.',
        'control_findings':{'full_supported_no_trend_annual_return':full['no_trend_annual_return'],
            'trend_increment_by_cohort':{r['window_id']:r['no_trend_annual_gap'] for r in rows},
            'qualified_numeric_windows':summary['three_paths_and_controls_windows'],
            'newly_passing_windows':summary['newly_passing_windows'],'newly_failing_windows':summary['newly_failing_windows']},
        'failure_boundary':'Full-supported planning power8.40% at the frozen1pp effect is below80%. No cohort has formal replacement qualification. Recent no-trend failures persist; nonoverlap09 drawdown4.4571% exceeds Base4.4005% and the unchanged zero-increase gate. Capacity, first-publication vintage, prospective evidence and shadow/switching remain unavailable. No production change.',
        'learning_refs':[ref(folder/n) for n in ['cohort-summary.json','cohort-attribution.json','initial-lot-feasibility.json',
            'qualification.json','research-review.md','cohort-review.md']],
        'implementation_refs':[ref(ROOT/'tools'/n) for n in ['trend_capital_report.py','trend_capital_plot.py','trend_capital_closeout.py']]}
    require(abs(qualifications['full_supported']['power']['power']-.08399758736283319)<1e-12,'review power differs')
    write_json(folder/'reflection.json',reflection)
    bundle=ledger.store.freeze_tree(folder)
    ledger.reflect({'trial_id':'TREND-CAPITAL-ADMISSION-20','related_trial':'TREND-CAPITAL-ADMISSION-21',
        'observed':'The original positional target comparison failure remains an infrastructure failure. Repair21 completed all12 old accounts/96 exact tables,50 source transports and three1473-day100000-CNY native paths.',
        'explanation':'Only target row ordering was canonicalized by unique date/symbol keys; every value and the other7 table row orders are exact. No strategy, quote, cost or gate was retuned.',
        'next_action':'Use the completed capital21 admission and reviewed22 comparisons; do not rerun20 or erase its failed reservation.',
        'memory_application':'Failed20 retains its code, partial archive and full reserved resources; completed21 is a linked repair, not a replacement of old history.',
        'failure_boundary':'Execution repair is not independent alpha evidence or a formal deployment qualification.',
        'learning_refs':[admission['admission_ref'],ref(Path(admission['root'])/'old-capital-parity.json')]})
    ledger.reflect(reflection)
    ledger.converge({'direction_id':trial['direction_id'],'verdict':'inconclusive',
        'reason':'All17 fixed100000-CNY cohorts are reviewed;6 pass numerical paths/controls and none qualify for replacement.',
        'failure_boundary':reflection['failure_boundary'],
        'reopen_condition':'Explicitly authorized new evidence or a different independently motivated mechanism after central history recall; no selecting winning windows or relaxing existing gates.',
        'next_action':reflection['next_action']})
    current=ledger.status()['state'];mandate=deepcopy(ledger.mandate(current))
    before=mandate['execution']['recovery_boundary']
    require('Native 10000-CNY' in before and mandate['execution']['initial_cash']==100000.,'unexpected current capital description')
    mandate['execution']['recovery_boundary']=before.replace('Native 10000-CNY','Native 100000-CNY')
    mandate['capital_review_ref']=ref(folder/'reflection.json')
    write_json(OUT/'mandate-final-100k.json',mandate)
    ledger.revise({'mandate':mandate,'authorization_ref':mandate['requirements_ref'],
        'reason':'Completed the user-authorized capital comparison. Synchronize only the current source-boundary cash wording with already-executed initial_cash100000 and link its review. Keep trial22 original request/plan verbatim; all numeric execution rules, risk/statistics, data, outcomes and cumulative usage are unchanged.'})
    ledger.decide({'mode':'paused','reason':'The bounded user request is complete:100000-CNY configuration/skills/docs and all17 same-cohort comparisons are archived and reviewed. The continuous app goal remains paused.',
        'next_action':reflection['next_action'],
        'resume_condition':'An explicit resumed research instruction; preserve current capital, cumulative budget and all old/new counterexamples.'})
    final=ledger.status()['state'];require(final['used']==used,'closeout changed cumulative usage')
    handoff=ledger.handoff(compact=True)
    require(handoff['lease'] is None and not handoff['pending_trials'] and not handoff['work_counts']['reflection_missing'],
        'closeout left pending work or reflections')
    write_json(REPORT/'handoff-20260911.json',handoff)
    index={'capital_config_ref':ref(ROOT/'src/quant_research/data/trend_backtest.json'),'admission':admission,
        'capital_validation':latest,'review_bundle':bundle,'reflection_ref':ref(folder/'reflection.json'),
        'handoff_ref':ref(REPORT/'handoff-20260911.json'),'active_mandate_ref':ref(OUT/'mandate-final-100k.json'),
        'summary':summary,'comparison_data_status':'Completed, reviewed, historical100000-CNY sensitivity; not formal replacement qualification.'}
    write_json(REPORT/'evidence-index.json',index)
    old_index_path=ROOT/'reports/trend-continuous-v1/evidence-index.json';old_index=read_json(old_index_path)
    old_index.update(research_status='Old10000-CNY evidence retained; new100000-CNY17-cohort/204-account validation22 complete and reviewed.10 normal gates,6 all-path/control screens,formal replacement0. Paused,no pending trial or lease.',
        capital_validation_100k={'evidence_index_ref':ref(REPORT/'evidence-index.json'),'review_bundle':bundle})
    write_json(old_index_path,old_index)
    print('Capital review complete. mode',handoff['mode'],'lease',handoff['lease'],'pending',handoff['pending_trials'])
    print('Review bundle',bundle['sha256']);print('Remaining budgets',handoff['budget_remaining'])


if __name__=='__main__':main()
