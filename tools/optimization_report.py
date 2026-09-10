"""Publish measured engineering evidence and append its preregistered evaluation."""
from datetime import datetime,timezone
from pathlib import Path
import statistics
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.learning import LearningJournal

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/'reports/optimization-v1'


def main():
    measurements={name:read_json(ROOT/'artifacts/optimization-v1'/name/'measurement.json') for name in ['before-1','before-2','after-1','after-2','warm']}
    for name,data in measurements.items():
        assert data['equality']['status']=='passed' and data['equality']['tables']==70
        write_json(REPORT/(name+'.json'),data)
    before=[measurements[n] for n in ['before-1','before-2']];after=[measurements[n] for n in ['after-1','after-2']]
    before_time=statistics.median(r['pipeline_seconds'] for r in before)
    after_time=statistics.median(r['pipeline_seconds'] for r in after)
    before_memory=statistics.median(r['memory']['peak_working_set_bytes'] for r in before)
    after_memory=statistics.median(r['memory']['peak_working_set_bytes'] for r in after)
    warm=measurements['warm']
    assert sum(r['reused'] for r in warm['roles'])==14
    stages={}
    for line in (ROOT/'artifacts/optimization-v1/after-2/events/events.jsonl').read_text(encoding='utf-8').splitlines():
        import json
        event=json.loads(line)
        if event['phase']=='completed':stages[event['stage']]=stages.get(event['stage'],0)+event['elapsed_seconds']
    summary={'observed_at':datetime.now(timezone.utc).isoformat(),
        'before_seconds':before_time,'after_seconds':after_time,'before_peak_bytes':before_memory,'after_peak_bytes':after_memory,
        'time_reduction':1-after_time/before_time,'memory_reduction':1-after_memory/before_memory,'exact_tables':1,
        'warm_seconds':warm['pipeline_seconds'],'warm_hits':14,'warm_computations':0,
        'cold_computations':14,'cache_publication':read_json(REPORT/'cache_seed.json'),
        'warm_pipeline_reduction':1-warm['pipeline_seconds']/measurements['after-2']['pipeline_seconds'],
        'after2_stages_seconds':stages,'preparation_peak':measurements['after-2']['preparation_memory'],
        'table_equality_checks':350,'rows_per_run':2945813,
        'scope':'Same host, sequential fresh processes, uncontrolled OS file cache. Repeated historical cases, not new alpha or independent observations.',
        'limitations':['Two repeats per version are descriptive, not a significance test.',
                      'Process peak includes preparation and allocator retention. Releasing Python references did not lower the OS peak.',
                      'Warm cache publication is measured separately; copied evidence and complete audit remain in warm timing.',
                      'Replay includes engine and adapter audit; reuse audit is separately timed. No claim of independent kernel-only speedup.'],
        'evidence_refs':[{'path':str((REPORT/(name+'.json')).relative_to(ROOT)).replace('\\','/'),'sha256':file_hash(REPORT/(name+'.json'))} for name in measurements]}
    write_json(REPORT/'performance.json',summary)
    journal=LearningJournal(REPORT/'learning',evidence_root=ROOT)
    journal.append('evaluate',{'claim_id':'OPT-P01','evidence_refs':[{'path':'reports/optimization-v1/performance.json','sha256':file_hash(REPORT/'performance.json')}],
        'bindings':{key:{'evidence':0,'path':key} for key in ['time_reduction','memory_reduction','exact_tables']}})
    journal.append('register',{'claim_id':'OPT-P02','supersedes':'OPT-P01','revision_reason':'Time prediction supported but peak-memory prediction refuted; profile allocator/quote object lifetime before further changes.',
        'prediction':'A bounded quote representation and measured allocator lifetime can reduce process peak by 15 percent without losing more than 5 percent of optimized pipeline speed.',
        'falsifier':'Peak falls less than 15 percent, optimized time rises more than 5 percent, or a table value changes.',
        'scope':'Future engineering experiment; not implemented or measured in 0.4.0.',
        'dependencies':['Profile live objects separately from allocator/Arrow retained bytes','Freeze OPT-P01 after-2 as baseline','Two fresh processes per variant'],
        'criteria':[{'metric':'peak_reduction','operator':'>=','threshold':.15},{'metric':'time_ratio','operator':'<=','threshold':1.05},{'metric':'exact_tables','operator':'==','threshold':1}],
        'evidence_refs':[{'path':'reports/optimization-v1/performance.json','sha256':file_hash(REPORT/'performance.json')}]})
    contract=ROOT/'reports/fsta-round02/next-contracts.md'
    journal.append('register',{'claim_id':'FSTA06-CAPACITY-P01',
        'prediction':'Residual-risk information retains at least 1pp CAGR and 0.1 Sharpe advantage at equal ex-ante risk with executable 100m CNY Base and 2 percent ADV limits.',
        'falsifier':'Required source/execution qualification fails, return or Sharpe threshold fails, risk worsens, or cost/delay/negative controls fail.',
        'scope':'Pending scientific claim inherited from the published next contract. No new alpha experiment or prospective window has been run.',
        'dependencies':['Executable raw-share Base including lots, T+1, distributions and taxes','Point-in-time source adjudication',
                        'Prerecorded future data interval before first observation','Fixed equal ex-ante risk budget','50bps, T+2, reverse and capacity controls'],
        'criteria':[{'metric':'cagr_uplift','operator':'>=','threshold':.01},{'metric':'sharpe_uplift','operator':'>=','threshold':.1},
                    {'metric':'volatility_increment','operator':'<=','threshold':0},{'metric':'drawdown_increment','operator':'<=','threshold':0},
                    {'metric':'execution_and_controls_qualified','operator':'==','threshold':1}],
        'evidence_refs':[{'path':'reports/fsta-round02/next-contracts.md','sha256':file_hash(contract)}]})
    write_json(REPORT/'learning_status.json',journal.status())
    print({key:summary[key] for key in ['time_reduction','memory_reduction','warm_seconds','warm_hits']},flush=True)


if __name__=='__main__':main()
