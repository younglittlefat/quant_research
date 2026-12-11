"""Publish this bounded engineering evidence through existing NAS/MySQL APIs."""
from pathlib import Path
from datetime import datetime, timezone
import shutil, sys
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import flow_identity

def main(label):
    root=Path.cwd().resolve();art=root/'artifacts/round6-onboarding';report=root/'reports/round6-onboarding'
    payload=art/('publication-'+label);assert not payload.exists()
    sources=[p for p in art.rglob('*') if p.is_file() and
             not any(part.startswith(('publication-','readback-')) for part in p.relative_to(art).parts)]
    sources += [p for p in report.rglob('*') if p.is_file()]
    sources += list((root/'tools/research/round6-onboarding').glob('*.py'))
    sources += [root/'tools/research/round5-onboarding'/name for name in ('prepare.py','fsta_contract.py')]
    sources += [root/'tests/test_round6_onboarding.py']
    if label == 'public-qa':
        sources += [root/'src/quant_research'/name for name in flow_identity()]
        sources += [root/'src/quant_research'/name for name in (
            'adapters/storage_cli.py', 'markets/trading_units.py', 'lanes/fire_reference.py',
            'lanes/capital.py', 'data/fire_backtest.json')]
        sources += [root/'tests'/name for name in (
            'test_round6_independent_qa.py', 'test_round6_output.py', 'test_continuity.py',
            'test_round_delivery.py', 'test_round_delivery_aer.py', 'test_round_delivery_retry.py',
            'test_aer_development_gate.py', 'test_campaign_delivery.py',
            'test_round6_emn_units.py', 'test_fire_reference.py')]
    mapping=[]
    for source in sorted(set(sources)):
        name=source.relative_to(root);target=payload/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target);mapping.append({'original_path':str(source),'member':name.as_posix(),'sha256':file_hash(source)})
    original=Path('D:/bt_shared_data/research_artifacts/adaptive_etf_rotation/20260616_adaptive_etf_rotation_iter57_research_retrospective/mechanism_cards.csv')
    target=payload/'recovery-source/I57-LF.csv';target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(original,target)
    mapping.append({'original_path':str(original),'member':'recovery-source/I57-LF.csv','sha256':file_hash(original)})
    write_json(payload/'path-map.json',mapping)
    store=CentralStore();bundle=store.freeze_tree(payload)
    restored=store.restore_tree(bundle['sha256'],art/('readback-'+label))
    body={'scope':'engineering evidence; no lane economic mutation','observed_at_utc':datetime.now(timezone.utc).isoformat(),
          'run_id':'round6-onboarding','bundle':bundle,'readback':restored,'files':len(mapping),
          'documents':[{'path':row['original_path'],'sha256':row['sha256'],'run_id':'round6-onboarding','status':'historical'}
                       for row in mapping if row['member'].endswith('.md')]}
    key='round6-onboarding/'+label
    revision=store.put('operational_review',key,body)
    assert store.get('operational_review',key)==(body,revision)
    receipt=report/'receipts'/(label+'.json')
    write_json(receipt,{'record_key':key,'publication_revision':revision,**body})
    obj=store.stage_object(receipt);store.register_objects([obj]);assert file_hash(store.resolve(obj['sha256']))==obj['sha256']
    print({'record_key':key,'revision':revision,'bundle_sha256':bundle['sha256'],'receipt_sha256':obj['sha256'],'files':len(mapping)})

if __name__=='__main__':main(sys.argv[1])
