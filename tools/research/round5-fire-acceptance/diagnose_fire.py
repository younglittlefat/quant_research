"""Read-only FIRE acceptance diagnostics; never computes new returns or mutates a lane."""
import argparse
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.market_inputs import load_fire_market
from quant_research.adapters.storage import Snapshot, ResearchTiming, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.admission import DecisionClock, allocation_feasibility
from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import EvidenceError
from quant_research.core.source_audit import cash_sources
from quant_research.core.knowledge import search_memory
from quant_research.lanes.adapters import Context, StockResearch

LANE = 'bank_fire_cashflow'
RUN = 'round5-fire-acceptance'
ARCHIVE_SHA = '1f3c2b048da96d4996f71c45b556ca84ca37421b00eb09f151b4ca8490204362'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def captured(fn):
    try:
        value = fn()
        return {'status': 'passed', 'result': value}
    except Exception as exc:
        return {'status': 'blocked', 'exception': type(exc).__name__, 'reason': str(exc),
                'layer': getattr(exc, 'layer', None), 'context': getattr(exc, 'context', {})}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--workspace', required=True)
    p.add_argument('--snapshot-root', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    workspace, snapshot_root, output = map(lambda x: Path(x).resolve(),
        (args.workspace, args.snapshot_root, args.output))
    if output.exists():
        raise ValueError('Use a new evidence directory; preserve prior diagnostic bytes')
    output.mkdir(parents=True)
    timer = ResearchTiming(output/'timing.jsonl', run_id=RUN+'-preinit', lane=LANE)
    timer.start_task()
    store = CentralStore()
    with timer.stage('entry_and_history'):
        entry = {}
        for action in ('handoff', 'task', 'preflight', 'task-progress'):
            command = [sys.executable, '-B', '-m', 'quant_research.cli', 'research', action, '--lane', LANE]
            if action == 'handoff': command += ['--compact']
            if action == 'task': command += ['--goal', 'Round5 FIRE independent acceptance; at least five complete distinct candidates and all economic reviews']
            result = subprocess.run(command, cwd=workspace, capture_output=True, text=True, encoding='utf-8')
            entry[action] = {'returncode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
        write_json(output/'entry-failures.json', entry)
        for term in ('Base', '511260', '国债'):
            result = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
                '--lane', LANE, '--query', term, '--limit', '8'], cwd=workspace, capture_output=True, text=True, encoding='utf-8')
            if result.returncode: raise RuntimeError(result.stderr)
            write_json(output/('history-'+term+'.json'), json.loads(result.stdout))
        memory, revision = store.get('memory', 'published')
        decisions = search_memory(memory, query='', lane=LANE, limit=100)
        write_json(output/'published-history.json', {'memory_revision': revision, 'decisions': decisions})
        spec = importlib.util.spec_from_file_location('onboarding_contracts', workspace/'tools/research/round5-onboarding/contracts.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        documents = []
        for i, (run, logical, digest) in enumerate(module.CENTRAL_DOCUMENTS[LANE], 1):
            record = store.legacy_document(run, logical)
            assert record['sha256'] == digest
            dest = output/'history'/f'{i:02}-{Path(logical).name}.json'
            if record.get('path'):
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(Path(record['path']).read_bytes()); assert file_hash(dest) == digest
            else: write_json(dest, {'source_sha256': digest, 'body': record['body']})
            documents.append({'run_id': run, 'logical_name': logical, 'source_sha256': digest, 'readback_ref': ref(dest)})
        write_json(output/'central-originals.json', documents)
    with timer.stage('actual_provider_and_source_inspection'):
        with Snapshot.reuse_scope():
            fire = Snapshot(snapshot_root/'fire')
            market = load_fire_market(fire)
            raw_targets = fire.table('base_targets.parquet')
            targets = raw_targets.rename(columns={'formation': 'formation_date'}).copy()
            targets['formation_date'] = pd.to_datetime(targets.formation_date)
            stocks = Snapshot(snapshot_root/'stocks')
            features = stocks.table('formation_features')
            quotes = stocks.table('quotes')
            source = {'fire_manifest_ref': ref(fire.root/'manifest.json'), 'fire_identity': fire.identity,
                'fire_files': {k: ref(fire.root/v['file']) for k,v in fire.manifest['entries'].items()},
                'calendar': {'first': str(market.calendar.min()), 'last': str(market.calendar.max()), 'sessions': len(market.calendar)},
                'instrument_count': len(market.codes), 'target_table_key': 'base_targets.parquet',
                'base_targets': {'rows': len(targets), 'first': str(targets.formation_date.min()),
                    'last': str(targets.formation_date.max()), 'codes': sorted(targets.ts_code.unique().tolist())},
                'stock_manifest_ref': ref(stocks.root/'manifest.json'),
                'stock_quotes': {'first': str(quotes.trade_date.min()), 'last': str(quotes.trade_date.max()), 'rows':len(quotes)},
                'stock_features': {'first': str(features.formation_date.min()), 'last': str(features.formation_date.max()), 'rows':len(features)},
                'action_issues': market.action_issues, 'source_vintage': fire.manifest.get('limitations'),
                'returns_computed': False}
            write_json(output/'source-coverage.json', source)
            write_json(output/'current-stock-adapter.json', captured(lambda: StockResearch(LANE, Context(snapshot_root, initial_cash=50000))))
            write_json(output/'onboarding-key-failure.json', captured(lambda: fire.table('base_targets')))
            proxy = object.__new__(StockResearch)
            proxy.lane=LANE; proxy.is_fire=True; proxy.initial_cash=50000.; proxy.market=market
            proxy.clock=DecisionClock()
            checks=[]
            for cohort_start in ('2019-01-02','2022-01-04'):
                scoped=targets[targets.formation_date.between(cohort_start,'2025-12-31')].copy()
                details={'decisions': pd.DatetimeIndex(sorted(scoped.formation_date.unique()))}
                actual = captured(lambda: proxy.preflight(scoped,details))
                first_day = scoped.formation_date.min()
                first = scoped[scoped.formation_date.eq(first_day)].set_index('ts_code').target_weight
                marks = {c: market.quote(first_day,c)['close'] for c in first.index}
                allocations = allocation_feasibility(first,marks,initial_cash=50000.,reserve_fraction=.08)
                checks.append({'cohort_start':cohort_start,'first_formation':str(first_day),
                    'engine':'StockResearch.preflight on exact native FIRE market and frozen Base targets',
                    'actual_preflight':actual,'all_allocations':allocations,
                    'initial_cash':50000,'required_instruments':['511010.SH','511260.SH'],
                    'reserve_fraction':.08,'lot_size':100,'returns_computed':False})
            write_json(output/'base-preflight.json',checks)
    with timer.stage('historical_account_readback_and_current_audit'):
        archive = store.resolve(ARCHIVE_SHA)
        account_checks=[]
        with zipfile.ZipFile(archive) as z:
            for account in ('fire_base_study_investment','fire_base_study_withdrawal','fire_base_full_investment','fire_base_full_withdrawal'):
                prefix='artifacts/verification/native_parity/accounts/'+account+'/'
                manifest=json.loads(z.read(prefix+'manifest.json'))
                dest=output/'legacy-accounts'/account; dest.mkdir(parents=True)
                (dest/'manifest.json').write_bytes(z.read(prefix+'manifest.json'))
                tables={}; checked=[]
                for name,entry in manifest['tables'].items():
                    path=dest/entry['file'];path.write_bytes(z.read(prefix+entry['file']))
                    assert file_hash(path)==entry['sha256']
                    tables[name]=pd.read_parquet(path)
                    checked.append({'table':name,'rows':len(tables[name]),'ref':ref(path)})
                economic_audit=captured(lambda: audit_cash_account(tables,initial_cash=50000.))
                source_audit=captured(lambda: cash_sources(tables,market))
                sleeve_audit=captured(lambda: proxy.audit(tables,targets,1.))
                positions=tables['positions']; orders=tables['orders']
                sleeves={}
                for code in ['511010.SH','511260.SH']:
                    held=positions[positions.ts_code.eq(code)]
                    submitted=orders[orders.ts_code.eq(code)]
                    sleeves[code]={'positive_position_rows':int(held.position_after.gt(0).sum()),
                        'maximum_position':float(held.position_after.max()) if len(held) else 0.,
                        'filled_orders':int(submitted.fill_quantity.ne(0).sum()),
                        'order_rows':len(submitted), 'first_orders':submitted.head(3).to_dict('records')}
                row={'account':account,'manifest_ref':ref(dest/'manifest.json'),'manifest_audit':manifest['audit'],
                    'tables':checked,'current_cash_account_audit':economic_audit,'current_source_audit':source_audit,
                    'current_required_sleeve_audit':sleeve_audit,'sleeves':sleeves,
                    'role':'inherited historical Base evidence; not a new candidate/account replay'}
                account_checks.append(row)
        write_json(output/'historical-account-audits.json',{'archive_sha256':ARCHIVE_SHA,'accounts':account_checks})
    ledger=MySQLResearchLedger(LANE,workspace=workspace)
    final=captured(lambda: ledger.handoff(compact=True))
    with store.connection() as con, con.cursor() as cursor:
        cursor.execute('SELECT COUNT(*) FROM qr_event WHERE stream_key=%s',(ledger.stream_key,))
        final['lane_stream_key']=ledger.stream_key
        final['event_count_for_lane_stream']=cursor.fetchone()[0]
    final['central_lane_mutations']=0
    final['note']='No initialized lane state; lease and pending trial cannot exist in an absent event state. No local authority fallback was created.'
    write_json(output/'central-final.json',final)
    summary={'run_id':RUN,'lane':LANE,'observed_at_utc':datetime.now(timezone.utc).isoformat(),
        'workspace':str(workspace),'source_root':str(workspace/'src'),'lane_mutations':0,'account_replays':0,
        'new_candidates':0,'N':0,'M':0,'R':0,'review_coverage':None,'required_candidates':5,
        'task_created':False,'research_status':'incomplete_common_base_execution_blocked',
        'prior_unmeasured_preparation':'unknown; formal research task rejected before timer creation',
        'observational_timer':'only this diagnostic process; not a replacement research session',
        'published_decisions':len(decisions),'hard_blocker':'required Base sleeves not implementable at frozen 50000 CNY capital',
        'bridge_issues':['StockResearch loads unrelated broad stock actions before native FIRE Base',
            'onboarding provider requests nonexistent base_targets instead of base_targets.parquet',
            'generic StockResearch hard-coded 2022 start differs from frozen Base 2019 cohort',
            'Base requires original daily drift semantics and prior-formation carry from DeployedBasePolicy'],
        'evidence_refs':[ref(output/n) for n in ('entry-failures.json','base-preflight.json','source-coverage.json',
            'historical-account-audits.json','central-originals.json','central-final.json')]}
    write_json(output/'summary.json',summary)
    timer.finish_task(status='blocked')
    print(json.dumps({k:summary[k] for k in ('run_id','research_status','N','M','R','account_replays','task_created')},ensure_ascii=False))


if __name__ == '__main__': main()
