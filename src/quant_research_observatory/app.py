"""Small read-only HTTP application over disposable research projections."""
from collections import OrderedDict, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from copy import deepcopy
from pathlib import Path
import gc
import logging
import subprocess
import threading
import time
import uuid
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .benchmarks import BenchmarkStore, CATALOG, METHOD
from .blind_research import BlindResearch
from .cache import ProjectionDiskCache
from .data import ObservatoryData, LANE_NAMES, metrics, now
from .live import fetch_live, fetch_live_daily
from .lookahead import annotate_snapshot
from .scope import select_scope

ResearchScope = Literal['quant_research', 'historical_reference', 'unverified']

LOG = logging.getLogger(__name__)
STATIC = Path(__file__).parent / 'static'


def finite_delta(left, right):
    return left - right if isinstance(left, (float, int)) and isinstance(right, (float, int)) else None


def normalized_nav(frame):
    """Use recorded daily returns, preserving deposits/withdrawals accounting."""
    date_column = 'date' if 'date' in frame else 'trade_date'
    days = pd.to_datetime(frame[date_column]).dt.strftime('%Y-%m-%d').tolist()
    returns = pd.to_numeric(frame['daily_return'], errors='raise').to_numpy(dtype=float)
    if len(set(days)) != len(days) or days != sorted(days) or not np.isfinite(returns).all() or (returns <= -1).any():
        raise ValueError('Invalid recorded NAV calendar or returns')
    return days, np.cumprod(1. + returns).tolist()


HISTORICAL_LIMITATION_LABELS = {
    'opening_full_session_bar_lookahead': '开盘成交过滤使用全日高低价或成交量',
    'fractional_compatibility_units': '账本使用可分割的兼容份额',
    'adjusted_total_return_units': '账本使用复权总回报单位',
    'daily_adv_without_opening_depth': '流动性仅有日频依据，缺少开盘深度',
    'c5_long_only_cash_without_financing_or_shorting': '账户只持有多头和现金，缺少融资与融券',
}


class DashboardService:
    def __init__(self, workspace=None, reader=None, benchmarks=None, live_loader=None, live_daily_loader=None, refresh_seconds=600, cache_path=None):
        self.workspace = Path(workspace or Path(__file__).resolve().parents[2])
        if cache_path is not None:
            self.disk_cache = ProjectionDiskCache(cache_path)
        elif reader is None:
            self.disk_cache = ProjectionDiskCache()
        else:
            self.disk_cache = None
        self.reader = reader or ObservatoryData(cache_frozen_reads=True, disk_cache=self.disk_cache)
        if self.disk_cache is not None and hasattr(self.reader, 'disk_cache') and self.reader.disk_cache is None:
            self.reader.disk_cache = self.disk_cache
        self.benchmarks = benchmarks or BenchmarkStore(self.reader.store)
        self.blind_research = BlindResearch(self.reader.store, self.benchmarks, self.workspace)
        self.live_loader = live_loader or (lambda: fetch_live(self.reader.store))
        self.live_daily_loader = live_daily_loader or (lambda: fetch_live_daily(self.reader.store, workspace=self.workspace))
        self._lock = threading.RLock()
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='observatory')
        self._pending = set()
        self._loaded = set()
        self._detail_cache = OrderedDict()
        self._market_cache = OrderedDict()
        self._reserves_stores = {}
        self._reserves_manifests = OrderedDict()
        self._snapshot = None
        self._scope_views = {}
        self._live = {'status': 'loading', 'label': '实盘证据读取中', 'strategies': []}
        self._live_daily_cache = None
        self._live_daily_at = 0.0
        self._error = None
        self._last_refresh = None
        self._force_refresh = False
        self._index_token = None
        self._full_index_at = 0.
        self._instance = uuid.uuid4().hex
        self._view_version = 0
        self.refresh_seconds = refresh_seconds
        self._stop = threading.Event()
        self._warm_from_disk_cache()

    def _warm_from_disk_cache(self):
        """Restore the last hydrated snapshot from local SQLite for instant cold-start."""
        if self.disk_cache is None:
            return
        try:
            cached = self.disk_cache.load_snapshot('latest')
        except Exception:
            LOG.exception('Failed to load cached snapshot from disk')
            return
        if not cached or not isinstance(cached.get('snapshot'), dict):
            return
        snap = cached['snapshot']
        self._snapshot = snap
        self._index_token = cached.get('index_token')
        self._full_index_at = time.monotonic()
        if (snap.get('source') or {}).get('metric_status') in ('continuous_loaded', 'all_loaded'):
            self._loaded.update((name, 'continuous') for name in LANE_NAMES)
        LOG.info('Restored observatory snapshot from disk cache: rev=%s', snap.get('source_revision'))

    def start(self):
        self.refresh()
        if self.refresh_seconds <= 0:
            return
        def periodic():
            while not self._stop.wait(self.refresh_seconds):
                self.refresh()
        threading.Thread(target=periodic, daemon=True, name='observatory-refresh').start()

    def _release_memory(self):
        """Drop transient readback/result caches and return unused Arrow/Python memory."""
        if hasattr(self.reader, 'clear_transient_caches'):
            try:
                self.reader.clear_transient_caches()
            except Exception:
                pass
        gc.collect()
        try:
            import pyarrow as pa
            pa.default_memory_pool().release_unused()
        except Exception:
            pass

    def close(self):
        self._stop.set()
        self._worker.shutdown(wait=False, cancel_futures=True)
        if self.disk_cache is not None:
            self.disk_cache.close()

    def refresh(self, force=False):
        with self._lock:
            now_ts = time.monotonic()
            if 'refresh' in self._pending or (not force and self._last_refresh is not None and now_ts - self._last_refresh < 15):
                return False
            if force and self._last_refresh is not None and now_ts - self._last_refresh < 15:
                return False
            self._force_refresh = bool(force)
            self._pending.add('refresh')
            try:
                self._worker.submit(self._refresh)
            except RuntimeError:
                self._pending.discard('refresh')
                self._force_refresh = False
                raise
            self._last_refresh = now_ts
        return True

    def _refresh(self):
        try:
            with self._lock:
                force = self._force_refresh
                self._force_refresh = False
            token = self.reader.revision_token() if hasattr(self.reader, 'revision_token') else None
            with self._lock:
                reuse_index = (self._snapshot is not None and token is not None
                               and token == self._index_token
                               and not force
                               and time.monotonic() - self._full_index_at < 3600)
                previous = self._snapshot
                continuous_ready = {(name, 'continuous') for name in LANE_NAMES} <= self._loaded
                prior_errors = bool(
                    self._error
                    or (previous and (previous.get('source') or {}).get('errors'))
                    or any(r.get('metrics_error') for r in (previous or {}).get('comparisons', []))
                )
            if reuse_index and continuous_ready and not prior_errors:
                # Fast path: MySQL revision_token unchanged and continuous metrics already loaded.
                # Refresh live status & timestamp only — never clear `_loaded` or re-hydrate.
                live = self.live_loader()
                with self._lock:
                    if self._snapshot is not None:
                        self._snapshot = {
                            **self._snapshot,
                            'source': {**self._snapshot['source'], 'checked_at': now()},
                        }
                    self._live = live
                    self._live_daily_cache = None
                    self._live_daily_at = 0.0
                return
            if reuse_index:
                fresh = {**previous, 'generated_at': now()}
            else:
                fresh = self.reader.build_snapshot()
                self._full_index_at = time.monotonic()
            # Publish the index before slower verified result reads complete.
            with self._lock:
                previous = self._snapshot
                same = previous and previous['source_revision'] == fresh['source_revision']
                if same:
                    self._snapshot = {**previous, 'generated_at': fresh['generated_at'],
                        'source': {**previous['source'], 'query_cost': fresh['source']['query_cost'],
                                   'checked_at': now()}}
                else:
                    self._snapshot = fresh
                # Clear loaded/detail caches when source changed, prior errors existed, or explicit force refresh.
                if not same or force or prior_errors or not continuous_ready:
                    self._loaded.clear()
                    self._detail_cache.clear()
                    self._scope_views.clear()
                self._live_daily_cache = None
                self._live_daily_at = 0.0
                self._index_token = token
                self._error = ('部分来源引用不可读；统计仅涵盖已核验证据。'
                               if fresh['source'].get('errors') else None)
            try:
                self.benchmarks.refresh()
            except Exception:
                LOG.exception('Market reference refresh failed')
                self.benchmarks.source = {**self.benchmarks.source, 'stale': True,
                                          'error': '市场参考读取失败；保留最后成功版本。'}
                with self._lock:
                    self._error = '市场参考读取失败；研究指标继续读取。'
            live = self.live_loader()
            with self._lock:
                self._live = live
            self._hydrate(None, 'continuous')
        except Exception:
            LOG.exception('Research projection refresh failed')
            with self._lock:
                self._error = '来源读取失败；保留最后成功快照，详情见服务日志。'
        finally:
            self._release_memory()
            with self._lock:
                self._pending.discard('refresh')
                self._view_version += 1

    def status(self):
        """In-memory change notification; never reads SQL, files or Git."""
        with self._lock:
            return dict(view_revision=f'{self._instance}:{self._view_version}',
                        refreshing=bool(self._pending), stale=bool(self._error),
                        error=self._error)

    def ensure_period(self, lane, cohort):
        key = (lane, cohort)
        with self._lock:
            if not self._snapshot or key in self._loaded or key in self._pending:
                return
            # An arbitrary query cannot create unbounded tasks or read paths.
            if not any(r['lane'] == lane and r['cohort'] == cohort for r in self._snapshot['comparisons']):
                return
            self._pending.add(key)
        self._worker.submit(self._hydrate, lane, cohort)

    def _hydrate(self, lane, cohort):
        key = (lane, cohort)
        keys = {(name, cohort) for name in LANE_NAMES} if lane is None else {key}
        try:
            with self._lock:
                if keys <= self._loaded or self._snapshot is None:
                    return
                snapshot = deepcopy(self._snapshot)
            self.reader.hydrate_metrics(snapshot, lane=lane, cohort=cohort)
            # Phase 1 publish: expose strategy metrics immediately before slower market calendar projections
            with self._lock:
                self._snapshot = snapshot
                self._scope_views.clear()
                self._view_version += 1
            market_rows = [
                row for row in snapshot['comparisons']
                if (lane is None or row['lane'] == lane) and row['cohort'] == cohort and row.get('metrics_available')
            ]
            if market_rows:
                with ThreadPoolExecutor(max_workers=4, thread_name_prefix='obs-market') as pool:
                    futures = [(row, pool.submit(self._market_projection, row)) for row in market_rows]
                    for row, fut in futures:
                        row['market_references'] = fut.result()
            with self._lock:
                self._snapshot = snapshot
                self._scope_views.clear()
                self._loaded.update(keys)
                self._view_version += 1
                token_to_save = self._index_token
            if lane is None and cohort == 'continuous' and self.disk_cache is not None:
                try:
                    self.disk_cache.save_snapshot(snapshot, index_token=token_to_save, slot='latest')
                except Exception:
                    LOG.exception('Failed to persist hydrated snapshot to disk cache')
        except Exception:
            LOG.exception('Period projection failed: %s %s', lane, cohort)
        finally:
            self._release_memory()
            with self._lock:
                self._pending.discard(key)

    def _resolve_reserves_nav(self, reserves_nav):
        """Read a verified daily_equity.parquet from a dividend reserves CentralStore."""
        from quant_research.adapters.central import CentralStore
        import json
        prefix = reserves_nav.get('reserves_prefix') or 'qr_bt_eng_reserves_'
        raw_root = reserves_nav.get('reserves_archive') or ''
        remapped = str(raw_root).replace('\\', '/')
        if remapped.lower().startswith('//fnos/backtesting_archive/'):
            remapped = '//FNOS/quant/backtesting_archive/' + remapped[len('//fnos/backtesting_archive/'):]
        archive_root = Path(remapped) if remapped else None
        store_key = (prefix, str(archive_root or ''))
        with self._lock:
            store = self._reserves_stores.get(store_key)
            if store is None:
                store = CentralStore(prefix=prefix, archive_root=archive_root)
                self._reserves_stores[store_key] = store
        le_ref = reserves_nav.get('ledger_evidence_ref') or {}
        le_sha = le_ref.get('sha256')
        if not le_sha:
            raise ValueError('红利账本清单缺少 SHA256 引用')
        with self._lock:
            manifest = self._reserves_manifests.get(le_sha)
            if manifest is not None:
                self._reserves_manifests.move_to_end(le_sha)
        if manifest is None:
            manifest_path = store.resolve(le_sha)
            manifest = json.loads(Path(manifest_path).read_bytes().decode('utf-8-sig'))
            with self._lock:
                self._reserves_manifests[le_sha] = manifest
                while len(self._reserves_manifests) > 16:
                    self._reserves_manifests.popitem(last=False)
        files = manifest.get('files') or {}
        role = reserves_nav.get('role')
        cohort_key = reserves_nav.get('cohort_key')
        entry = (files.get(f'{role}/normal/{cohort_key}/daily_equity.parquet')
                 or files.get(f'{role}/{cohort_key}/daily_equity.parquet'))
        if not isinstance(entry, dict) or not entry.get('sha256'):
            raise ValueError('红利账本清单未包含当前窗口的 daily_equity.parquet')
        return store.resolve(entry['sha256'])

    def _market_projection(self, row):
        """Read each actual account calendar once per immutable market revision."""
        account = row.get('candidate_account') or {}
        cache_id = account.get('manifest_sha256') or account.get('account_id')
        key = (cache_id, self.benchmarks.source['revision'],
               row.get('start'), row.get('end'), row.get('metrics', {}).get('sessions'))
        if not key[0] or not key[1]:
            return []
        with self._lock:
            if key in self._market_cache:
                self._market_cache.move_to_end(key)
                return self._market_cache[key]
        disk_key = f"mkt:{key[0]}:{key[1]}:{key[2]}:{key[3]}:{key[4]}"
        if self.disk_cache is not None:
            cached = self.disk_cache.get_market(disk_key)
            if cached:
                with self._lock:
                    self._market_cache[key] = cached
                    while len(self._market_cache) > 512:
                        self._market_cache.popitem(last=False)
                return cached
        try:
            descriptor = self.reader._account_ref(row, account)
            if descriptor and descriptor.get('reserves_nav'):
                path = self._resolve_reserves_nav(descriptor['reserves_nav'])
            else:
                path = self.reader.resolve_ref(descriptor['nav_ref'])
            # Read only date & daily_return columns; do NOT pin 750+ Arrow tables in FrozenReadback.
            import pyarrow.parquet as pq
            schema_names = set(pq.read_schema(path).names)
            date_col = 'date' if 'date' in schema_names else 'trade_date'
            frame = pd.read_parquet(path, columns=[date_col, 'daily_return'])
            days, _ = normalized_nav(frame)
            del frame
            if not days or days[0] != row['start'] or days[-1] != row['end'] or len(days) != row['metrics']['sessions']:
                raise ValueError('Market reference calendar does not match recorded metrics')
            result = self.benchmarks.for_dates(days)['items']
        except Exception:
            # Missing evidence stays missing and is retried on explicit refresh.
            return []
        if self.disk_cache is not None and result:
            try:
                self.disk_cache.put_market(disk_key, result)
            except Exception:
                pass
        with self._lock:
            self._market_cache[key] = result
            while len(self._market_cache) > 512:
                self._market_cache.popitem(last=False)
        return result

    def snapshot(self, scope=None):
        with self._lock:
            if self._snapshot is None:
                raise HTTPException(503, self._error or '正在读取研究目录，请稍候刷新。')
            if scope is None:
                return self._snapshot
            if scope not in self._scope_views:
                self._scope_views[scope] = select_scope(self._snapshot, scope, workspace=self.workspace)
            return self._scope_views[scope]

    def live(self, lane=None):
        with self._lock:
            out = deepcopy(self._live)
        if lane:
            out['strategies'] = [s for s in out['strategies'] if s.get('lane_id') == lane]
            confirmed = any(s['status'] == 'live_evidence' for s in out['strategies'])
            out.update(status='live_evidence' if confirmed else out['status'],
                       label='有实盘账本证据' if confirmed else '查看信号与实盘状态',
                       scope='lane', candidate_mapping='unverified')
        return out

    def live_daily(self, force=False):
        now_ts = time.monotonic()
        with self._lock:
            if not force and self._live_daily_cache is not None and (now_ts - self._live_daily_at) < 60.0:
                return deepcopy(self._live_daily_cache)
        data = self.live_daily_loader()
        with self._lock:
            self._live_daily_cache = data
            self._live_daily_at = time.monotonic()
        return deepcopy(data)

    def overview(self, scope='quant_research'):
        with self._lock:
            snapshot = self._snapshot
            if snapshot is None:
                return dict(schema='research_observatory_v1', generated_at=None, view_revision=self.status()['view_revision'], refreshing=bool(self._pending),
                    stale=True, error=self._error, stats={}, source={}, live=self.live(),
                    lanes=[dict(id=k, name=v, stats={}) for k, v in LANE_NAMES.items()], benchmark_catalog=CATALOG)
            snapshot = self.snapshot(scope)
            lanes = [{**l, 'live': self.live(l['id'])} for l in snapshot['lanes']]
            stats = dict(snapshot['stats'])
            stats.update(strategies=stats['strategy_count'],
                with_results=sum(l['stats']['with_results'] for l in lanes),
                full_periods=sum(l['stats']['full_periods'] for l in lanes),
                qualified=None if any(l['stats']['qualified'] is None for l in lanes) else sum(l['stats']['qualified'] for l in lanes))
            return dict(schema='research_observatory_v1', generated_at=snapshot['generated_at'],
                view_revision=self.status()['view_revision'],
                source_revision=snapshot['source_revision'], refreshing=bool(self._pending), stale=bool(self._error),
                error=self._error, stats=stats, lanes=lanes, live=self.live(), activity=self.activity(snapshot),
                lookahead_stats=snapshot.get('lookahead_stats', {}),
                recent_spirals=snapshot.get('recent_spirals', []),
                research_scope=scope, scope_counts=snapshot.get('scope_counts', {}),
                source={**snapshot['source'], 'label':'NAS MySQL · 只读研究投影',
                        'note':'按真实定义ID去重；参数、账户角色、cohort和重试不另计策略。'}, benchmark_catalog=CATALOG)

    @staticmethod
    def activity(snapshot, lane=None):
        events = [a for a in snapshot['activity'] if not lane or a.get('stream_key') == 'lane:' + lane]
        return [{**a, 'title': a.get('operation') or '研究状态更新',
                 'lane': a.get('stream_key', '').removeprefix('lane:')} for a in events[:24]]

    def lane(self, lane, cohort='continuous', benchmark='csi300', scope='quant_research'):
        snapshot = self.snapshot(scope)
        if lane not in LANE_NAMES:
            raise HTTPException(404, '未知研究 lane')
        self.ensure_period(lane, cohort)
        rows = defaultdict(list)
        for row in snapshot['comparisons']:
            if row['lane'] == lane and row['cohort'] == cohort:
                rows[row['candidate_id']].append(row)
        strategies = []
        selected_rows = []
        for source in snapshot['strategies']:
            if source['lane'] != lane:
                continue
            candidates = sorted(rows[source['id']], key=lambda r: (r.get('started_at') or '', r.get('comparison_id') or ''), reverse=True)
            selected = next((r for r in candidates if r.get('metrics_loaded')), candidates[0] if candidates else {})
            if selected.get('comparison_group') and selected.get('comparability') == 'same_cohort_base':
                selected_rows.append(selected)
            item = {k: source.get(k) for k in ('id','candidate_id','name','item_id','periods','coverage','full_period_coverage','origin',
                                              'research_scope','ownership_label','ownership_evidence','lookahead','round_label','round_number')}
            item.update({k: selected.get(k) for k in ('qualified','comparison_group','start','end','initial_cash','status','comparison_id')})
            item.update(cohort=cohort, metrics=selected.get('metrics') or metrics(),
                        base_metrics=selected.get('base_metrics') or metrics(), excess_market=None,
                        scenario='normal')
            item['excess_base'] = finite_delta(item['metrics'].get('annual_return'), item['base_metrics'].get('annual_return'))
            market = next((r for r in selected.get('market_references', []) if r['id'] == benchmark), {})
            item['excess_market'] = finite_delta(item['metrics'].get('annual_return'), (market.get('metrics') or {}).get('annual_return'))
            item['market_note'] = METHOD if market else '实际账户日历或市场参考尚不可读。'
            strategies.append(item)
        lane_data = dict(next(l for l in snapshot['lanes'] if l['id'] == lane))
        groups = defaultdict(list)
        for row in selected_rows:
            if row['metrics'].get('annual_return') is not None:
                groups[row['comparison_group']].append(row)
        rankings = []
        for group, group_rows in groups.items():
            top = max(group_rows, key=lambda r: r['metrics']['annual_return'])
            rankings.append(dict(comparison_group=group, start=top['start'], end=top['end'],
                initial_cash=top['initial_cash'], scenario='normal', candidate_count=len(group_rows),
                best={k: top.get(k) for k in ('candidate_id','item_id','metrics','qualified','comparison_id')}))
        lane_data.update(rankings=rankings, best=rankings[0]['best'] if len(rankings) == 1 else None)
        with self._lock:
            loading = (lane, cohort) not in self._loaded and any(rows.values())
        return dict(lane=lane_data, cohort=cohort, strategies=strategies, live=self.live(lane),
                    research_scope=scope, scope_counts=snapshot.get('scope_counts', {}),
                    activity=self.activity(snapshot, lane), source=snapshot['source'],
                    generated_at=snapshot['generated_at'], source_revision=snapshot['source_revision'],
                    loading=loading, stale=bool(self._error), error=self._error)

    def _detail_status(self, detail):
        out = deepcopy(detail)
        out.update(stale=bool(self._error), error=self._error, live=self.live(out['lane']),
                   benchmark_source=dict(self.benchmarks.source))
        return out

    def detail(self, lane, cid, cohort='continuous', benchmark='csi300', scope='quant_research'):
        snapshot = self.snapshot(scope)
        key = (snapshot['source_revision'], scope, lane, cid, cohort, self.benchmarks.source['revision'])
        with self._lock:
            if key in self._detail_cache:
                self._detail_cache.move_to_end(key)
                return self._detail_status(self._detail_cache[key])
        try:
            detail = self.reader.strategy_detail(snapshot, lane, cid, cohort)
        except KeyError:
            raise HTTPException(404, '策略定义不存在') from None
        nav, limits = {}, [METHOD, 'Sharpe沿用原研究定义（无风险利率为0），未以国债ETF回报重算。']
        selected = detail.get('selected') or {}
        if selected.get('service_result'):
            limits.append('当前历史结果来自已签发的工程复测，实盘开盘可成交性及正式策略替代资格均未经认证。')
            for code, proof in selected['qualification'].get('limitations', {}).items():
                label = HISTORICAL_LIMITATION_LABELS.get(code)
                if label:
                    status = '已确认' if proof['status'] == 'confirmed' else '证据未定'
                    limits.append(f'{label}（{status}）。')
        elif 'current_service_result' in selected and selected.get('metrics_error'):
            limits.append('当前历史复测的归档或签名核验失败，指标与净值暂不可见。')
        dates = []
        for name in ('strategy', 'base'):
            if name == 'base' and (detail.get('selected') or {}).get('comparability') != 'same_cohort_base':
                continue
            reference = (detail.get('account_refs') or {}).get(name) or {}
            try:
                if reference.get('reserves_nav'):
                    nav_path = self._resolve_reserves_nav(reference['reserves_nav'])
                elif reference.get('nav_ref'):
                    nav_path = self.reader.resolve_ref(reference['nav_ref'])
                else:
                    raise ValueError('没有可核验的账户净值引用')
                frame = pd.read_parquet(nav_path)
                days, values = normalized_nav(frame)
                if not days or days[0] != selected.get('start') or days[-1] != selected.get('end'):
                    raise ValueError('账户净值日期与比较窗口不一致')
                if name == 'strategy':
                    dates = days
                    nav = {d: {'date': d, 'strategy': v} for d, v in zip(days, values)}
                elif dates != days:
                    raise ValueError('Base与策略实际日历不一致')
                else:
                    for d, v in zip(days, values):
                        nav[d]['base'] = v
            except Exception as exc:
                LOG.info('NAV unavailable %s %s: %s', cid, name, type(exc).__name__)
                limits.append(('策略' if name == 'strategy' else 'Base') + '净值不可用：' + str(exc))
        reference = self.benchmarks.for_dates(dates)
        for point in reference['nav']:
            nav[point['date']].update(point)
        detail.update(nav=list(nav.values()), benchmarks=reference['items'], research_scope=scope,
                      lookahead=(detail.get('strategy') or {}).get('lookahead'),
                      round_label=(detail.get('strategy') or {}).get('round_label'),
                      round_number=(detail.get('strategy') or {}).get('round_number'),
                      limitations=limits, live=self.live(lane), source=snapshot['source'],
                      benchmark_source=self.benchmarks.source)
        for entry in detail['benchmarks']:
            entry['excess_annual_return'] = finite_delta((detail.get('metrics') or {}).get('annual_return'), (entry.get('metrics') or {}).get('annual_return'))
            entry['note'] = entry['description'] + ' ' + entry.get('reason', METHOD) + ' ' + entry.get('valuation_note', '')
        with self._lock:
            self._detail_cache[key] = detail
            while len(self._detail_cache) > 16:
                self._detail_cache.popitem(last=False)
        return self._detail_status(detail)

    def commits(self):
        try:
            result = subprocess.run(['git','log','-15','--format=%H%x1f%aI%x1f%an%x1f%s'],
                cwd=self.workspace, capture_output=True, text=True, encoding='utf-8', timeout=5,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=True)
            rows = [dict(zip(('sha','date','author','subject'), line.split('\x1f', 3)))
                    for line in result.stdout.splitlines() if line]
            return {'commits': rows, 'source': '当前部署worktree的Git历史'}
        except Exception:
            return {'commits': [], 'error': 'Git历史暂不可读'}


def create_app(service=None, *, start=True):
    service = service or DashboardService()
    @asynccontextmanager
    async def lifespan(app):
        if start:
            service.start()
        yield
        service.close()
    app = FastAPI(title='Research Observatory', docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.service = service
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1','localhost','testserver'])
    app.mount('/static', StaticFiles(directory=STATIC), name='static')
    @app.get('/')
    def index():
        return FileResponse(STATIC / 'index.html', headers={'Cache-Control':'no-cache'})
    @app.get('/api/overview')
    def overview(scope: ResearchScope='quant_research'): return service.overview(scope)
    @app.get('/api/status')
    def status(): return JSONResponse(service.status(), headers={'Cache-Control': 'no-store'})
    @app.get('/api/lanes/{lane}')
    def lane_view(lane: str, cohort: str='continuous', benchmark: str='csi300', scope: ResearchScope='quant_research'):
        return service.lane(lane, cohort, benchmark, scope)
    @app.get('/api/strategies/{lane}/{cid}')
    def strategy(lane: str, cid: str, cohort: str='continuous', benchmark: str='csi300', scope: ResearchScope='quant_research'):
        return service.detail(lane, cid, cohort, benchmark, scope)
    @app.get('/api/commits')
    def commits(): return service.commits()
    @app.get('/api/live-daily')
    def live_daily(force: bool=False): return service.live_daily(force=force)
    def blind_response(read, *args):
        try:
            return JSONResponse(read(*args), headers={'Cache-Control': 'no-store'})
        except HTTPException as exc:
            exc.headers = {'Cache-Control': 'no-store'}
            raise
        except Exception:
            LOG.exception('Blind research source unavailable')
            raise HTTPException(503, '盲测研究来源暂不可用', headers={'Cache-Control': 'no-store'}) from None

    @app.get('/api/blind-research/lanes')
    def blind_lanes():
        return blind_response(service.blind_research.lanes)

    @app.get('/api/blind-research/lanes/{lane_id}')
    def blind_lane(lane_id: str):
        return blind_response(service.blind_research.lanes, lane_id)

    @app.get('/api/blind-research/batches')
    def blind_batches():
        return blind_response(service.blind_research.batches)

    @app.get('/api/blind-research/batches/{batch_id}')
    def blind_batch(batch_id: str):
        return blind_response(service.blind_research.detail, batch_id)

    @app.get('/api/blind-research/batches/{batch_id}/candidates/{trial_id}/curves')
    def blind_curves(batch_id: str, trial_id: str):
        return blind_response(service.blind_research.curves, batch_id, trial_id)

    @app.post('/api/refresh')
    def refresh(request: Request):
        origin = request.headers.get('origin')
        if origin and origin.rstrip('/') != str(request.base_url).rstrip('/'):
            raise HTTPException(403, '只接受同源刷新')
        return {'scheduled': service.refresh(force=True), 'refreshing': True}
    return app
