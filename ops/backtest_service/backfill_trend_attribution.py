"""Derive trend attribution from frozen historical books, without account replay.

The inventory and regime registry are inputs, not amended results. Output is a
separate NAS index and two JSONL streams, with every original book and signature
reference retained. A limited run is diagnostic and cannot claim full coverage.
"""

import argparse
from collections import Counter, OrderedDict
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import time
import uuid

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.trend_attribution import (
    AttributionUnavailable, LABEL_COLUMNS, POLICY, REQUIRED_BOOK, registry_view, summarize, unavailable,
)


INVENTORY_SCHEMA = 'trend_attribution_data_inventory_v1'
REGISTRY_SCHEMA = 'trend_regime_registry_v1'
DERIVED_SCHEMA = 'trend_historical_attribution_v1'
MAX_BUNDLES = 16
MAX_VIEWS = 24
MAX_ACCOUNT_KEYS = 10000


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def frozen_json(path, expected_sha, store):
    raw = Path(path).read_bytes()
    check(sha256(raw).hexdigest() == expected_sha, 'frozen input bytes changed')
    check(store.resolve(expected_sha).read_bytes() == raw, 'frozen input absent from central CAS')
    return json.loads(raw)


def load_registry(path, expected_sha, store):
    manifest = frozen_json(path, expected_sha, store)
    check(manifest.get('schema') == REGISTRY_SCHEMA and manifest.get('policy') == POLICY and
          manifest.get('hash') == canonical_hash({k: v for k, v in manifest.items() if k != 'hash'}) and
          manifest.get('labels_ref', {}).get('sha256') and manifest.get('coverage', {}).get('by_symbol'),
          'frozen trend registry contract differs')
    ref = manifest['labels_ref']
    labels_path = store.resolve(ref['sha256'])
    check(labels_path.stat().st_size == ref['bytes'], 'frozen trend labels size differs')
    labels = pd.read_parquet(labels_path)
    check(set(LABEL_COLUMNS) <= set(labels) and
          str(pd.to_datetime(labels.trade_date).max().date()) == manifest['as_of'] and
          set(labels.ts_code) == set(manifest['coverage']['by_symbol']),
          'frozen trend labels coverage differs')
    observed = {str(symbol): {'start': str(group.trade_date.min().date()),
                              'end': str(group.trade_date.max().date())}
                for symbol, group in labels.assign(trade_date=pd.to_datetime(labels.trade_date)).groupby('ts_code')}
    check(observed == manifest['coverage']['by_symbol'], 'frozen trend per-symbol coverage differs')
    return manifest, labels


def load_inventory(path, expected_sha, store):
    inventory = frozen_json(path, expected_sha, store)
    check(inventory.get('schema') == INVENTORY_SCHEMA and not inventory.get('projection_errors') and
          isinstance(inventory.get('strategies'), list), 'historical trend inventory differs')
    comparisons = [cohort for strategy in inventory['strategies'] for cohort in strategy['cohorts']]
    counts = inventory['counts']
    check(len(inventory['strategies']) == counts['quant_research_definitions'] and
          len(comparisons) == counts['current_comparison_rows'] and
          sum(len(row['account_refs']['base_control_normal']) for row in comparisons) ==
          counts['base_control_normal_account_refs'] and
          len(inventory['qa_fixture_comparisons']) == counts['qa_fixture_candidate_accounts'] and
          len(inventory['missing_candidate_account_comparisons']) == counts['no_candidate_account'],
          'historical trend inventory counts differ')
    fixtures = set(inventory['qa_fixture_comparisons'])
    market = [(strategy['candidate_id'], cohort['cohort']) for strategy in inventory['strategies']
              for cohort in strategy['cohorts']
              if cohort['comparison_id'] not in fixtures and cohort['account_refs']['candidate_normal'] is not None]
    check(len(market) == counts['market_quote_candidate_accounts'] and
          len(set(market)) == counts['historical_market_candidate_cohort_pairs'],
          'historical market account scope differs')
    return inventory


class BookReader:
    """Resolve one verified manifest and only the five attribution tables at a time."""

    def __init__(self, store, labels, registry, registry_sha):
        self.store, self.labels, self.registry = store, labels, registry
        self.registry_sha = registry_sha
        self.bundles = OrderedDict()
        self.views = OrderedDict()
        self.counters = Counter()

    def _ref_path(self, ref, *, sibling=None):
        path = Path(ref['path']) if sibling is None else sibling
        if path.is_file():
            check(file_hash(path) == ref['sha256'] and
                  ('bytes' not in ref or path.stat().st_size == ref['bytes']),
                  'original account member changed')
            return path
        path = self.store.resolve(ref['sha256'])
        check('bytes' not in ref or path.stat().st_size == ref['bytes'], 'CAS account member size differs')
        return path

    def _bundle(self, ref):
        key = ref['sha256']
        if key in self.bundles:
            self.counters['bundle_cache_hits'] += 1
            self.bundles.move_to_end(key)
            return self.bundles[key]
        self.counters['bundle_cache_misses'] += 1
        path = self.store.resolve(key)
        check(path.stat().st_size == ref['bytes'], 'signed artifact size differs')
        body = json.loads(path.read_bytes())
        check(body.get('schema') == 1 and isinstance(body.get('files'), dict),
              'signed artifact manifest differs')
        self.bundles[key] = body['files']
        if len(self.bundles) > MAX_BUNDLES:
            self.bundles.popitem(last=False)
        return body['files']

    def _member(self, row, ref):
        if row['availability'] == 'signed_artifact_ref':
            check(ref['path'].startswith('accounts/' + row['account_id'] + '/') and
                  self._bundle(row['artifact_ref']).get(ref['path'], {}).get('sha256') == ref['sha256'],
                  'signed account member differs from artifact')
            return self.store.resolve(ref['sha256'])
        check(row['availability'] in ('cas', 'original_path'), 'account availability is unsupported')
        return self._ref_path(ref)

    def _table_path(self, row, manifest_ref, table):
        name = table['file']
        check(Path(name).name == name, 'account table path escapes manifest')
        if row['availability'] == 'signed_artifact_ref':
            ref = {'path': 'accounts/' + row['account_id'] + '/' + name,
                   'sha256': table['sha256']}
            return self._member(row, ref)
        parent = Path(manifest_ref['path']).parent
        sibling = (parent / name if parent.name == row['account_id'] and parent.parent.name == 'accounts'
                   else None)
        return (self._ref_path({'path': str(sibling), 'sha256': table['sha256']}, sibling=sibling)
                if sibling is not None else self.store.resolve(table['sha256']))

    def _view(self, sessions, symbols):
        # A cash-only native book has no PnL symbols; use one covered symbol only
        # to validate its cohort clock against the frozen registry.
        if not symbols:
            starts = self.registry['coverage']['by_symbol']
            symbols = [next((name for name, interval in starts.items()
                            if interval['start'] <= str(sessions[0].date()) and
                            interval['end'] >= str(sessions[-1].date())), None)]
            if symbols == [None]:
                raise AttributionUnavailable('cash account exceeds frozen registry calendar')
        symbols = tuple(sorted(set(symbols)))
        key = (sha256(sessions.asi8.tobytes()).hexdigest(), symbols)
        if key in self.views:
            self.counters['registry_view_cache_hits'] += 1
            self.views.move_to_end(key)
            return self.views[key]
        self.counters['registry_view_cache_misses'] += 1
        view = registry_view(self.labels, sessions, symbols=symbols, as_of=self.registry['as_of'])
        self.views[key] = view
        if len(self.views) > MAX_VIEWS:
            self.views.popitem(last=False)
        return view

    def attribute(self, row):
        aid, manifest_ref = row['account_id'], row['manifest_ref']
        path = self._member(row, manifest_ref)
        manifest = json.loads(path.read_bytes())
        check(canonical_hash(manifest['identity']) == aid and
              manifest['audit'].get('status') == row['audit_status'] == 'passed',
              'original account identity or audit differs')
        tables, table_refs = {}, {}
        for name, columns in REQUIRED_BOOK.items():
            if name not in manifest['tables']:
                return unavailable('native ' + name + ' table missing'), manifest, table_refs
            ref = manifest['tables'][name]
            table_refs[name] = {'sha256': ref['sha256'], 'file': ref['file']}
            if not columns <= set(ref['columns']):
                return unavailable('native ' + name + ' fields missing'), manifest, table_refs
            table = pd.read_parquet(self._table_path(row, manifest_ref, ref), columns=sorted(columns))
            check(len(table) == ref['rows'], 'original account table row count differs')
            tables[name] = table
            self.counters['required_table_reads'] += 1
        sessions = pd.DatetimeIndex(tables['daily_account'].trade_date).normalize()
        check(len(sessions) and sessions.is_unique and sessions.is_monotonic_increasing,
              'original account calendar differs')
        symbols = sorted(set(tables['positions'].ts_code.dropna()) |
                         set(tables['fills'].ts_code.dropna()))
        try:
            regimes = self._view(sessions, symbols)
        except AttributionUnavailable as exc:
            return unavailable(exc), manifest, table_refs
        return summarize(tables, regimes), manifest, table_refs

    def verify_reference(self, row):
        # Shared books retain each comparison's own signed artifact membership
        # or original path proof, while their financial tables are read once.
        self._member(row, row['manifest_ref'])


def signed_binding(cohort, store):
    if cohort['signed_or_native'] != 'signed_service_current':
        return None
    ref = cohort['result_ref']
    path = store.resolve(ref['sha256'])
    check('bytes' not in ref or path.stat().st_size == ref['bytes'], 'signed result size differs')
    result = json.loads(path.read_bytes())
    layer = result.get('service_supersession', {})
    envelope = layer.get('signed_attestation', {})
    manifest = envelope.get('manifest', {})
    candidate = cohort['account_refs']['candidate_normal']
    artifact = candidate['artifact_ref']
    check(result.get('service_run_id') == cohort['service_run_id'] == manifest.get('run_id') and
          result.get('artifact_ref') == layer.get('artifact_ref') == manifest.get('artifact_ref') == artifact and
          isinstance(envelope.get('signature'), str) and len(envelope['signature']) == 128 and
          all(ch in '0123456789abcdef' for ch in envelope['signature']) and
          any(item.get('computation_id') == candidate['account_id'] for item in manifest.get('accounts', [])),
          'historical signed result binding differs')
    return {'service_run_id': cohort['service_run_id'], 'artifact_ref': artifact,
            'signed_wire_ref': layer.get('signed_wire_ref'),
            'attestation_sha256': canonical_hash(envelope),
            'key_id': manifest['key_id'], 'signature': envelope['signature'],
            'verification': 'original_signature_reference_only'}


def _account_key(row):
    manifest_sha = (row.get('manifest_ref') or {}).get('sha256') or row.get('manifest_sha256')
    check(manifest_sha is not None, 'historical account lacks manifest identity')
    return canonical_hash({'account_id': row['account_id'],
                           'manifest_sha256': manifest_sha})


def derive(inventory, reader, *, account_sink, comparison_sink, start=0, limit=None):
    fixtures = set(inventory['qa_fixture_comparisons'])
    blocked = set(inventory['missing_candidate_account_comparisons'])
    seen, counts = {}, Counter()
    comparisons = ((strategy, cohort) for strategy in inventory['strategies']
                   for cohort in strategy['cohorts'])
    for ordinal, (strategy, cohort) in enumerate(comparisons):
        if ordinal < start:
            continue
        if limit is not None and ordinal >= start + limit:
            break
        cid = cohort['comparison_id']
        reason = ('qa_fixture_account_not_historical_market_quote_source' if cid in fixtures else
                  'no_actual_candidate_normal_account_in_current_result' if cid in blocked else None)
        slots = [('candidate', cohort['account_refs']['candidate_normal'])]
        slots.extend(('base_control', row) for row in cohort['account_refs']['base_control_normal'])
        output_slots = []
        for kind, row in slots:
            if row is None:
                output_slots.append({'kind': kind, 'status': 'unavailable', 'reason': reason or 'account absent',
                                     'metric': None})
                counts['missing_account_refs'] += 1
                continue
            counts[kind + '_total_refs'] += 1
            key = _account_key(row)
            if reason:
                output_slots.append({'kind': kind, 'role': row['role'], 'account_key': key,
                                     'status': 'unavailable', 'reason': reason, 'metric': None})
                counts['excluded_account_refs'] += 1
                counts['fixture_' + kind + '_refs' if cid in fixtures else
                       'blocked_' + kind + '_refs'] += 1
                continue
            if key not in seen:
                check(len(seen) < MAX_ACCOUNT_KEYS, 'historical attribution account inventory exceeds bound')
                report, manifest, tables = reader.attribute(row)
                account_row = {'schema': DERIVED_SCHEMA, 'account_key': key,
                               'account_id': row['account_id'], 'manifest_ref': row['manifest_ref'],
                               'identity_sha256': canonical_hash(manifest['identity']),
                               'required_table_refs': tables,
                               'registry_sha256': reader.registry_sha, 'metric': report}
                account_sink.write(json.dumps(account_row, ensure_ascii=False, allow_nan=False) + '\n')
                seen[key] = report['status']
                counts['unique_accounts'] += 1
                counts['unique_' + report['status']] += 1
            else:
                reader.verify_reference(row)
            status = seen[key]
            output_slots.append({'kind': kind, 'role': row['role'], 'account_key': key,
                                 'status': status,
                                 'reason': None if status == 'available' else 'see account metric'})
            counts[kind + '_refs'] += 1
            counts['market_' + kind + '_refs'] += 1
        comparison_row = {'schema': DERIVED_SCHEMA, 'comparison_id': cid,
                          'candidate_id': strategy['candidate_id'], 'item_id': strategy['item_id'],
                          'cohort': cohort['cohort'], 'window': cohort['window'],
                          'signed_or_native': cohort['signed_or_native'],
                          'original_result_ref': cohort['result_ref'],
                          'original_economic_review_ref': cohort['economic_review_ref'],
                          'original_signature': None if reason else signed_binding(cohort, reader.store),
                          'source_quote_ref': cohort['source_quote_ref'],
                          'registry_sha256': reader.registry_sha,
                          'status': ('unavailable' if reason or output_slots[0]['status'] != 'available' else
                                     'partial' if any(slot['status'] != 'available' for slot in output_slots) else
                                     'available'),
                          'reason': reason or ('candidate attribution unavailable'
                                               if output_slots[0]['status'] != 'available' else None),
                          'accounts': output_slots}
        comparison_sink.write(json.dumps(comparison_row, ensure_ascii=False, allow_nan=False) + '\n')
        counts['comparisons'] += 1
        counts['fixture_comparisons' if cid in fixtures else
               'blocked_comparisons' if cid in blocked else 'market_comparisons'] += 1
    return dict(counts)


def _new_stream(folder, name):
    folder.mkdir(parents=True, exist_ok=True)
    return NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n', dir=folder,
                              prefix=name + '.', suffix='.pending', delete=False)


def _preserve_failure(folder, streams, stage, exc, args):
    evidence, archival_errors = [], []
    for stream in streams:
        try:
            if not stream.closed:
                stream.close()
            pending = Path(stream.name)
            if pending.exists():
                preserved = pending.with_suffix('.failed') if pending.suffix == '.pending' else pending
                if preserved != pending:
                    pending.rename(preserved)
                evidence.append(str(preserved))
        except Exception as archival_exc:
            archival_errors.append(str(archival_exc))
    failure = {'schema': DERIVED_SCHEMA, 'status': 'failed', 'stage': stage,
               'error_type': type(exc).__name__, 'error': str(exc),
               'evidence_paths': evidence, 'archival_errors': archival_errors,
               'inventory_sha256': args.inventory_sha256, 'registry_sha256': args.registry_sha256,
               'at_utc': pd.Timestamp.utcnow().isoformat()}
    try:
        from quant_research.adapters.storage import write_json
        write_json(folder / ('failure-' + uuid.uuid4().hex + '.json'), failure)
    except Exception as archival_exc:
        archival_errors.append(str(archival_exc))
    if archival_errors and hasattr(exc, 'add_note'):
        exc.add_note('Historical attribution failure evidence: ' + '; '.join(archival_errors))


def run(args, store):
    # CentralStore keeps each resolve's commit/rollback and byte verification,
    # while reusing one catalog connection across the sequential backfill.
    with store.batch_connections():
        return _run_in_batch(args, store)


def _run_in_batch(args, store):
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    stage = 'frozen_inputs'
    inventory = load_inventory(args.inventory, args.inventory_sha256, store)
    registry, labels = load_registry(args.registry, args.registry_sha256, store)
    loaded_wall, loaded_cpu = time.perf_counter(), time.process_time()
    reader = BookReader(store, labels, registry, args.registry_sha256)
    folder = args.output.resolve()
    check(not args.apply or str(folder).lower().startswith('\\\\fnos\\'),
          'applied historical attribution output must be on NAS')
    if args.apply:
        check(not any((folder / name).exists() for name in ('accounts.jsonl', 'comparisons.jsonl', 'summary.json')),
              'historical attribution output already exists')
        account_stream, comparison_stream = (_new_stream(folder, name) for name in ('accounts', 'comparisons'))
    else:
        account_stream, comparison_stream = open(os.devnull, 'w'), open(os.devnull, 'w')
    try:
        stage = 'derive'
        counts = derive(inventory, reader, account_sink=account_stream,
                        comparison_sink=comparison_stream, start=args.start, limit=args.limit)
        derived_wall, derived_cpu = time.perf_counter(), time.process_time()
        stage = 'output'
        account_stream.flush(); comparison_stream.flush()
        output_refs = {}
        if args.apply:
            account_path, comparison_path = Path(account_stream.name), Path(comparison_stream.name)
            account_stream.close(); comparison_stream.close()
            target_accounts, target_comparisons = folder / 'accounts.jsonl', folder / 'comparisons.jsonl'
            account_path.rename(target_accounts); comparison_path.rename(target_comparisons)
            output_refs = {'accounts_ref': {'path': str(target_accounts), 'sha256': file_hash(target_accounts)},
                           'comparisons_ref': {'path': str(target_comparisons), 'sha256': file_hash(target_comparisons)}}
        output_wall, output_cpu = time.perf_counter(), time.process_time()
        timing = {'input_load_wall_seconds': loaded_wall - started_wall,
                  'input_load_cpu_seconds': loaded_cpu - started_cpu,
                  'derive_wall_seconds': derived_wall - loaded_wall,
                  'derive_cpu_seconds': derived_cpu - loaded_cpu,
                  'output_wall_seconds': output_wall - derived_wall,
                  'output_cpu_seconds': output_cpu - derived_cpu,
                  'through_output_wall_seconds': output_wall - started_wall,
                  'through_output_cpu_seconds': output_cpu - started_cpu}
        if args.apply:
            summary = {'schema': DERIVED_SCHEMA,
                       'scope': 'historical_market_books' if args.limit is None and args.start == 0 else 'diagnostic_subset',
                       'population': {'market_candidate_account_refs': inventory['counts']['market_quote_candidate_accounts'],
                                      'market_candidate_cohort_pairs': inventory['counts']['historical_market_candidate_cohort_pairs'],
                                      'base_control_account_refs_including_fixtures': inventory['counts']['base_control_normal_account_refs'],
                                      'qa_fixture_candidate_account_refs': inventory['counts']['qa_fixture_candidate_accounts'],
                                      'missing_candidate_account_refs': inventory['counts']['no_candidate_account']},
                       'inventory_ref': {'path': str(args.inventory), 'sha256': args.inventory_sha256},
                       'registry_ref': {'path': str(args.registry), 'sha256': args.registry_sha256},
                       **output_refs, 'counts': counts, 'input_counts': inventory['counts'],
                       'cache': dict(reader.counters), 'central_io': dict(store.measurements),
                       'timing': timing,
                       'signature_verification': 'original_signature_reference_only',
                       'account_replay': False, 'central_result_rewritten': False}
            from quant_research.adapters.storage import write_json
            write_json(folder / 'summary.json', summary)
        return {'counts': counts, 'output': str(folder) if args.apply else None,
                'complete': args.limit is None and args.start == 0,
                'cache': dict(reader.counters), 'central_io': dict(store.measurements),
                'timing': timing}
    except Exception as exc:
        if args.apply:
            _preserve_failure(folder, (account_stream, comparison_stream), stage, exc, args)
        raise
    finally:
        for stream in (account_stream, comparison_stream):
            if not stream.closed:
                stream.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--inventory-sha256', required=True)
    parser.add_argument('--registry', required=True, type=Path)
    parser.add_argument('--registry-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--limit', type=int, help='Diagnostic first N comparisons; no full-coverage claim')
    parser.add_argument('--start', type=int, default=0, help='Diagnostic zero-based comparison offset')
    parser.add_argument('--apply', action='store_true', help='Write derived JSONL and summary on NAS only')
    args = parser.parse_args()
    check((args.limit is None or args.limit > 0) and args.start >= 0 and
          (args.start == 0 or args.limit is not None), 'diagnostic range differs')
    result = run(args, CentralStore())
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
