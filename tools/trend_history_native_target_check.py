"""Compare prepared intentions with NAS-registered original account targets."""
from pathlib import Path
import argparse
import json

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.core.experiment import canonical_hash
from quant_research.runner import frame_identity
from trend_early_definitions import file_ref


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--extension',required=True)
    parser.add_argument('--legacy-root',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    output=Path(args.out);assert not output.exists()
    legacy=Path(args.legacy_root).resolve();store=CentralStore()
    extension=read_json(args.extension);checks=[];sources={}
    def registered(relative):
        local=legacy/relative
        reference=file_ref(local)
        source='quant-research:'+relative
        versions=store.source_versions(source)
        match=[v for v in versions if v['sha256']==reference['sha256']]
        assert len(match)==1, f'Local file is not a registered source version: {relative}'
        archived=store.resolve(reference['sha256'])
        sources[relative]=dict(source=source,local_ref=reference,archive_ref=match[0])
        return archived
    role_map=dict(candidate='candidate',no_confirmation='control',inverse_confirmation='reverse')
    for record in extension['records']:
        name=record['definition_id'];role=role_map[record['role']]
        result=read_json(registered(f'artifacts/runs/initial-v2/trend_following/items/{name}/result.json'))
        assert result['accounts']['candidate']['account_id']==record['original_decision']['account_id']
        aid=result['accounts'][role]['account_id']
        manifest=read_json(registered(f'artifacts/runs/initial-v2/_accounts/accounts/{aid}/manifest.json'))
        assert canonical_hash(manifest['identity'])==aid
        assert manifest['identity']['sources']['etf']==extension['snapshot_identity']
        old_path=store.resolve(manifest['tables']['frozen_targets']['sha256'])
        prior=pd.read_parquet(old_path).set_index('formation_date')
        prior.index.name=None
        assert frame_identity(prior)==manifest['identity']['targets']
        assert file_ref(record['targets_ref']['path'])==record['targets_ref']
        extended=pd.read_parquet(record['targets_ref']['path']).set_index('formation_date')
        extended.index.name=None
        expanded=extended.reindex(extended.index.union(prior.index)).sort_index().ffill().loc[prior.index]
        pd.testing.assert_frame_equal(expanded,prior,check_exact=True,check_freq=False)
        checks.append(dict(definition_id=name,role=record['role'],account_id=aid,original_target_sha256=manifest['tables']['frozen_targets']['sha256'],
            full_historical_daily_target_rows=len(prior),compared_cells=prior.size,max_difference=0.))
    write_json(output,dict(status='passed',extension_ref=file_ref(args.extension),tool_ref=file_ref(__file__),
        checks=checks,registered_sources=sources,candidate_returns_computed=0,
        boundary='Every historical daily target cell is compared with original NAS-registered accounts. This verifies intention recovery and the relevant source identity; new capital/execution and missing source cohorts remain unadmitted.'))
    print(json.dumps(dict(status='passed',paths=len(checks),compared_cells=sum(r['compared_cells'] for r in checks),max_difference=0.,candidate_returns_computed=0)))


if __name__=='__main__':
    main()
