"""Read-only, revision-bound views of the existing research authority.

No ledger ``status`` call, event-chain reconstruction, account replay or writes to
research storage occur here.  Index queries transfer selected fields from heads
only; result/NI files are verified and read on demand.  This is a disposable view,
never a second research ledger.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import time

from quant_research.adapters.central import CentralStore
from quant_research.lanes.adapters import REGISTRY


LANE_NAMES = {
    'adaptive_etf_rotation': '自适应 ETF 轮动',
    'trend_following': '趋势跟随',
    'bank_fire_cashflow': 'FIRE 现金流',
    'equity_market_neutral': '股票市场中性',
    'financial_sector_tactical_allocation': '金融板块战术配置',
    'a_share_dividend_income': 'A 股现金分红',
}
METRIC_NAMES = {'annual_return': 'annual_return', 'annual_volatility': 'annual_volatility',
                'max_drawdown': 'max_drawdown', 'sharpe': 'sharpe', 'total_return': 'total_return', 'sessions': 'sessions'}


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode()).hexdigest()


def metrics(value=None):
    value = value or {}
    return {key: (float(value.get(source)) if isinstance(value.get(source), (int, float))
                  and not isinstance(value.get(source), bool) and math.isfinite(value[source]) else None)
            for key, source in METRIC_NAMES.items()}


def cohort_name(start, end, planned=()):
    for window in planned:
        if start == window['start'] and end == window['end']:
            return window['cohort']
    return f'custom_{start}_{end}' if start and end else 'unknown'


def comparable_group(row):
    """Never mix capital, endpoints, scenario or execution market identities."""
    identity = row.get('comparison_context') or {}
    return digest({'lane': row['lane'], 'start': row.get('start'), 'end': row.get('end'),
                   'initial_cash': row.get('initial_cash'), 'scenario': 'normal',
                   'base_account_id': row.get('comparison_base_account_id', row.get('base_account_id')),
                   'context': identity})


def _decode(value):
    if value is None:
        return None
    return json.loads(value) if isinstance(value, (str, bytes)) else value


_OLD_ARCHIVE_ROOT = Path('//FNOS/backtesting_archive')
_MOVED_ARCHIVE_ROOT = Path('//FNOS/quant/backtesting_archive')


class ObservatoryData:
    def __init__(self, store=None, *, replacement_release_root=None, cache_frozen_reads=False, disk_cache=None):
        if store is None:
            archive = Path(os.environ.get('BT_ARCHIVE_ROOT', ''))
            store = CentralStore(archive_root=_MOVED_ARCHIVE_ROOT if archive == _OLD_ARCHIVE_ROOT else None)
        self.store = store
        self.replacement_release_root = replacement_release_root
        from quant_research.adapters.readback import FrozenReadback
        self.readback = (FrozenReadback(self.resolve_ref, original_path=self.original_path)
                         if cache_frozen_reads else None)
        self.disk_cache = disk_cache
        self._result_cache = {}
        self._scope_cache = {}
        self.query_cost = {'queries': 0, 'rows': 0, 'seconds': 0., 'projected_bytes': 0}

    def clear_transient_caches(self):
        """Release transient in-memory JSON/Arrow caches after hydration completes."""
        self._result_cache.clear()
        self._scope_cache.clear()
        if self.readback is not None and hasattr(self.readback, '_entries'):
            with self.readback._lock:
                self.readback._entries.clear()

    def _rows(self, cursor, sql, values=()):
        started = time.perf_counter()
        cursor.execute(sql, values)
        names = [column[0] for column in cursor.description]
        rows = [dict(zip(names, row)) for row in cursor.fetchall()]
        self.query_cost['queries'] += 1
        self.query_cost['rows'] += len(rows)
        self.query_cost['seconds'] += time.perf_counter() - started
        self.query_cost['projected_bytes'] += len(json.dumps(rows, default=str).encode())
        return rows

    def revision_token(self):
        """Cheap change detector, sampled before building a new projection.

        Reads head keys/revisions and the latest event signatures only. It is
        deliberately independent of the derived-view source_revision and never
        reads record/event bodies or reconstructs an event chain.
        """
        prefix = self.store.prefix
        streams = ['lane:' + lane for lane in REGISTRY]
        with self.store.connection() as con, con.cursor() as cursor:
            cursor.execute('SET TRANSACTION READ ONLY')
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            heads = self._rows(cursor, f"SELECT record_key,revision FROM {prefix}head "
                               "WHERE kind='research_session' ORDER BY record_key")
            events = self._rows(cursor, f"SELECT e.stream_key,e.seq,e.sha256 FROM {prefix}event e "
                f"JOIN (SELECT stream_key,MAX(seq) AS seq FROM {prefix}event WHERE stream_key IN ("
                + ','.join(['%s'] * len(streams)) + ") GROUP BY stream_key) h "
                "ON e.stream_key=h.stream_key AND e.seq=h.seq ORDER BY e.stream_key", streams)
        return digest({'heads': heads, 'events': events})

    def original_path(self, ref):
        raw = ref.get('path') or '__missing_reference__'
        path = Path(raw)
        if getattr(self.store, 'archive_root', None) == _MOVED_ARCHIVE_ROOT:
            norm = str(raw).replace('\\', '/')
            old_prefix = '//fnos/backtesting_archive/'
            if norm.lower().startswith(old_prefix):
                rel = norm[len(old_prefix):]
                return self.store.archive_root / Path(rel)
            if path.is_relative_to(_OLD_ARCHIVE_ROOT):
                return self.store.archive_root / path.relative_to(_OLD_ARCHIVE_ROOT)
        return path

    def resolve_ref(self, ref):
        """Prefer exact original bytes, recover obsolete paths by their SHA only."""
        if not isinstance(ref, dict) or len(ref.get('sha256', '')) != 64:
            raise ValueError('reference has no SHA256 identity')
        path = self.original_path(ref)
        if path.is_file():
            h = hashlib.sha256()
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(block)
            if h.hexdigest() == ref['sha256']:
                return path
        return self.store.resolve(ref['sha256'])

    def _json(self, ref, *, max_bytes=32 * 1024 * 1024):
        if self.readback is not None:
            return self.readback.json(ref, max_bytes)
        path = self.resolve_ref(ref)
        if path.stat().st_size > max_bytes:
            raise ValueError('reference exceeds bounded JSON detail size')
        return json.loads(path.read_text(encoding='utf-8-sig'))

    def _session_index(self, cursor):
        prefix = self.store.prefix
        fields = [('lane', 'VARCHAR(80)'), ('run_id', 'VARCHAR(191)'), ('scope', 'VARCHAR(80)'),
                  ('status', 'VARCHAR(80)'), ('started_at', 'VARCHAR(80)'), ('goal', 'TEXT'),
                  ('round_number', 'INT'), ('period_scope_ref', 'JSON'), ('period_plan_ref', 'JSON'),
                  ('closeout_ref', 'JSON'), ('retirement_ref', 'JSON'), ('service_supersessions', 'JSON'),
                  ('historical_definition_bindings', 'JSON'), ('flow_identity', 'JSON'),
                  ('origin_workspace', 'TEXT'), ('mandate_sha256', 'VARCHAR(64)')]
        columns = ','.join(f"{key} {typ} PATH '$.{key}' NULL ON EMPTY" for key, typ in fields)
        rows = self._rows(cursor, f"SELECT h.record_key,h.revision,j.* FROM {prefix}head h "
            f"JOIN {prefix}record r USING(kind,record_key,revision) "
            f"JOIN JSON_TABLE(r.body,'$' COLUMNS({columns})) j "
            "WHERE h.kind='research_session' AND j.scope IN ('research','historical_supplement') "
            "ORDER BY h.record_key")
        for row in rows:
            for key, typ in fields:
                if typ == 'JSON': row[key] = _decode(row[key])
        return [row for row in rows if row['lane'] in REGISTRY]

    def _array_index(self, cursor, tasks, field, fields):
        prefix = self.store.prefix
        rows = []
        columns = ','.join(f"`{key}` {typ} PATH '{path}' NULL ON EMPTY" for key, typ, path in fields)
        # Small batches cap server/client buffers; only immutable selected heads
        # in the same consistent read transaction are visited.
        for offset in range(0, len(tasks), 16):
            keys = [row['record_key'] for row in tasks[offset:offset + 16]]
            sql = (f"SELECT h.record_key,h.revision,j.* FROM {prefix}head h "
                   f"JOIN {prefix}record r USING(kind,record_key,revision) "
                   f"JOIN JSON_TABLE(r.body,'$.{field}[*]' COLUMNS({columns})) j "
                   "WHERE h.kind='research_session' AND h.record_key IN (" + ','.join(['%s'] * len(keys)) + ')')
            batch = self._rows(cursor, sql, keys)
            for row in batch:
                for key, typ, _ in fields:
                    if typ == 'JSON': row[key] = _decode(row[key])
            rows.extend(batch)
        return rows

    def _native_members(self, tasks, errors):
        manifests = {}
        for task in tasks:
            ref = task.get('period_scope_ref')
            if not ref: continue
            try:
                sha = ref['sha256']
                if sha not in self._scope_cache: self._scope_cache[sha] = self._json(ref)
                native = self._scope_cache[sha].get('native_manifest_ref')
                if native: manifests[native['sha256']] = native
            except Exception as exc:
                errors.append({'source': 'native_scope', 'ref': ref, 'error': str(exc)})
        members = []
        for sha, ref in manifests.items():
            try:
                if sha not in self._scope_cache: self._scope_cache[sha] = self._json(ref)
                members.extend({**m, 'manifest_ref': ref} for m in self._scope_cache[sha].get('members', []))
            except Exception as exc:
                errors.append({'source': 'native_manifest', 'ref': ref, 'error': str(exc)})
        return members, list(manifests.values())

    def _historical_aliases(self, tasks, errors):
        from quant_research.continuity.delivery import candidate_identity
        aliases = {}
        for task in tasks:
            for registered in task.get('historical_definition_bindings') or []:
                ref = registered['binding_ref']
                try:
                    sha = ref['sha256']
                    if sha not in self._scope_cache: self._scope_cache[sha] = self._json(ref)
                    for binding in self._scope_cache[sha].get('bindings', []):
                        cid = candidate_identity(binding['experiment'])
                        aliases[(task['record_key'], cid)] = {
                            'candidate_id': binding['inventory_candidate_id'], 'binding_ref': ref,
                            'original_item_id': binding.get('original_item_id'),
                            'original_run_id': binding.get('original_run_id')}
                except Exception as exc:
                    errors.append({'source': 'historical_binding', 'ref': ref, 'error': str(exc)})
        return aliases

    def _period_windows(self, tasks, errors):
        from quant_research.continuity.period_coverage import cohorts
        for task in tasks:
            task['period_windows'] = []
            task['period_strategy_ids'] = []
            ref = task.get('period_plan_ref')
            if not ref: continue
            try:
                for reference in (ref,):
                    sha = reference['sha256']
                    if sha not in self._scope_cache: self._scope_cache[sha] = self._json(reference)
                plan = self._scope_cache[ref['sha256']]
                if plan.get('schema') != 'period_coverage_plan_v1' or plan.get('lane') != task['lane']:
                    raise ValueError('period plan schema or lane differs')
                calendar_ref = plan['calendar_ref']
                sha = calendar_ref['sha256']
                if sha not in self._scope_cache: self._scope_cache[sha] = self._json(calendar_ref)
                calendar = self._scope_cache[sha]
                sessions = [r['date'] for r in calendar['rows'] if r['is_open'] and r['date'] <= plan['cutoff']]
                if not sessions or sessions[-1] != plan['cutoff']:
                    raise ValueError('frozen calendar cutoff differs')
                task['period_windows'] = [{'cohort': name, 'start': dates[0], 'end': dates[-1],
                                           'plan_sha256': ref['sha256']}
                                          for name, dates in cohorts({'sessions': sessions}).items()]
                task['period_strategy_ids'] = plan.get('strategy_ids', [])
            except Exception as exc:
                errors.append({'source': 'period_plan', 'ref': ref, 'error': str(exc)})

    def _dividend_delivery_rows(self, tasks, comparisons, deliveries, errors):
        """Project signed-historical dividend spiral deliveries when stored outside comparisons."""
        task_by_key = {t['record_key']: t for t in tasks}
        existing_keys = {(c['record_key'], c.get('comparison_id') or c.get('trial_id')) for c in comparisons}
        signed = [
            (idx, d) for idx, d in enumerate(deliveries)
            if task_by_key.get(d['record_key'], {}).get('lane') == 'a_share_dividend_income'
            and d.get('status') in ('completed', 'blocked')
            and isinstance(d.get('result_ref'), dict)
            and str(d.get('item_id') or '').endswith('/signed-historical')
            and (d['record_key'], d.get('comparison_id') or d.get('trial_id')) not in existing_keys
        ]
        if not signed:
            return []
        if self.readback is not None:
            from quant_research.adapters.readback import prefetch_refs
            prefetch_refs(self.readback.warm_json, (d['result_ref'] for _, d in signed), max_workers=8)
        docs = []
        report_refs = []
        for idx, delivery in signed:
            try:
                doc = self._json(delivery['result_ref'])
                docs.append((idx, delivery, doc))
                if isinstance(doc.get('verified_report'), dict) and doc['verified_report'].get('sha256'):
                    report_refs.append(doc['verified_report'])
            except Exception as exc:
                errors.append({'source': 'dividend_delivery', 'ref': delivery.get('result_ref'), 'error': str(exc)})
        if self.readback is not None and report_refs:
            from quant_research.adapters.readback import prefetch_refs
            prefetch_refs(self.readback.warm_json, report_refs, max_workers=8)
        extra_rows = []
        cohort_map = {'continuous': 'continuous', **{str(y): f'cash_start_{y}' for y in range(2020, 2027)}}
        for idx, delivery, doc in docs:
            candidate = doc.get('candidate')
            if not candidate:
                continue
            task = task_by_key[delivery['record_key']]
            study_id = str(doc.get('study_id') or '')
            batch = study_id.rsplit('-', 1)[-1]
            if study_id.endswith(('-a-r1', '-b-r1', '-c-r1', '-m-r3', '-n-r3', '-p-r3')):
                batch = '-'.join(study_id.split('-')[-2:])
            def_sha = (doc.get('frozen_definition') or {}).get('sha256') or delivery['result_ref']['sha256']
            provider_id = def_sha if len(str(def_sha)) == 64 else digest({'lane': 'a_share_dividend_income', 'candidate': candidate})
            vr_ref = doc.get('verified_report') if isinstance(doc.get('verified_report'), dict) else None
            vr = None
            if vr_ref:
                try:
                    vr = self._json(vr_ref)
                except Exception as exc:
                    errors.append({'source': 'dividend_verified_report', 'ref': vr_ref, 'error': str(exc)})
            accounts_map = (vr or {}).get('accounts') or {}
            cand_normal = (accounts_map.get(candidate) or {}).get('normal') or {}
            if not cand_normal and isinstance(doc.get('ordinary_continuous'), dict):
                cand_normal = {'continuous': doc['ordinary_continuous']}
            active_ref_role = (doc.get('active_reference') or {}).get('batch_role')
            base_role_name = 'base' if 'base' in accounts_map else (active_ref_role or 'base')
            started_base = task.get('started_at') or '2026-12-01T00:00:00+00:00'
            started_ordered = f'{started_base}#{idx:04d}'
            review_ref = doc.get('human_economic_review') if isinstance(doc.get('human_economic_review'), dict) else None
            for raw_cohort, cell in cand_normal.items():
                if not isinstance(cell, dict):
                    continue
                mapped = cohort_map.get(str(raw_cohort))
                if not mapped:
                    continue
                start = cell.get('start') or ('2020-01-02' if mapped == 'continuous' else f'{raw_cohort}-01-02')
                end = cell.get('end') or ('2026-11-30' if mapped == 'continuous' else f'{raw_cohort}-12-31')
                initial_cash = cell.get('initial_cash') if cell.get('initial_cash') is not None else 1_000_000.0
                cmp_id = f"dividend:{study_id}:{candidate}:{mapped}"
                extra_rows.append({
                    'record_key': delivery['record_key'],
                    'revision': delivery.get('revision'),
                    'comparison_id': cmp_id,
                    'candidate_id': f'dividend:{candidate}',
                    'trial_id': doc.get('service_trial_id'),
                    'kind': 'signed_historical_delivery',
                    'item_id': candidate,
                    'name': f'{candidate} ({batch.upper()} 批)',
                    'formula_key': study_id,
                    'candidate_role': candidate,
                    'base_role': base_role_name,
                    'provider_id': provider_id,
                    'plan_hash': def_sha,
                    'mandate_sha256': task.get('mandate_sha256'),
                    'start': start,
                    'end': end,
                    'initial_cash': float(initial_cash),
                    'started_at': started_ordered,
                    'dividend_delivery': True,
                    'dividend_candidate': candidate,
                    'dividend_batch': batch,
                    'dividend_cohort_key': str(raw_cohort),
                    'dividend_study_id': study_id,
                    'dividend_result_ref': delivery['result_ref'],
                    'dividend_verified_report_ref': vr_ref,
                    'dividend_ledger_evidence_ref': doc.get('ledger_evidence'),
                    'dividend_reserves_prefix': doc.get('engineering_prefix') or 'qr_bt_eng_reserves_',
                    'dividend_reserves_archive': doc.get('engineering_archive'),
                    'dividend_service_run_id': doc.get('service_run_id'),
                    'dividend_active_reference_role': active_ref_role,
                    'dividend_review_ref': review_ref,
                    'dividend_delivery_item_id': delivery.get('item_id'),
                    'dividend_delivery_status': delivery.get('status') or 'completed',
                    'dividend_classification': delivery.get('classification'),
                    'cohort_override': mapped,
                })
        return extra_rows

    def build_snapshot(self, *, include_metrics=False):
        started = time.perf_counter()
        errors = []
        self.query_cost = {'queries': 0, 'rows': 0, 'seconds': 0., 'projected_bytes': 0}
        comparison_fields = [(name, 'VARCHAR(255)', '$.' + name) for name in
            ['comparison_id', 'candidate_id', 'trial_id', 'kind', 'item_id', 'formula_key',
             'candidate_role', 'provider_id', 'plan_hash', 'mandate_sha256']]
        comparison_fields += [('base_role', 'JSON', '$.base_role')]
        comparison_fields += [('name', 'TEXT', '$.name'), ('start', 'VARCHAR(32)', '$.window.start'),
             ('end', 'VARCHAR(32)', '$.window.end'), ('initial_cash', 'DOUBLE', '$.initial_cash'),
             ('account_root', 'TEXT', '$.account_root'), ('result_path', 'TEXT', '$.result_path'),
             ('workload_ref', 'JSON', '$.workload_ref'), ('plan_ref', 'JSON', '$.plan_ref')]
        for role in ('candidate', 'information', 'deployed', 'research_base'):
            comparison_fields.append((role + '_normal_id', 'VARCHAR(64)', '$.accounts."' + role + ':normal".account_id'))
        delivery_fields = [(name, 'VARCHAR(255)', '$.' + name) for name in
            ['comparison_id', 'trial_id', 'item_id', 'status', 'classification']]
        delivery_fields += [(name, 'JSON', '$.' + name) for name in ['result_ref', 'economic_review_ref']]
        delivery_fields += [('reason', 'TEXT', '$.reason')]
        with self.store.connection() as con, con.cursor() as cursor:
            cursor.execute('SET TRANSACTION READ ONLY')
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            tasks = self._session_index(cursor)
            comparisons = self._array_index(cursor, tasks, 'comparisons', comparison_fields)
            deliveries = self._array_index(cursor, tasks, 'deliveries', delivery_fields)
            activity = []
            for lane in REGISTRY:
                activity.extend(self._rows(cursor, f"SELECT stream_key,seq,sha256,"
                    "JSON_UNQUOTE(JSON_EXTRACT(body,'$.at')) AS at,"
                    "JSON_UNQUOTE(JSON_EXTRACT(body,'$.operation')) AS operation "
                    f"FROM {self.store.prefix}event WHERE stream_key=%s ORDER BY seq DESC LIMIT 12", ('lane:' + lane,)))
            legacy = self._rows(cursor, 'SELECT strategy_family AS lane,COUNT(*) AS registered_runs,'
                'MAX(updated_at) AS updated_at FROM research_artifact_run WHERE strategy_family IN ('
                + ','.join(['%s'] * len(REGISTRY)) + ') GROUP BY strategy_family', list(REGISTRY))
        members, manifest_refs = self._native_members(tasks, errors)
        aliases = self._historical_aliases(tasks, errors)
        self._period_windows(tasks, errors)
        dividend_rows = self._dividend_delivery_rows(tasks, comparisons, deliveries, errors)
        if dividend_rows:
            comparisons.extend(dividend_rows)
        for row in comparisons:
            alias = aliases.get((row['record_key'], row['candidate_id']))
            if alias:
                row['economic_candidate_id'] = row['candidate_id']
                row.update(alias)
        snapshot = project_index(tasks, comparisons, deliveries, members, activity, legacy)
        snapshot.update({'generated_at': now(), 'source_revision': digest({
            'sessions': [(t['record_key'], t['revision']) for t in tasks],
            'events': [(a['stream_key'], a['seq'], a['sha256']) for a in activity],
            'manifests': [r['sha256'] for r in manifest_refs],
            'legacy': [(r['lane'], r['registered_runs'], str(r['updated_at'])) for r in legacy]}), 'stale': False, 'error': None,
            'source': {'authority': 'NAS MySQL qlib_data', 'projection': 'read_only',
                'session_heads': len(tasks), 'native_manifest_refs': manifest_refs,
                'errors': errors, 'query_cost': dict(self.query_cost),
                'scope_note': 'CID identities from canonical native manifest and all registered research session heads. '
                    'Legacy uncanonicalized database rows are reported separately and never counted as new strategies.',
                'metric_status': 'not_loaded', 'wall_seconds': time.perf_counter() - started}})
        if include_metrics: self.hydrate_metrics(snapshot)
        return snapshot

    def _dividend_result_projection(self, row):
        ref = row['result_ref']
        candidate = row['dividend_candidate']
        cohort_key = row['dividend_cohort_key']
        base_role = row.get('base_role') or 'base'
        vr_ref = row.get('dividend_verified_report_ref')
        doc = self._json(ref)
        accounts_map = {}
        if vr_ref:
            vr = self._json(vr_ref)
            accounts_map = vr.get('accounts') or {}
        cand_cell = ((accounts_map.get(candidate) or {}).get('normal') or {}).get(cohort_key)
        if cand_cell is None and cohort_key == 'continuous':
            cand_cell = doc.get('ordinary_continuous') or {}
        base_cell = ((accounts_map.get(base_role) or {}).get('normal') or {}).get(cohort_key) or {}
        def norm_metrics(cell):
            if not isinstance(cell, dict) or cell.get('status') == 'unavailable':
                return metrics()
            m = metrics(cell)
            if isinstance(m.get('max_drawdown'), float) and m['max_drawdown'] > 0:
                m['max_drawdown'] = -m['max_drawdown']
            return m
        cm = norm_metrics(cand_cell)
        bm = norm_metrics(base_cell)
        available = cm['annual_return'] is not None
        exact = available and bm['annual_return'] is not None
        if exact:
            cm['excess_base'] = cm['annual_return'] - bm['annual_return']
        else:
            cm['excess_base'] = None
        reason = cand_cell.get('reason') if isinstance(cand_cell, dict) and cand_cell.get('status') == 'unavailable' else None
        reserves_meta = {
            'ledger_evidence_ref': row.get('dividend_ledger_evidence_ref'),
            'reserves_prefix': row.get('dividend_reserves_prefix') or 'qr_bt_eng_reserves_',
            'reserves_archive': row.get('dividend_reserves_archive'),
            'cohort_key': cohort_key,
        }
        cand_acc = {'account_id': f"{row.get('dividend_service_run_id') or ''}:{candidate}:{cohort_key}",
                    'reserves_nav': {**reserves_meta, 'role': candidate}} if available else None
        base_acc = {'account_id': f"{row.get('dividend_service_run_id') or ''}:{base_role}:{cohort_key}",
                    'reserves_nav': {**reserves_meta, 'role': base_role}} if exact else None
        return {
            'metrics': cm,
            'base_metrics': bm if exact else metrics(),
            'qualified': False,
            'qualification': {'eligible': False, 'schema': doc.get('schema'), 'basis': 'signed_historical_dividend'},
            'comparability': 'same_cohort_base' if exact else 'unverified_base_identity',
            'candidate_account': cand_acc,
            'base_account': base_acc,
            'base_account_id': f"dividend:{base_role}:{row.get('start')}:{row.get('end')}",
            'result_status': 'completed' if available else 'unavailable',
            'initial_cash': row.get('initial_cash'),
            'comparison_context': {
                'initial_cash': row.get('initial_cash'),
                'account_window': {'start': row.get('start'), 'end': row.get('end')},
                'cost': 1, 'delay': 1, 'withdrawal': False,
                'engine': 'RustDividendSigned', 'sources': {'base_role': base_role},
            },
            'result_item_id': row.get('dividend_delivery_item_id') or candidate,
            'result_comparison_id': row.get('comparison_id'),
            'metrics_source': ref,
            'metrics_loaded': True,
            'comparability_evidence': vr_ref or ref,
            'comparability_error': None,
            'metrics_available': available,
            'failure_reason': reason,
            'failure_kind': 'corporate_action' if reason else None,
            'status': 'completed' if available else 'blocked',
            'metrics_missing_reason': reason or (None if available else '该红利账户在当前周期不可用。'),
        }

    def _result_projection(self, row):
        ref = row.get('result_ref')
        if not ref:
            if 'current_service_result' in row:
                raise ValueError('adopted service result is missing from the active delivery')
            return {}
        sha = ref['sha256']
        cache_key = (sha, row.get('lane'), row.get('run_id'), row.get('candidate_id'), row.get('candidate_role'),
                     row.get('comparison_id'), row.get('cohort'), row.get('start'), row.get('end'), row.get('initial_cash'),
                     (row.get('plan_ref') or {}).get('sha256'), (row.get('economic_review_ref') or {}).get('sha256'),
                     digest(row.get('current_service_result')), digest(row.get('current_service_review_refs')))
        if cache_key in self._result_cache: return self._result_cache[cache_key]
        if row.get('dividend_delivery'):
            out = self._dividend_result_projection(row)
            self._result_cache[cache_key] = out
            return out
        current = None
        if 'current_service_result' in row:
            from quant_research_backtest_service.historical_replacement import read_active_replacement

            result, current = read_active_replacement(
                row['current_service_result'], result_ref=ref, comparison_id=row['comparison_id'],
                lane=row['lane'], task_id=row['run_id'], original_plan_ref=row['plan_ref'],
                original_review_refs=row.get('current_service_review_refs', (row.get('economic_review_ref'),)),
                store=self.store,
                release_root=self.replacement_release_root)
            if row['cohort'] != current['cohort'] and not row['cohort'].startswith('custom_'):
                raise ValueError('signed replacement cohort differs from the registered period')
        else:
            result = self._json(ref)
            if 'service_supersession' in result:
                raise ValueError('service result is not registered on the active task')
        if result.get('delivery_comparison_id') and result['delivery_comparison_id'] != row.get('comparison_id'):
            raise ValueError('result belongs to a different comparison identity')
        role = row.get('candidate_role') or 'candidate'
        contract = current['original'] if current else result
        accounts = {**contract.get('accounts', {}), **contract.get('base_accounts', {})}
        candidate = accounts.get(role) or accounts.get(role + ':normal') or accounts.get('candidate') or accounts.get('candidate:normal') or {}
        base_role = 'base:' + role
        base = accounts.get(base_role) or accounts.get('base:candidate') or accounts.get('base:candidate:normal') or {}
        candidate_metrics, base_metrics = {}, {}
        if not current:
            base_pair = (result.get('base_comparisons', {}).get(base_role)
                         or result.get('base_comparisons', {}).get('base:candidate') or {})
            candidate_metrics = result.get('account_metrics', {}).get(role) or base_pair.get('candidate') or result.get('comparison', {}).get('candidate') or {}
            base_metrics = result.get('account_metrics', {}).get(base_role) or base_pair.get('control') or {}
        if not current and not candidate and row.get('trial_id'):
            # Older framework trials deliver an economic-analysis document,
            # with exact manifest identities retained by the economic review.
            review = self._json(row['economic_review_ref']) if row.get('economic_review_ref') else {}
            if review.get('comparison_id') and review['comparison_id'] != row['comparison_id']:
                raise ValueError('economic review belongs to another comparison')
            candidate_id = row.get(role + '_normal_id')
            actual_base_role = row.get('base_role')
            base_id = row.get(str(actual_base_role) + '_normal_id')
            def manifest_account(account_id):
                if not account_id: return {}
                ref = next((r for r in review.get('account_refs', [])
                            if Path(r.get('path', '')).name == 'manifest.json'
                            and Path(r['path']).parent.name == account_id), None)
                if not ref: return {}
                manifest = self._json(ref)
                return {'account_id': account_id, 'identity': manifest.get('identity'),
                        'audit': manifest.get('audit'), 'manifest_sha256': ref['sha256']}
            candidate, base = manifest_account(candidate_id), manifest_account(base_id)
            pair = review.get('comparisons', {}).get(str(actual_base_role) + ':normal') or {}
            candidate_metrics = pair.get('candidate') or next((m for m in result.get('metrics', [])
                if isinstance(m, dict) and m.get('role') == role + ':normal'), {})
            base_metrics = pair.get('control') or {}
        ci, bi = dict(candidate.get('identity') or {}), dict(base.get('identity') or {})
        for identity in (ci, bi):
            session = identity.get('execution_session') or {}
            if not identity.get('account_window') and session.get('start') and session.get('end'):
                identity['account_window'] = {'start': session['start'], 'end': session['end']}
        # An actual same-period Base binding is required. A generic control is
        # never relabelled as Base, nor is a legacy role name proof of live use.
        compare_keys = ('initial_cash', 'account_window', 'cost', 'delay', 'withdrawal', 'engine')
        exact = bool(candidate and base and ci and bi and all(ci.get(k) == bi.get(k) and ci.get(k) is not None for k in compare_keys))
        source_key = 'execution_sources' if ci.get('execution_sources') and bi.get('execution_sources') else 'sources'
        exact = exact and bool(ci.get(source_key)) and ci.get(source_key) == bi.get(source_key)
        if source_key == 'execution_sources':
            exact = exact and all((identity.get('sources') or {}).get(k) == v
                                  for identity in (ci, bi) for k, v in identity[source_key].items())
        exact = exact and ci.get('account_window') == {'start': row.get('start'), 'end': row.get('end')}
        if row.get('initial_cash') is not None: exact = exact and ci.get('initial_cash') == row['initial_cash']
        exact = exact and all(ci.get(k) == bi.get(k) for k in ('execution_session', 'execution_units', 'slot_limit'))
        exact = exact and all((a.get('audit') or {}).get('status') == 'passed' for a in (candidate, base))
        review_evidence = None
        comparability_error = None
        review_account_refs = {}
        needs_review = (not current and candidate and row.get('economic_review_ref')
                        and (not exact or not candidate_metrics or not base_metrics))
        if needs_review:
            # Signed-service & formed-service deliveries store verified normal metrics
            # and frozen account_refs inside the registered economic review.
            try:
                review = self._json(row['economic_review_ref'])
                review_id = row.get('economic_candidate_id', row['candidate_id'])
                if review.get('comparison_id') != row['comparison_id'] or review.get('candidate_id') != review_id:
                    raise ValueError('review economic identity differs')
                names = ['base:' + role, 'base:candidate', 'base:candidate:normal']
                raw_base_role = row.get('base_role')
                if isinstance(raw_base_role, str):
                    names.append(raw_base_role + ':normal')
                elif isinstance(raw_base_role, list):
                    top20 = [f'{b}:normal' for b in raw_base_role if str(b).startswith('Passive-Top20-Liq')]
                    full_eq = [f'{b}:normal' for b in raw_base_role if str(b).startswith('Passive-Full-Equal')]
                    others = [f'{b}:normal' for b in raw_base_role if f'{b}:normal' not in top20 and f'{b}:normal' not in full_eq]
                    names.extend(top20 + full_eq + others)
                rcomps = review.get('comparisons') or {}
                rcohorts = review.get('cohorts') or {}
                pair_key = next((k for k in names if k in rcomps and k in rcohorts), None)
                if pair_key is None and isinstance(raw_base_role, list):
                    pair_key = next((k for k in sorted(rcomps) if k.endswith(':normal') and k in rcohorts), None)
                span = rcohorts.get(pair_key, {})
                if (review.get('complete') is True and pair_key
                        and span.get('start') == row.get('start')
                        and span.get('end') == row.get('end')
                        and span.get('initial_cash') == row.get('initial_cash')):
                    pair = rcomps[pair_key]
                    candidate_metrics, base_metrics = pair['candidate'], pair['control']
                    exact = True
                    review_evidence = row['economic_review_ref']
                    if not base and pair_key in accounts:
                        base = accounts[pair_key]
                        bi = dict(base.get('identity') or {})
                    for aref in review.get('account_refs') or []:
                        p = Path(aref.get('path', ''))
                        aid = p.parent.name
                        if p.name == 'daily_equity.parquet':
                            review_account_refs.setdefault(aid, {})['nav_ref'] = aref
                        elif p.name == 'manifest.json':
                            review_account_refs.setdefault(aid, {})['manifest_ref'] = aref
            except Exception as exc:
                comparability_error = str(exc)
        qualification = contract.get('native_qualification') or contract.get('qualification') or {}
        if not isinstance(qualification, dict): qualification = {'status': qualification}
        qualified = qualification.get('eligible', contract.get('deployment_allowed'))
        if not isinstance(qualified, bool): qualified = None
        def descriptor(account):
            if not account: return None
            identity = account.get('identity') or {}
            aid = account.get('account_id')
            out_acc = {'account_id': aid, 'manifest_sha256': account.get('manifest_sha256'),
                       'identity': {k: identity.get(k) for k in (*compare_keys, source_key)},
                       'audit_status': (account.get('audit') or {}).get('status')}
            if aid and aid in review_account_refs:
                out_acc.update(review_account_refs[aid])
            return out_acc
        if current:
            manifest, new_books = current['manifest'], current['accounts']
            candidate_name = next((name for name in (role, role + ':normal', 'candidate', 'candidate:normal')
                                   if name in new_books and new_books[name]['scenario'] == 'normal'), None)
            true_base = 'base:' + candidate_name if candidate_name else None
            evaluation = manifest['evaluation']
            span = evaluation['cohorts'].get(true_base, {})
            if (true_base not in new_books or true_base not in evaluation['comparisons']
                    or new_books[true_base]['role'] != 'base:' + new_books[candidate_name]['role']
                    or new_books[true_base]['scenario'] != 'normal'
                    or any(span.get(key) != row.get(key) for key in ('start', 'end', 'initial_cash'))):
                raise ValueError('signed replacement does not identify the same-window normal candidate and true Base')
            candidate_metrics = evaluation['comparisons'][true_base]['candidate']
            base_metrics = evaluation['comparisons'][true_base]['control']
            candidate, base = new_books[candidate_name], new_books[true_base]
            exact, review_evidence, comparability_error = True, ref, None
            qualified = current['qualification']['production_adoption_certified']
            qualification = {**qualification, **current['qualification'], 'original_contract': qualification}
        out = {'metrics': metrics(candidate_metrics), 'base_metrics': metrics(base_metrics) if exact else metrics(),
               'qualified': qualified, 'qualification': qualification,
               'comparability': 'same_cohort_base' if exact else 'unverified_base_identity',
               'candidate_account': descriptor(candidate), 'base_account': descriptor(base),
               'base_account_id': base.get('account_id'), 'result_status': result.get('status'),
               'initial_cash': ci.get('initial_cash'),
               'comparison_context': {k: ci.get(k) for k in (*compare_keys, source_key)},
               'result_item_id': result.get('item_id'), 'result_comparison_id': result.get('delivery_comparison_id'),
               'metrics_source': ref, 'metrics_loaded': True}
        from quant_research.core.live_selection import nomination_evidence
        evidence = nomination_evidence(evaluation if current else result,
                                       candidate_role=candidate.get('role') or role,
                                       control_role=base.get('role') or base_role)
        if evidence:
            out['nomination_evidence'] = evidence
        if current:
            # Same signed replacement, same candidate/Base pair and window.
            # A label such as "cost" alone does not establish a 2x scenario.
            checks = dict((evidence or {}).get('stress_checks') or {})
            normal = candidate['identity']
            for name, alternate in new_books.items():
                paired = 'base:' + name
                if (alternate['role'] != candidate['role'] or paired not in new_books
                        or new_books[paired]['role'] != base['role']
                        or evaluation['cohorts'].get(paired) != span or paired not in evaluation['comparisons']):
                    continue
                ci_alt, bi_alt = alternate['identity'], new_books[paired]['identity']
                if not all(ci_alt.get(k) == bi_alt.get(k) for k in ('cost', 'delay', 'withdrawal')):
                    continue
                if ci_alt['withdrawal'] != normal['withdrawal']:
                    continue
                for label, multiplier, lag in (('cost_2x', 2, 0), ('delay_1d', 1, 1)):
                    if ci_alt['cost'] == multiplier * normal['cost'] and ci_alt['delay'] == normal['delay'] + lag:
                        checks[label] = evaluation['comparisons'][paired]
            if checks:
                out['nomination_evidence'] = {**(evidence or {}), 'stress_checks': checks}
        out['comparability_evidence'] = review_evidence or (ref if exact else None)
        out['comparability_error'] = comparability_error
        if current:
            out.update(account_root=current['account_root'], result_path=ref['path'],
                       comparison_base_account_id=base['original_account_id'],
                       service_result={'run_id': manifest['run_id'], 'environment': manifest['environment'],
                                       'plan_sha256': manifest['plan_sha256'], 'artifact_ref': manifest['artifact_ref'],
                                       'original_result_ref': current['original_result_ref'],
                                       'qualification_source': current['qualification_source']})
            for target, book in (('candidate_account', candidate), ('base_account', base)):
                out[target].update(manifest_ref=book['manifest_ref'], nav_ref=book['tables']['daily_equity'],
                                   original_account_id=book['original_account_id'])
        out['metrics_available'] = out['metrics']['annual_return'] is not None
        original_status = str(result.get('status', '')).lower()
        failure_reason = result.get('reason') if isinstance(result.get('reason'), str) else None
        out['failure_reason'] = failure_reason
        out['failure_kind'] = None
        if original_status in ('stop', 'failed', 'error'):
            out['status'] = 'failed'
            out['failure_kind'] = 'execution'
        elif original_status == 'source_blocked':
            out['status'] = 'source_blocked'
            out['failure_kind'] = 'source'
        elif original_status == 'blocked':
            # A generic blocked delivery is not proof of missing market/source
            # data. Preserve its original reason and classify only explicit
            # framework error categories, not heuristic strategy names.
            out['status'] = 'blocked'
            if failure_reason and failure_reason.startswith(('EvidenceError: implementation:', 'implementation:')):
                out.update(status='failed', failure_kind='implementation')
            elif failure_reason and failure_reason.startswith(('EvidenceError: source:', 'source:')):
                out.update(status='source_blocked', failure_kind='source')
        if not out['metrics_available']:
            out['metrics_missing_reason'] = failure_reason or ('Stored result has no normal candidate metrics; '
                                                               'no values are inferred from qualification or other scenarios.')
        if out['metrics']['annual_return'] is not None and out['base_metrics']['annual_return'] is not None:
            out['metrics']['excess_base'] = out['metrics']['annual_return'] - out['base_metrics']['annual_return']
        else: out['metrics']['excess_base'] = None
        self._result_cache[cache_key] = out
        return out

    def _disk_result_key(self, row):
        """Content-addressed cache key for immutable result projections."""
        if 'current_service_result' in row:
            return None
        res_ref = row.get('result_ref')
        res_sha = res_ref.get('sha256') if isinstance(res_ref, dict) else None
        if not res_sha or len(res_sha) != 64:
            return None
        base_role = row.get('base_role')
        base_key = ','.join(str(x) for x in base_role) if isinstance(base_role, list) else str(base_role or '')
        if row.get('dividend_delivery'):
            vr_ref = row.get('dividend_verified_report_ref')
            vr_sha = vr_ref.get('sha256') if isinstance(vr_ref, dict) else ''
            le_ref = row.get('dividend_ledger_evidence_ref')
            le_sha = le_ref.get('sha256') if isinstance(le_ref, dict) else ''
            return f"div:{res_sha}:{vr_sha}:{le_sha}:{row.get('dividend_candidate','')}:{row.get('dividend_cohort_key','')}:{base_key}"
        rev_ref = row.get('economic_review_ref')
        rev_sha = rev_ref.get('sha256') if isinstance(rev_ref, dict) else ''
        return f"res:{res_sha}:{rev_sha}:{row.get('cohort','')}:{base_key}:{row.get('lane','')}"

    def hydrate_metrics(self, snapshot, *, continuous_only=True, progress=None, lane=None, cohort=None):
        started = time.perf_counter()
        loaded = failed = disk_hits = disk_misses = 0
        targets = [
            row for row in snapshot['comparisons']
            if (not lane or row['lane'] == lane)
            and (not cohort or row['cohort'] == cohort)
            and (cohort or not continuous_only or row['cohort'] == 'continuous')
            and (row.get('result_ref') or 'current_service_result' in row)
        ]
        # 1. Batch-read immutable projections from local disk cache first
        row_disk_keys = {id(row): self._disk_result_key(row) for row in targets}
        cached_by_key = {}
        if self.disk_cache is not None and targets:
            cached_by_key = self.disk_cache.get_results(row_disk_keys.values())

        miss_targets = [
            row for row in targets
            if not (row_disk_keys[id(row)] and row_disk_keys[id(row)] in cached_by_key)
        ]
        if self.readback is not None and miss_targets:
            from quant_research.adapters.readback import prefetch_refs
            refs = []
            for row in miss_targets:
                for key in ('result_ref', 'economic_review_ref', 'dividend_verified_report_ref'):
                    ref = row.get(key)
                    if isinstance(ref, dict) and ref.get('sha256'):
                        refs.append(ref)
            if refs:
                prefetch_refs(self.readback.warm_json, refs, max_workers=8)

        new_cache_entries = {}
        for row in targets:
            dkey = row_disk_keys[id(row)]
            if dkey and dkey in cached_by_key:
                row.update(cached_by_key[dkey])
                row['comparison_group'] = comparable_group(row)
                loaded += 1
                disk_hits += 1
                if progress: progress(loaded, failed)
                continue
            try:
                proj = self._result_projection(row)
                row.update(proj)
                row['comparison_group'] = comparable_group(row)
                loaded += 1
                disk_misses += 1
                if dkey and self.disk_cache is not None and (proj.get('metrics_available') or proj.get('status') == 'blocked'):
                    new_cache_entries[dkey] = proj
            except Exception as exc:
                row['metrics_error'] = str(exc)
                failed += 1
                disk_misses += 1
            if progress: progress(loaded, failed)

        if self.disk_cache is not None and new_cache_entries:
            try:
                self.disk_cache.put_results(new_cache_entries)
            except Exception:
                pass

        summarize(snapshot)
        snapshot['source'].update({
            'metric_status': 'partial_loaded' if lane or cohort else ('continuous_loaded' if continuous_only else 'all_loaded'),
            'metrics_loaded': loaded, 'metrics_failed': failed,
            'disk_cache_hits': disk_hits, 'disk_cache_misses': disk_misses,
            'metrics_wall_seconds': time.perf_counter() - started,
        })
        return snapshot

    def _account_ref(self, row, account):
        if not account: return None
        if row.get('service_result') or account.get('nav_ref') or account.get('reserves_nav'):
            return account
        if not row.get('account_root'):
            return {**account, 'nav_ref': None, 'error': 'result has no account_root'}
        root = Path(row['account_root']) / 'accounts' / account['account_id']
        ref = {'path': str(root / 'manifest.json'), 'sha256': account.get('manifest_sha256')}
        descriptor = {**account, 'manifest_ref': ref, 'nav_ref': None}
        if not ref['sha256']:
            descriptor['error'] = 'result has no frozen manifest SHA'
            return descriptor
        try:
            manifest = self._json(ref)
            files = manifest.get('tables') or manifest.get('files') or {}
            nav = files.get('daily_equity') or files.get('daily_equity.parquet')
            if isinstance(nav, dict):
                descriptor['nav_ref'] = {'path': str(root / (nav.get('file') or nav.get('path') or 'daily_equity.parquet')),
                                         'sha256': nav.get('sha256')}
            elif isinstance(nav, str):
                descriptor['nav_ref'] = {'path': str(root / 'daily_equity.parquet'), 'sha256': nav}
            if not descriptor['nav_ref']: descriptor['error'] = 'manifest has no daily_equity reference'
        except Exception as exc:
            descriptor['error'] = str(exc)
        return descriptor

    def strategy_detail(self, snapshot, lane, cid, cohort='continuous'):
        strategy = next((s for s in snapshot['strategies'] if s['lane'] == lane and s['id'] == cid), None)
        if strategy is None: raise KeyError((lane, cid))
        comparisons = []
        for source in snapshot['comparisons']:
            if source['lane'] != lane or source['candidate_id'] != cid or (cohort and source['cohort'] != cohort): continue
            row = dict(source)
            try:
                row.update(self._result_projection(row))
                row['comparison_group'] = comparable_group(row)
                row['account_refs'] = {'strategy': self._account_ref(row, row.get('candidate_account')),
                                       'base': self._account_ref(row, row.get('base_account'))}
            except Exception as exc: row['metrics_error'] = str(exc)
            comparisons.append(row)
        comparisons.sort(key=lambda r: (r.get('started_at') or '', r.get('comparison_id') or ''), reverse=True)
        first = comparisons[0] if comparisons else None
        selected = (first if first and 'current_service_result' in first and first.get('metrics_error')
                    else next((r for r in comparisons if r.get('metrics_loaded')), first))
        return {'strategy': strategy, 'lane': lane, 'candidate_id': cid, 'cohort': cohort,
                'periods': strategy['periods'], 'comparisons': comparisons, 'selected': selected,
                'metrics': selected.get('metrics') if selected else metrics(),
                'base_metrics': selected.get('base_metrics') if selected else metrics(),
                'account_refs': selected.get('account_refs') if selected else {},
                'generated_at': snapshot['generated_at'], 'source_revision': snapshot['source_revision'],
                'stale': snapshot['stale'], 'error': None}


def project_index(tasks, comparisons, deliveries, members, activity=(), legacy=()):
    task_by_key = {t['record_key']: t for t in tasks}
    delivery_by_comparison = defaultdict(list)
    for d in deliveries:
        key = d.get('comparison_id') or d.get('trial_id')
        if key: delivery_by_comparison[(d['record_key'], key)].append(d)
    strategies = {}
    for member in members:
        lane, cid = member.get('lane'), member.get('candidate_id')
        if lane not in REGISTRY or not cid: continue
        key = (lane, cid)
        item = strategies.setdefault(key, {'id': cid, 'candidate_id': cid, 'lane': lane,
            'item_id': (member.get('aliases') or [cid])[0], 'name': (member.get('aliases') or [cid])[0],
            'aliases': [], 'formula_keys': [], 'origin': 'native_history', 'native_definition': True,
            'definition_refs': [], 'historical_statuses': [], 'periods': [], 'task_ids': []})
        item['aliases'] = sorted(set(item['aliases'] + member.get('aliases', [])))
        item['formula_keys'] = sorted(set(item['formula_keys'] + member.get('formula_keys', [])))
        item['definition_refs'].append(member.get('manifest_ref'))
        item['historical_statuses'] = sorted(set(item['historical_statuses'] + [r['status'] for r in member.get('definition_records', []) if r.get('status')]))
    normalized = []
    seen = set()
    for comparison in comparisons:
        task = task_by_key[comparison['record_key']]
        lane, cid = task['lane'], comparison.get('candidate_id')
        if not cid: continue
        identity = (lane, comparison.get('comparison_id') or comparison.get('trial_id'), comparison['record_key'])
        if identity in seen: continue
        seen.add(identity)
        if comparison.get('dividend_delivery'):
            ds = []
            result_ref = comparison.get('dividend_result_ref')
            review_ref = comparison.get('dividend_review_ref')
            status = comparison.get('dividend_delivery_status') or 'completed'
            cohort_val = comparison.get('cohort_override') or cohort_name(comparison.get('start'), comparison.get('end'), task.get('period_windows', []))
            started_at_val = comparison.get('started_at') or task.get('started_at')
            classification_val = comparison.get('dividend_classification')
        else:
            ds = delivery_by_comparison[(task['record_key'], comparison.get('comparison_id') or comparison.get('trial_id'))]
            result_ref = next((d['result_ref'] for d in reversed(ds) if d.get('result_ref')), None)
            review_ref = next((d['economic_review_ref'] for d in reversed(ds) if d.get('economic_review_ref')), None)
            statuses = [d.get('status') for d in ds if not str(d.get('item_id', '')).endswith(':economic-review')]
            status = 'completed' if result_ref and 'completed' in statuses else ('failed' if 'failed' in statuses else ('blocked' if 'blocked' in statuses else 'missing'))
            cohort_val = cohort_name(comparison.get('start'), comparison.get('end'), task.get('period_windows', []))
            started_at_val = task.get('started_at')
            classification_val = next((d['classification'] for d in ds if d.get('classification')), None)
        row = {**comparison, 'lane': lane, 'run_id': task['run_id'], 'started_at': started_at_val,
            'round_number': task.get('round_number'),
            'cohort': cohort_val,
            'cohort_label': str(comparison.get('start')) + ' — ' + str(comparison.get('end')), 'scenario': 'normal',
            'status': status, 'economic_review': bool(review_ref), 'result_ref': result_ref,
            'economic_review_ref': review_ref, 'metrics': metrics(), 'base_metrics': metrics(),
            'qualified': None, 'metrics_loaded': False, 'comparability': 'not_loaded',
            'classification': classification_val}
        supersessions = task.get('service_supersessions')
        if supersessions is not None and not isinstance(supersessions, dict):
            row['current_service_result'] = None
        elif supersessions is not None and row['comparison_id'] in supersessions:
            pointer = supersessions[row['comparison_id']]
            row['current_service_result'] = (pointer if isinstance(pointer, dict)
                and all(d.get('result_ref') == pointer.get('result_ref') for d in ds if d.get('status') == 'completed')
                else None)
            row['current_service_review_refs'] = [d['economic_review_ref'] for d in ds
                                                  if d.get('status') == 'completed' and d.get('economic_review_ref')]
        normalized.append(row)
        key = (lane, cid)
        item = strategies.setdefault(key, {'id': cid, 'candidate_id': cid, 'lane': lane,
            'item_id': comparison.get('item_id') or cid, 'name': comparison.get('name') or comparison.get('item_id') or cid,
            'aliases': [], 'formula_keys': [], 'origin': ('legacy_recovered' if comparison.get('binding_ref') else
                ('historical_supplement' if task.get('scope') == 'historical_supplement' else 'framework_research')), 'native_definition': False,
            'definition_refs': [], 'historical_statuses': [], 'periods': [], 'task_ids': []})
        if comparison.get('item_id') and comparison['item_id'] not in item['aliases']: item['aliases'].append(comparison['item_id'])
        if comparison.get('formula_key') and comparison['formula_key'] not in item['formula_keys']: item['formula_keys'].append(comparison['formula_key'])
        if comparison.get('name'): item['name'] = comparison['name']
        if comparison.get('dividend_batch'): item['dividend_batch'] = comparison['dividend_batch']
        if task['run_id'] not in item['task_ids']: item['task_ids'].append(task['run_id'])
    # Failed/blocked source deliveries without a comparison retain their own
    # identity. They must not be fabricated into successful account rows.
    registered = {(c['record_key'], c.get('comparison_id') or c.get('trial_id')) for c in comparisons}
    unmatched = [{**d, 'lane': task_by_key[d['record_key']]['lane'],
                  'run_id': task_by_key[d['record_key']]['run_id']} for d in deliveries
                 if (d['record_key'], d.get('comparison_id') or d.get('trial_id')) not in registered]
    blockers = []
    for delivery in unmatched:
        label = delivery.get('item_id') or ''
        if delivery['status'] != 'blocked' or not label.startswith('source-gap:'): continue
        _, alias, cohort = label.split(':', 2)
        candidates = [s for s in strategies.values() if s['lane'] == delivery['lane'] and alias in s['aliases']]
        blockers.append({**delivery, 'candidate_id': candidates[0]['id'] if len(candidates) == 1 else None,
                         'cohort': cohort, 'status': 'source_blocked'})
    for task in tasks:
        task['comparison_count'] = sum(c['record_key'] == task['record_key'] for c in normalized)
        task['delivery_count'] = sum(d['record_key'] == task['record_key'] for d in deliveries)
    snapshot = {'tasks': tasks, 'strategies': list(strategies.values()), 'comparisons': normalized,
        'unmatched_deliveries': unmatched, 'source_blockers': blockers,
        'activity': sorted(activity, key=lambda a: a.get('at') or '', reverse=True),
        'legacy': [{**r, 'updated_at': str(r.get('updated_at'))} for r in legacy], 'lanes': []}
    from .scope import assign_ownership
    assign_ownership(snapshot)
    summarize(snapshot)
    return snapshot


def summarize(snapshot):
    by_strategy = defaultdict(list)
    for row in snapshot['comparisons']: by_strategy[(row['lane'], row['candidate_id'])].append(row)
    for item in snapshot['strategies']:
        rows = by_strategy[(item['lane'], item['id'])]
        periods = defaultdict(list)
        for row in rows: periods[row['cohort']].append(row)
        expected = {}
        expected_groups = []
        for task in snapshot['tasks']:
            if task['lane'] != item['lane']: continue
            if item['id'] in task.get('period_strategy_ids', []) or task['run_id'] in item['task_ids']:
                expected_groups.append(task.get('period_windows', []))
                for window in task.get('period_windows', []):
                    expected.setdefault(window['cohort'], []).append((window['start'], window['end']))
        item['periods'] = [{'cohort': name, 'status': 'completed' if any(r['status'] == 'completed' for r in rs) else rs[-1]['status'],
                            'comparison_count': len(rs), 'economic_review': any(r['economic_review'] for r in rs
                                if r['status'] == 'completed') if any(r['status'] == 'completed' for r in rs)
                                else any(r['economic_review'] for r in rs),
                            'windows': sorted({(r.get('start'), r.get('end')) for r in rs})}
                           for name, rs in sorted(periods.items())]
        item['periods'].extend({'cohort': name, 'status': 'missing', 'comparison_count': 0,
                                'economic_review': False, 'windows': sorted(set(windows))}
                               for name, windows in expected.items() if name not in periods)
        for blocker in snapshot.get('source_blockers', []):
            if blocker['lane'] == item['lane'] and blocker['candidate_id'] == item['id']:
                for period in item['periods']:
                    if period['cohort'] == blocker['cohort'] and period['status'] == 'missing':
                        period['status'] = 'source_blocked'
                        period['evidence_ref'] = blocker.get('result_ref')
        required = {'continuous', *(f'cash_start_{year}' for year in range(2020, 2027))}
        completed = {p['cohort'] for p in item['periods'] if p['status'] == 'completed' and p['economic_review']}
        capitals = {r.get('initial_cash') for r in rows if r.get('initial_cash') is not None}
        item['full_period_coverage'] = any(
            required <= {w['cohort'] for w in windows} and all(
                any(r['cohort'] == w['cohort'] and r.get('start') == w['start'] and r.get('end') == w['end']
                    and r.get('initial_cash') == capital and r['status'] == 'completed' and r['economic_review']
                    for r in rows) for w in windows if w['cohort'] in required)
            for windows in expected_groups for capital in capitals)
        item['coverage'] = {'required': len(expected) if expected else None,
                            'completed_reviewed': len(completed & set(expected)),
                            'missing': sorted(set(expected) - completed)}
        continuous = [r for r in rows if r['cohort'] == 'continuous' and r.get('metrics_loaded')]
        continuous.sort(key=lambda r: r.get('started_at') or '', reverse=True)
        selected = continuous[0] if continuous else None
        item.update({'comparison_count': len(rows), 'period_count': len(periods),
            'item_ids': item['aliases'],
            'metrics': selected['metrics'] if selected else metrics(),
            'base_metrics': selected['base_metrics'] if selected else metrics(),
            'qualified': selected.get('qualified') if selected else None,
            'qualification_status': ('qualified' if selected.get('qualified') else 'not_qualified') if selected and selected.get('qualified') is not None else 'unknown',
            'selected_comparison_id': selected.get('comparison_id') if selected else None,
            'comparison_group': selected.get('comparison_group') if selected else None,
            'status': 'completed' if any(r['status'] == 'completed' for r in rows) else ('registered' if rows else 'historical_only')})
    lanes = []
    for lane in REGISTRY:
        strategies = [s for s in snapshot['strategies'] if s['lane'] == lane]
        rows = [c for c in snapshot['comparisons'] if c['lane'] == lane]
        tasks = sorted([t for t in snapshot['tasks'] if t['lane'] == lane], key=lambda t: t.get('started_at') or '', reverse=True)
        groups = defaultdict(list)
        for row in rows:
            if row['cohort'] == 'continuous' and row.get('comparability') == 'same_cohort_base' and row['metrics'].get('annual_return') is not None:
                groups[row['comparison_group']].append(row)
        rankings = []
        for group, candidates in groups.items():
            # Multiple attempts of one CID occupy at most one ranking position.
            unique = {}
            for row in sorted(candidates, key=lambda r: r.get('started_at') or ''): unique[row['candidate_id']] = row
            ordered = sorted(unique.values(), key=lambda r: r['metrics']['annual_return'], reverse=True)
            top = ordered[0]
            rankings.append({'comparison_group': group, 'start': top['start'], 'end': top['end'],
                'initial_cash': top['initial_cash'], 'scenario': 'normal', 'candidate_count': len(ordered),
                'best': {'candidate_id': top['candidate_id'], 'item_id': top['item_id'], 'metrics': top['metrics'],
                         'qualified': top['qualified'], 'comparison_id': top['comparison_id']}})
        lanes.append({'id': lane, 'lane': lane, 'name': LANE_NAMES[lane], 'stats': {
            'strategies': len(strategies), 'with_results': sum(s['status'] == 'completed' for s in strategies),
            'full_periods': sum(s['full_period_coverage'] for s in strategies),
            'continuous_count': sum(any(p['cohort'] == 'continuous' and p['status'] == 'completed' for p in s['periods']) for s in strategies),
            'qualified': sum(s['qualified'] is True for s in strategies) if strategies and all(s['qualified'] is not None for s in strategies) else None,
            'strategy_count': len(strategies), 'native_definition_count': sum(s['native_definition'] for s in strategies),
            'framework_additional_count': sum(s['origin'] == 'framework_research' for s in strategies),
            'legacy_recovered_count': sum(s['origin'] == 'legacy_recovered' for s in strategies),
            'historical_supplement_count': sum(s['origin'] == 'historical_supplement' for s in strategies),
            'expected_period_cells': sum(s['coverage']['required'] or 0 for s in strategies),
            'completed_reviewed_period_cells': sum(s['coverage']['completed_reviewed'] for s in strategies),
            'missing_period_cells': sum(len(s['coverage']['missing']) for s in strategies),
            'source_blocked_period_cells': sum(p['status'] == 'source_blocked' for s in strategies for p in s['periods']),
            'failed_period_cells': sum(p['status'] == 'failed' for s in strategies for p in s['periods']),
            'unmatched_blocked_deliveries': sum(d['status'] == 'blocked' and d['record_key'].startswith(lane + '/') for d in snapshot['unmatched_deliveries']),
            'comparison_count': len(rows), 'completed_comparisons': sum(r['status'] == 'completed' for r in rows),
            'reviewed_comparisons': sum(r['economic_review'] for r in rows),
            'missing_comparisons': sum(r['status'] == 'missing' for r in rows),
            'failed_comparisons': sum(r['status'] == 'failed' for r in rows),
            'blocked_comparisons': sum(r['status'] == 'blocked' for r in rows),
            'source_blocked_comparisons': sum(r['status'] == 'source_blocked' for r in rows),
            'metrics_available': sum(r.get('metrics_available', False) for r in rows),
            'metrics_loaded': sum(r.get('metrics_loaded', False) for r in rows), 'task_count': len(tasks)},
            'latest_task': tasks[0] if tasks else None, 'rankings': rankings,
            'coverage_reason': 'Counts are exact economic definition identities, not independent mechanism claims. '
                'Unmapped legacy database rows, missing periods, blocked sources and unavailable result bytes remain explicit.',
            'best': rankings[0]['best'] if len(rankings) == 1 else None,
            'ranking_note': 'Continuous normal net annual return; compare only identical dates, capital and Base account. '
                'Multiple comparable groups are ranked separately; historical lead does not imply qualification.',
            'legacy': next((r for r in snapshot['legacy'] if r['lane'] == lane), None)})
    snapshot['lanes'] = lanes
    snapshot['stats'] = {'strategy_count': len(snapshot['strategies']), 'lane_count': len(lanes),
                         'comparison_count': len(snapshot['comparisons']), 'task_count': len(snapshot['tasks'])}
