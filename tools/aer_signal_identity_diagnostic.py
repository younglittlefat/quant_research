"""Compare official signal records to the frozen historical target identity."""
from pathlib import Path
import json
import shutil
import subprocess
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-continuous-v1'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    trial_id = 'AER-BASE-IDENTITY-04'
    trial = ledger.status()['state']['trials'][trial_id]
    assert trial['diagnostic_code_ref']['sha256'] == file_hash(Path(__file__))
    token = ledger.claim(trial_id,owner='primary-agent',lease_seconds=600)['token']
    started = time.perf_counter()
    output = OUT/trial_id
    output.mkdir(exist_ok=False)
    central = CentralStore()
    try:
        with central.connection() as con, con.cursor() as cur:
            cur.execute('SELECT run_id,as_of_date,result_json FROM daily_signal_run WHERE strategy_id=%s ORDER BY as_of_date,created_at',('adaptive_etf_rotation_top1',))
            rows = cur.fetchall()
        observed = []
        for run,date,raw in rows:
            doc = json.loads(raw)
            result = doc['result']; meta = result['metadata']
            positions = result['target_portfolio']['target_positions']
            observed.append({'run_id':run,'as_of_date':date,
                'target_weights':{code:value['target_weight'] for code,value in positions.items()},
                'metadata':{k:meta.get(k) for k in ['contract_id','decision_trade_date','latest_decision_basis_date',
                    'model_score','model_score_date','model_score_threshold','source_model','source_reference_candidate','synthetic_execution_dates']},
                'audit_summary':doc.get('audit_summary'),
                'source_result_sha256':__import__('hashlib').sha256(raw.encode('utf-8')).hexdigest()})
        write_json(output/'official_signal_projection.json',observed)
        targets = pd.read_parquet(ROOT/'artifacts/snapshots-v3/etf/base_targets.parquet').set_index('trade_date')
        targets.index = pd.to_datetime(targets.index)
        comparisons = []
        for row in observed:
            day = pd.Timestamp(row['as_of_date'])
            if day not in targets.index: continue
            a = targets.loc[day]; b = pd.Series(row['target_weights'],dtype=float).reindex(a.index,fill_value=0.)
            missing = sum(v for c,v in row['target_weights'].items() if c not in a.index)
            comparisons.append({'as_of_date':row['as_of_date'],'run_id':row['run_id'],
                'same_formation_l1_difference':float((a-b).abs().sum()+missing),
                'archived_targets':{c:float(v) for c,v in a.items() if v>0},'official_targets':row['target_weights'],
                'note':'same as-of comparison; decision_trade_date retained separately'})
        write_json(output/'target_comparison.json',comparisons)
        capture = read_json(OUT/'deployment-capture/decision.json')
        matching = [r for r in observed if r['as_of_date']=='2026-07-16']
        score = {'recomputed_current_source':capture['metadata']['model_score'],
            'recorded':[r['metadata']['model_score'] for r in matching],
            'interpretation':'Current-code/current-vintage recomputation differs; source-vintage and code contributions unresolved, not a causal attribution.'}
        legacy = Path('D:/git/backtesting')
        lineage_paths = ['scripts/research/adaptive_etf_rotation/adaptive_etf_rotation_ten_base_rebuild.py',
            'scripts/research/adaptive_etf_rotation/adaptive_etf_rotation_ten_base_repair.py',
            'scripts/research/adaptive_etf_rotation/attribution/adaptive_etf_rotation_iter31_execution_cluster_funding_hedge_meta_batch_core.py']
        lineage = []
        for relative in lineage_paths:
            dest = output/'code'/relative
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(legacy/relative,dest)
            lineage.append({'path':relative,'sha256':file_hash(dest)})
        source = Path('D:/bt_shared_data/agent_reviews/aer-ten-bond/preflight190/base_repair/rebuild_full_v2')
        for name in ['source_snapshot.json','comparison.json']:
            if (source/name).exists(): shutil.copyfile(source/name,output/name)
        result = {'status':'blocked_exact_deployment_base','official_records':len(observed),
            'official_dates':len({r['as_of_date'] for r in observed}),
            'record_start':min(r['as_of_date'] for r in observed),'record_end':max(r['as_of_date'] for r in observed),
            'overlap_rows':len(comparisons),'differing_overlap_rows':sum(r['same_formation_l1_difference']>1e-9 for r in comparisons),
            'score_comparison':score,'lineage':lineage,
            'formula_difference':'Archived target ancestor uses iter31 static .35/.25/.25/.15 proxy; configured daily function fits a ridge model with 15 external/endogenous features. Same threshold string does not establish strategy identity.',
            'candidate_returns_computed':False,'production_changed':False,
            'resume_condition':'Recover or reconstruct exact daily Base with dated code/config/input/model states and complete causal labels; validate signal/ledger equality. Keep proxy as historical control. Historical first-vintage gaps cannot be filled by current provider revisions.'}
        write_json(output/'result.json',result)
        bundle = central.freeze_tree(output)
        reflection = {'observed':f"{result['differing_overlap_rows']}/{len(comparisons)} overlapping official records differ from archived proxy targets; current model score differs from recorded score.",
            'explanation':result['formula_difference'],
            'next_action':result['resume_condition'],
            'memory_application':'Restrict existing deployment-relative claims to the actual archived proxy comparator, preserving old original judgments and returns.'}
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,
                'storage_bytes':sum(p.stat().st_size for p in output.rglob('*') if p.is_file())},reflection=reflection)
        print({k:result[k] for k in ['status','official_dates','overlap_rows','differing_overlap_rows','score_comparison']})
    except Exception as exc:
        ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()
