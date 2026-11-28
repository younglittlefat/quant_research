"""Publish the operator's source-closed subset of the attributable historical census."""

from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

from quant_research.adapters.storage import write_json
from quant_research.continuity.contracts import require


_SCOPE_FILES = ('conversation-attributed.json', 'conversation-partial-supplement.json')


def _read(path, root):
    data = path.read_bytes()
    ref = {'bytes': len(data), 'path': path.relative_to(root).as_posix(), 'sha256': sha256(data).hexdigest()}
    return json.loads(data), ref


def _key(row):
    return tuple(row[field] for field in ('lane', 'item_id', 'cohort'))


def _scope(root):
    expected, gaps, source_refs = {}, {}, []
    chat = None
    for name in _SCOPE_FILES:
        document, ref = _read(root / name, root)
        source_refs.append(ref)
        chat = chat or document['source_chat']
        require(chat == document['source_chat'], 'historical sources disagree on the conversation')
        for item in [*document.get('definitions', []), *document['partial']]:
            attribution = {field: item[field] for field in ('source_turn', 'scope')}
            for period in item['periods']:
                key = _key(period)
                require(key not in expected, 'historical scope repeats an original cell', item=key)
                expected[key] = {**period, **attribution}
            for cohort in item.get('missing', []):
                key = item['lane'], item['item_id'], cohort
                require(key not in gaps, 'historical scope repeats a known original gap', item=key)
                detail = item.get('gap_status', {}).get(cohort, 'original_period_unavailable')
                gaps[key] = {**dict(zip(('lane', 'item_id', 'cohort'), key)), **attribution,
                             'state': 'original_gap', 'reason': detail}
    require(not expected.keys() & gaps.keys(), 'historical census admits a known original gap')
    return expected, gaps, source_refs, chat


def operator_index(root, destination):
    """Digest-bind each descriptor and preserve all proposed states for deterministic recovery."""
    started = datetime.now(timezone.utc).isoformat()
    clock = monotonic()
    root = Path(root).resolve()
    expected, gaps, source_refs, chat = _scope(root)
    found, documents = {}, {}
    paths = sorted(path for directory in ('admitted', 'execution-ready', 'execution-ready-v2')
                   for path in (root / directory).rglob('*.json'))
    for path in paths:
        document, ref = _read(path, root)
        grouped = 'rows' in document
        if not grouped and not {'lane', 'item_id', 'cohort'} <= document.keys():
            continue
        eligible = False
        for offset, row in enumerate(document['rows'] if grouped else [document]):
            key = _key(row)
            if key not in expected:
                continue
            original = expected[key]
            binding = ('run_id', 'comparison_id', 'candidate_id', 'revision')
            original_result = original['result_ref']
            matches = all(row[field] == original[field] for field in binding)
            matches_result = all(row['result_ref'].get(field) == value for field, value in original_result.items())
            require(matches and matches_result, 'historical descriptor misses the original cell identity', item=key,
                    file=ref['path'])
            eligible = True
            state = row['state']
            missing = list(row.get('preflight_missing', []))
            config = row.get('original_base_provider', {}).get('config', {})
            execution = row.get('execution') or {}
            versioned = ref['path'].startswith('execution-ready-v2/')
            if (row['lane'] == 'adaptive_etf_rotation' and execution.get('schema') == 'historical_campaign_replay_v1'
                    and not execution.get('archive_catalog_ref')):
                missing.append('original_aer_packet_archive_closure')
            if (row['lane'] == 'trend_following' and execution.get('schema') == 'historical_campaign_replay_v1'
                    and 'trend_signal_code_refs' not in execution):
                missing.append('original_trend_signal_source_closure')
            if row['run_id'] in {'research-fsta-signal-20261105', 'research-fsta-workflow-20261106',
                                 'research-legacy-top10-emn-20261115'} and not versioned:
                missing.append('original_signal_provider_child_preflight')
            if (row['lane'] == 'equity_market_neutral' and not versioned
                    and any(account['engine'] == 'C5PeriodEMN' for account in row.get('account_inventory', []))):
                missing.append('original_c5_cold_child_preflight')
            if (row['lane'] == 'bank_fire_cashflow' and config.get('share_exchange_ref')
                    and not row.get('matched_original_identities') and 'original_share_exchange_source_closure' not in missing):
                missing.append('original_share_exchange_source_closure')
            carrier = Path(row.get('original_base_provider', {}).get('entrypoint', {}).get('path', '')).name
            if (row['lane'] == 'financial_sector_tactical_allocation' and row['kind'] == 'campaign'
                    and carrier in {'associated_scope_provider.py', 'c34_fsta_base_dispatch_v3.py', 'combined_first.py',
                                    'provider_overlay_v3.py', 'source_router.py'}
                    and not row.get('matched_original_identities')):
                missing.append('original_fsta_archive_path_and_execution_source')
            ready = state == 'descriptor_ready' and not missing
            if ready:
                require(row.get('execution') and row.get('matrix'), 'historical descriptor lacks executable inputs', item=key)
            elif state == 'descriptor_ready':
                state = 'source_preflight_required'
            marker = {'file': ref['path'], 'row_index': offset if grouped else None, 'state': state}
            if missing:
                marker['preflight_missing'] = missing
            if row.get('reason') and not ready:
                marker['reason'] = row['reason']
            individually_prepared = versioned or ref['path'].startswith('execution-ready/')
            recovered = path.stem.endswith(('-retry', '-recovery'))
            rank = ready, versioned, individually_prepared, bool(row.get('matched_original_identities')), recovered, state == 'metadata_blocked'
            found.setdefault(key, []).append((rank, marker))
        if eligible:
            documents[ref['path']] = ref

    rows = []
    for key, original in sorted(expected.items()):
        row = {field: original[field] for field in ('candidate_id', 'cohort', 'comparison_id', 'end', 'initial_cash',
                                                   'item_id', 'kind', 'lane', 'run_id', 'scope', 'source_turn', 'start',
                                                   'started_at', 'trial_id')}
        alternatives = sorted(found.get(key, []), key=lambda item: (item[0], item[1]['file']), reverse=True)
        if alternatives:
            row.update({'state': alternatives[0][1]['state'], 'descriptor': alternatives[0][1]})
            if len(alternatives) > 1:
                row['previous_descriptors'] = [entry for _, entry in alternatives[1:]]
        else:
            row['state'] = 'descriptor_pending'
        rows.append(row)
    rows.extend(gaps[key] for key in sorted(gaps))
    results = {'schema': 'historical_replay_operator_index_v1', 'source_chat': chat, 'sources': source_refs,
               'descriptor_files': documents, 'rows': rows, 'counts': dict(Counter(row['state'] for row in rows)),
               'lane_counts': dict(Counter(row['lane'] for row in rows if row['state'] == 'descriptor_ready')),
               'utc_io_started': started, 'utc_io_ended': datetime.now(timezone.utc).isoformat(),
               'wall_seconds': round(monotonic() - clock, 6)}
    write_json(destination, results, compact=True)
    return results['counts']


def freeze_operator_snapshot(index):
    """Keep the exact selected index next to its relative descriptor paths."""
    index = Path(index).resolve(strict=True)
    data = index.read_bytes()
    digest = sha256(data).hexdigest()
    frozen = index.with_name(f'{index.stem}-{digest}{index.suffix}')
    try:
        with frozen.open('xb') as stream:
            stream.write(data)
    except FileExistsError:
        pass
    require(frozen.read_bytes() == data, 'immutable historical index differs from its digest', file=str(frozen))
    return {'path': str(frozen), 'sha256': digest, 'bytes': len(data)}


def historical_census_check(index, *, completed_count, missing_count):
    """Reconcile attributable source populations and preservation of original gaps."""
    path = Path(index).resolve(strict=True)
    document, reference = _read(path, path.parent)
    require(document['schema'] == 'historical_replay_operator_index_v1', 'unknown historical operator index')
    expected, gaps, inputs, chat = _scope(path.parent)
    require(document['sources'] == inputs and document['source_chat'] == chat,
            'historical operator index differs from its original scope')
    rows = document['rows']
    keys = {_key(row) for row in rows}
    require(len(rows) == len(keys) and keys == expected.keys() | gaps.keys(), 'historical census is not exactly covered')
    require(len(expected) == completed_count and len(gaps) == missing_count, 'historical scope counts differ from the census')
    counts = Counter(row['state'] for row in rows)
    require(counts == document['counts'], 'historical index state counts differ')
    lanes = {}
    for row in rows:
        key = _key(row)
        state = row['state']
        if key in gaps:
            require(row == gaps[key], 'historical operator index changed an original gap', item=key)
        else:
            source = expected[key]
            require(state != 'original_gap' and all(row[field] == source[field]
                    for field in ('comparison_id', 'run_id', 'source_turn', 'start', 'end', 'initial_cash')),
                    'historical operator index changed an original record', item=key)
        period = lanes.setdefault(row['lane'], {}).setdefault(row['cohort'], Counter())
        period[state] += 1
    return {'schema': 'historical_replay_census_check_v1', 'source_chat': chat, 'scope_sources': inputs,
            'index': reference, 'completed_original_cells': len(expected), 'original_gaps': len(gaps),
            'status_counts': dict(counts), 'lane_by_cohort': lanes, 'verified_scope_cells': len(rows)}
