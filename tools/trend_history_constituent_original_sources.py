"""Recover the registered I34-I36 intermediate feature evidence, without NAV."""
from pathlib import Path
import argparse
import importlib
import shutil
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_constituent_prefix import MODULES
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
WANTED = {
    'I34': ['pledge_contract_snapshot', 'pledge_stock_feature_panel', 'pledge_etf_feature_panel', 'pledge_detail_source_audit'],
    'I35': ['cyq_stock_feature_panel', 'cyq_etf_raw_feature_panel', 'cyq_feature_coverage', 'cyq_source_audit'],
    'I36': ['organizational_manager_snapshots', 'organizational_reward_snapshots', 'organizational_stock_feature_panel',
            'organizational_etf_raw_feature_panel', 'organizational_feature_coverage', 'organizational_capital_source_audit'],
}


def main(out):
    require(not out.exists(), 'original constituent source recovery already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    store, families, started = CentralStore(), {}, time.perf_counter()
    for family, wanted in WANTED.items():
        native = importlib.import_module('scripts.research.trend_following.' + MODULES[family])
        run = native._contract().RUN_ID
        with store.connection() as connection, connection.cursor() as cursor:
            cursor.execute('SELECT logical_name FROM research_artifact_document WHERE run_id=%s ORDER BY logical_name', (run,))
            names = [r[0] for r in cursor.fetchall()]
        folder = out / family
        folder.mkdir()
        write_json(folder / 'registered-logical-names.json', dict(run_id=run, logical_names=names))
        records = {}
        for name in wanted:
            options = ['artifact_paths/' + name, name + '.json', 'artifact_paths/' + name + '.json']
            found = next((candidate for candidate in options if candidate in names), None)
            if found is None:
                records[name] = dict(status='not_found_in_this_registered_document_inventory', searched_logical_names=options)
                continue
            original = store.legacy_document(run, found)
            if 'body' in original:
                target = folder / (name + '.json')
                write_json(target, original['body'])
            else:
                source = verify_ref(original, ROOT)
                target = folder / (name + ('.json' if name.endswith('audit') else '.csv'))
                shutil.copyfile(source, target)
                require(ref(target)['sha256'] == original['sha256'], 'original feature evidence copy differs')
            records[name] = dict(status='recovered', original_ref=original, copied_ref=ref(target), bytes=target.stat().st_size)
            print(dict(family=family, source=name, bytes=target.stat().st_size), flush=True)
        families[family] = dict(run_id=run, records=records, code_ref=ref(native.__file__), inventory_ref=ref(folder / 'registered-logical-names.json'))
        write_json(out / 'sources.json', dict(status='registered_original_feature_evidence_recovered_with_explicit_missing_members',
            families=families, code_ref=ref(out / Path(__file__).name), candidate_returns_computed=0, provider_calls=0, market_source_queries=0,
            seconds=time.perf_counter() - started,
            boundary='Exact NAS/central registered evidence. Missing logical members remain unknown; this is not an exhaustive backup search. Recovery does not confer recent source coverage or formula/account qualification.'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
