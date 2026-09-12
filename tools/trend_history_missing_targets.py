"""Recover three missing original intention grids; never simulate their NAVs."""
from pathlib import Path
import argparse
import json
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref,read_reference


def main():
    from scripts.research.trend_following import trend_iter03_cleanroom_base_candidate_replay as engine
    parser=argparse.ArgumentParser()
    parser.add_argument('--inputs',required=True)
    parser.add_argument('--fingerprint',required=True)
    parser.add_argument('--policy-manifest',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args();started=time.perf_counter()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    original=json.loads(Path(args.fingerprint).read_text(encoding='utf-8'))['body']
    inputs_ref=file_ref(args.inputs);inputs=pd.read_pickle(args.inputs)
    fingerprints=inputs['input_fingerprint']
    checks={k:fingerprints[k]==original[k] for k in ['symbols','calendar_hash','family_mix_hash',
        'component_state_hashes','base_score_hash','cleanroom_contract_hash','formula_version']}
    assert all(checks.values())
    assert engine.frame_hash(inputs['base_score'])==original['base_score_hash']
    assert {k:engine.frame_hash(v) for k,v in inputs['component_states'].items()}==original['component_state_hashes']
    assert engine.frame_hash(inputs['price_panel'],['trade_date','ts_code','open','close','adj_close'])==fingerprints['price_panel_hash']
    print('Reconstructing original graph intentions',flush=True)
    graph,graph_audit=engine.build_graph_weights(inputs)
    manifest=json.loads(Path(args.policy_manifest).read_text(encoding='utf-8'))
    parent=next(r for r in manifest['records'] if r['definition_id']=='I03-C03-frozen-reference')
    assert file_ref(parent['targets_ref']['path'])['sha256']==parent['targets_ref']['sha256']
    prior=pd.read_parquet(parent['targets_ref']['path']).set_index('formation_date')
    actual=graph['I03-C03'].reindex(columns=prior.columns)
    assert actual.index.equals(prior.index)
    difference=float(np.max(np.abs(actual.to_numpy()-prior.to_numpy())))
    assert difference<=1e-12, f'Recovered graph parent differs: {difference}'
    print(f'Original C03 target maximum difference {difference:.3g}; reconstructing BOCPD intentions',flush=True)
    bocpd,bocpd_audit=engine.build_bocpd_weights(inputs)
    assert file_ref(args.inputs)==inputs_ref
    records=[]
    for name,frame in {**bocpd,**graph}.items():
        path=root/(name+'.parquet')
        frame.rename_axis('formation_date').reset_index().to_parquet(path,index=False)
        records.append(dict(definition_id=name,targets_ref=file_ref(path),
            selected_missing=name in ['I03-B01','I03-B03','I03-C02']))
    graph_audit.to_parquet(root/'graph_diagnostics.parquet',index=False)
    bocpd_audit.to_parquet(root/'bocpd_diagnostics.parquet',index=False)
    report=dict(status='prepared_not_admitted',input_ref=inputs_ref,
        original_fingerprint_ref=file_ref(args.fingerprint),embedded_fingerprint=fingerprints,
        original_fingerprint=original,matching_source_fields=checks,records=records,
        parent_target_ref=parent['targets_ref'],c03_max_target_difference=difference,
        old_full_price_panel_hash_matches=fingerprints['price_panel_hash']==original['price_panel_hash'],
        code_refs=[file_ref(__file__),file_ref(engine.__file__)],candidate_returns_computed=0,
        source_boundary='Recovered later input cache matches original calendar, family states and scores. Full price-panel hash differs; original unavailable CSV hash remains missing. C03 graph intentions agree to the reported numerical precision. Explicit new source admission is required.',
        information_boundary='Original next-open availability mask and first-252-formation full-history entropy calibration are retained; neither is certified point-in-time. Recent extension must freeze the original entropy thresholds and cannot recompute them from an expanded future window.',
        seconds=time.perf_counter()-started)
    (root/'recovery.json').write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k in ['status','c03_max_target_difference','old_full_price_panel_hash_matches','candidate_returns_computed','seconds']},indent=2))


if __name__=='__main__':
    main()
