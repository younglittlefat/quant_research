"""Read-only projections of the engineering blind ledger and its attested accounts."""
from functools import cached_property, lru_cache
import json
import logging
from pathlib import Path
import re

import numpy as np
from fastapi import HTTPException

from quant_research.core.evaluation import metrics
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.feedback import public_report
from .blind_benchmarks import GROUPS, LABELS, market_series, verified_frame
from .blind_nomination import (nomination_review, continuous_window, has_nomination, R107_CAMPAIGNS,
                               R108_CAMPAIGNS, r107_nomination_review, r108_nomination_review,
                               ALLOCATION, allocation_finalists, R108_COMBINATION, r108_combination_finalists,
                               r108_campaign_finalists, read_r109_projection, projected_nomination_review,
                               R109_ROUTES, R109_REF, R109_SCHEMA)


LOG = logging.getLogger(__name__)
MVP = 'm3b-aer-mvp-01'
HEX = re.compile('[a-f0-9]{64}')


LANES = {
    'aer_etf': ('自适应 ETF 轮动（17 全球核心）', '17 只全球核心 ETF', 'adaptive_etf_rotation',
                ['aer255_live_base', 'live_aer228_gold_bond', 'live_aer_top1']),
    'trend_etf': ('趋势跟随（全市场 ETF）', '全市场 ETF', 'trend_following', ['live_t43_opening']),
    'trend_mainboard': ('趋势跟随（A 股主板股票）', 'A 股主板股票', 'trend_following', ['live_t43_opening']),
}


def lane_info(adapter, asset):
    name, pool, live_lane, defaults = LANES.get(adapter, (adapter, asset, None, []))
    return dict(id=adapter, name=name, pool_label=pool, asset_class=asset, live_lane_id=live_lane,
                default_benchmarks=['liquidity_base', *defaults, 'csi300_etf', 'treasury_etf'])


def verified_v1(candidate):
    return next((w['metrics'] for w in candidate['windows'] if w['vault'] == 'V1' and
                 w['status'] == 'done' and 'metrics' in w), {})


def strategy_rows(entries):
    """Group within one lane, in batch-ID order, before ranking by performance."""
    groups = {}
    for entry in entries:
        groups.setdefault(entry['definition'], []).append(entry)
    rows = []
    for appearances in groups.values():
        primary = next((item for item in appearances if verified_v1(item)), appearances[0])
        rows.append(dict(primary, other_appearances=[item for item in appearances if item is not primary]))
    return rows


def governance(batch_id, state):
    config, counts = state['config'], state['counts']
    open_results = state['phase'] == 'unsealed'
    breaches = len(state['contamination'])
    holm = state.get('holm', {}) if open_results else {}
    display_phase = state.get('display_phase', state['phase'])
    if breaches:
        status = '存在越界披露'
    elif display_phase == 'completed_no_finalists':
        status = '已完成，无入围策略'
    elif not open_results:
        status = '探索/锁定中'
    elif holm and len(holm) == counts['V3'] and min(holm.values()) < .05:
        status = '待实盘口径对照'
    else:
        status = '仅研究留档'
    summary = dict(id=batch_id, phase=state['phase'], display_phase=display_phase, counts=counts, budgets=config['budgets'],
                   c5=config['c5_baseline'] + sum(counts.values()), feature_count=len(config['features']),
                   contamination_count=breaches, promotion_status=status, asset_class=config['tags']['asset_class'])
    exclusions = state.get('qualification_exclusions', {})
    summary['technical_exclusion_count'] = len(exclusions)
    summary['technical_exclusion_reasons'] = (sorted({r['reason'] for r in exclusions.values()}) if open_results
                                            else ['技术资格不满足；验真后展示原因与证据'] if exclusions else [])
    if open_results:
        summary.update(adapter=config['adapter'], market=config['tags']['market'], holm=holm,
                       vaults=config['vaults'], features=config['features'], menu=config['menu'],
                       finalist_limit=config['finalist_limit'], asset_split=config['asset_split'],
                       threshold=config['threshold'], noise_scale=config['noise_scale'])
    return summary


def public_trial(row, unsealed):
    trial = {k: row[k] for k in ('id', 'vault', 'definition', 'status')}
    if row.get('feedback'):
        trial['feedback'] = public_report(row['feedback']).public()
    if unsealed:
        trial.update({k: row[k] for k in ('spec', 'error', 'receipt') if k in row})
    return trial


def read_account(root, run, account, *, actual_exposure=False):
    computation = account['computation_id']
    if not HEX.fullmatch(computation):
        raise ValueError('账户标识无效')

    def table(name):
        path = computation + '/' + name + '.parquet'
        ref, = [r for r in account['evidence'] if r['path'] in (path, 'accounts/' + path)]
        digest = ref['sha256']
        if not HEX.fullmatch(digest):
            raise ValueError('账表摘要无效')
        cas = root / 'quant_research/objects/sha256' / digest[:2] / digest[2:4] / digest
        try:
            return verified_frame(cas, digest, ref['bytes'])
        except FileNotFoundError:
            return verified_frame(root / 'runs/engineering' / run / 'audited' / ref['path'], digest, ref['bytes'])

    equity = table('daily_equity')
    if 'cash_cny' in equity:
        cash, nav = equity.cash_cny, equity.nav_cny
    else:
        book = table('daily_account')
        if not equity.index.equals(book.index) or not np.allclose(equity.equity, book.reported_nav):
            raise ValueError('现金账与净值账不匹配')
        cash, nav = book.cash_after, book.reported_nav
    if not np.isfinite(nav).all() or (nav <= 0).any() or not np.isfinite(cash).all():
        raise ValueError('现金或净值无效')
    if actual_exposure:
        receivables = equity['receivable_cny']
        if not np.isfinite(receivables).all():
            raise ValueError('待收款账无效')
        # Stock accounts can carry a dividend tax liability alongside their receivables.
        market_value = equity['market_value_cny'] if 'market_value_cny' in equity else nav - cash - receivables
        if not np.isfinite(market_value).all():
            raise ValueError('持仓市值无效')
        return equity[['daily_return']].assign(exposure=market_value/nav, cash_ratio=cash/nav)
    return equity[['daily_return']].assign(exposure=1. - cash/nav)


def series(frame):
    ret = frame.daily_return
    stats = metrics(ret)
    nav = (1. + ret).cumprod()
    return dict(dates=frame.index.tolist(), nav=nav.tolist(), daily_return=ret.tolist(),
                drawdown=(nav/nav.cummax().clip(lower=1.)-1.).tolist(), exposure=frame.exposure.tolist(),
                metrics={**stats, 'average_exposure': frame.exposure.mean(),
                         'cash_ratio': frame.cash_ratio.mean() if 'cash_ratio' in frame else 1. - frame.exposure.mean()})


class BlindResearch:
    def __init__(self, store, benchmarks, workspace):
        self.store, self.benchmarks, self.workspace = store, benchmarks, workspace

    @cached_property
    def installation(self):
        try:
            raw = (daily_release() / 'installation.json').read_bytes()
        except (FileNotFoundError, ValueError, KeyError):
            raw = b'{}'
        settings = json.loads(raw)
        prefix = settings.get('store_prefix', 'qr_bt_eng_rust_four_lane_')
        if not re.fullmatch('qr_bt_eng_[a-z0-9_]+_', prefix):
            raise ValueError('工程命名空间无效')
        return prefix, Path(settings.get('archive_root', self.store.archive_root/'quant_research/research/four-lane-rust'))

    def batches(self):
        prefix, _ = self.installation
        with self.store.connection() as con, con.cursor() as cur:
            cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            cur.execute(f'SELECT cid,body FROM {prefix}blind_campaign ORDER BY cid')
            return {'batches': [governance(cid, self._display_state(cur, cid, json.loads(body)))
                                for cid, body in cur.fetchall()]}

    def _display_state(self, cur, batch, state):
        """Completion is a projection; the blind ledger remains open and locked."""
        state = dict(state, display_phase=state['phase'])
        counts, budgets = state['counts'], state['config']['budgets']
        if (state['phase'] != 'open' or state.get('finalists') or counts.get('V3', 0)
                or any(counts.get(v, 0) < budgets.get(v, 1) for v in ('V1', 'V2'))):
            return state
        prefix, _ = self.installation
        # Only public status/threshold aggregates; no definitions, private receipts or V3 values.
        cur.execute(f"SELECT JSON_VALUE(body,'$.vault'), JSON_VALUE(body,'$.status'), "
                    f"JSON_VALUE(body,'$.feedback.threshold'), COUNT(*) FROM {prefix}blind_trial "
                    "WHERE cid=%s GROUP BY 1,2,3", (batch,))
        activity = cur.fetchall()
        if (activity and all(v in ('V0', 'V1', 'V2') and status in ('done', 'failed')
                             and (v != 'V2' or (threshold != 'pass' and (status == 'failed' or threshold == 'fail')))
                             for v, status, threshold, _ in activity)
                and all(sum(n for vault, _, _, n in activity if vault == v) == counts[v] for v in ('V1', 'V2'))):
            state['display_phase'] = 'completed_no_finalists'
        return state

    def _snapshot(self, batch_id, *, curves=False):
        prefix, _ = self.installation
        with self.store.connection() as con, con.cursor() as cur:
            cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            cur.execute(f'SELECT body FROM {prefix}blind_campaign WHERE cid=%s', (batch_id,))
            found = cur.fetchone()
            if not found:
                raise HTTPException(404, '研究批次不存在')
            state = json.loads(found[0])
            if curves and state['phase'] != 'unsealed':
                return state, []
            state = self._display_state(cur, batch_id, state)
            sql = f'SELECT body FROM {prefix}blind_trial WHERE cid=%s'
            if state['phase'] != 'unsealed':
                sql += " AND JSON_VALUE(body,'$.vault') IN ('V1','V2')"
            cur.execute(sql + ' ORDER BY id', (batch_id,))
            return state, [json.loads(row[0]) for row in cur.fetchall()]

    @lru_cache(maxsize=64)
    def _manifest(self, receipt):
        run, artifact = receipt.split('/')
        if not re.fullmatch('[0-9a-f]{32}', run) or not HEX.fullmatch(artifact):
            raise ValueError('回执标识无效')
        prefix, root = self.installation
        with self.store.connection() as con, con.cursor() as cur:
            cur.execute(f'SELECT body FROM {prefix}backtest_job WHERE run_id=%s', (run,))
            found = cur.fetchone()
        if not found:
            raise ValueError('找不到归档作业')
        job = json.loads(found[0])
        manifest = job['attestation']['manifest']
        if (job['state'] != 'succeeded' or job.get('formation_authenticated') is not True
                or job['run_id'] != run or manifest['run_id'] != run
                or job['trial_id'] != manifest['trial_id'] or job['definition_sha256'] != manifest['definition_sha256']
                or manifest['environment'] != 'engineering' or manifest['artifact_ref']['sha256'] != artifact):
            raise ValueError('归档作业与回执不匹配')
        return manifest

    @lru_cache(maxsize=64)
    def _accounts(self, receipt, *, continuous=False):
        manifest = self._manifest(receipt)
        run, root = manifest['run_id'], self.installation[1]
        normal = [a for a in manifest['accounts'] if a['scenario'] == 'normal']
        candidate, = [a for a in normal if a['role'] == 'candidate']
        frame = read_account(root, run, candidate, actual_exposure=continuous)
        base = None
        bases = [a for a in normal if a['role'] == 'base' or a['role'].startswith('base-')]
        if bases:
            account, = bases
            base = read_account(root, run, account, actual_exposure=continuous)
            if not frame.index.equals(base.index):
                raise ValueError('同池基准日历不匹配')
        return frame, base

    def _review_account(self, ref):
        manifest = self._manifest(ref['run_id'] + '/' + ref['artifact_sha256'])
        if ref['scope'] != 'engineering' or ref['formation_authenticated'] is not True:
            raise ValueError('连续账户形成认证不符')
        account, = [a for a in manifest['accounts'] if all(a[k] == ref[k] for k in ('role', 'scenario', 'cohort', 'computation_id'))]
        actual = {Path(r['path']).stem: (r['sha256'], r['bytes']) for r in account['evidence']
                  if Path(r['path']).suffix == '.parquet'}
        expected = {Path(r['name']).stem: (r['sha256'], r['bytes']) for r in ref['tables']}
        if actual != expected:
            raise ValueError('连续账户复核账表引用不符')
        return read_account(self.installation[1], ref['run_id'], account, actual_exposure=True)

    def _report_file(self, batch, name):
        if batch == MVP:
            file = self.workspace / 'reports/blind-oracle-m3b-mvp-20261210' / name
            if file.is_file():
                return file.read_text(encoding='utf-8')
        if name == 'proposer-log.md' and re.fullmatch('[a-z0-9-]+', batch):
            matches = sorted((self.workspace / 'reports').glob(f'blind-oracle-*/{batch}-proposer-log.md'))
            if matches and matches[-1].is_file():
                return matches[-1].read_text(encoding='utf-8')
        return None

    @cached_property
    def r109(self):
        return read_r109_projection(self.installation[1], self.workspace)

    def _nomination(self, batch, candidate):
        if not has_nomination(batch, candidate['id']):
            return None
        try:
            if batch in R107_CAMPAIGNS:
                return r107_nomination_review(self.installation[1], self.workspace, batch, candidate)
            if batch in R108_CAMPAIGNS:
                return r108_nomination_review(self.installation[1], self.workspace, batch, candidate)
            if batch in R109_ROUTES:
                return projected_nomination_review(self.installation[1], self.workspace, batch, candidate,
                                                   R109_REF, R109_SCHEMA, published=self.r109)
            return nomination_review(self.installation[1], self.workspace, candidate)
        except (OSError, ValueError, KeyError) as exc:
            if not isinstance(exc, FileNotFoundError):
                LOG.warning('Continuous review unavailable for %s', candidate['id'], exc_info=True)
            return dict(status='unavailable', title='2020 起连续账户点名复核', summary='归档复核暂不可核验。')

    def _windows(self, batch, candidate, rows, holm, nomination=None):
        windows = []
        for row in rows:
            v = row['vault']
            if not (row['id'] == candidate['id'] or row.get('finalist') == candidate['id']
                    or (v == 'V2' and row['definition'] == candidate['definition'])):
                continue
            windows.append(dict(id=row['id'], vault=v, status=row['status'], receipt=row.get('receipt'),
                                view=row.get('view'), threshold=row.get('feedback', {}).get('threshold'),
                                p_holm=holm.get(row['id']), p_value=row.get('p_value'), diagnostic=False))
        diagnostic = json.loads(self._report_file(batch, 'v3-early-diagnostic.json') or '{}').get(candidate['id'])
        if diagnostic:
            windows.append(dict(id='diagnostic-early', vault='V3-Early', status='done', diagnostic=True,
                                receipt=diagnostic['run_id'] + '/' + diagnostic['artifact_sha256'],
                                p_value=diagnostic['p_value']))
        if nomination and nomination['status'] != 'unavailable':
            windows.append(continuous_window(nomination))
        return windows

    def detail(self, batch):
        state, rows = self._snapshot(batch)
        unsealed = state['phase'] == 'unsealed'
        detail = governance(batch, state)
        detail['trials'] = [public_trial(r, unsealed) for r in rows if r['vault'] in ('V1', 'V2')]
        if unsealed:
            exclusions = state.get('qualification_exclusions', {})
            for trial in detail['trials']:
                exclusion = exclusions.get(trial['definition'])
                trial['qualification'] = (dict(status='excluded', **exclusion) if exclusion
                                          else dict(status='not_excluded'))
        detail['shortlisted'] = []
        if not unsealed:
            return detail
        detail['shortlisted'] = self._shortlist(batch, state, rows)
        detail['proposer_log'] = self._report_file(batch, 'proposer-log.md')
        return detail

    def _shortlist(self, batch, state, rows):
        if state['phase'] != 'unsealed':
            return []
        result = []
        indexed = {r['id']: r for r in rows}
        for tid in state['finalists']:
            candidate = indexed[tid]
            nomination = self._nomination(batch, candidate)
            windows = self._windows(batch, candidate, rows, state.get('holm', {}), nomination)
            for window in windows:
                if not window['receipt']:
                    continue
                try:
                    frame, base = self._window_account(window)
                    self._check_window(window, frame)
                    exposure = frame.exposure.mean()
                    window.update(metrics=metrics(frame.daily_return), average_exposure=exposure,
                                  cash_ratio=frame.cash_ratio.mean() if 'cash_ratio' in frame else 1. - exposure,
                                  base_metrics=metrics(base.daily_return) if base is not None else None)
                except (OSError, ValueError, KeyError):
                    window['error'] = '账户账表暂不可核验'
            item = dict(id=tid, definition=candidate['definition'], spec=candidate['spec'], windows=windows)
            if nomination is not None:
                item['nomination'] = nomination
            result.append(item)
        return result

    def lanes(self, lane_id=None):
        prefix, _ = self.installation
        grouped = {}
        with self.store.connection() as con, con.cursor() as cur:
            cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            cur.execute(f'SELECT cid,body FROM {prefix}blind_campaign ORDER BY cid')
            for batch, raw in cur.fetchall():
                state = json.loads(raw)
                adapter = state['config']['adapter']
                if lane_id is not None and lane_id != adapter:
                    continue
                state = self._display_state(cur, batch, state)
                rows = []
                if state['phase'] == 'unsealed':
                    cur.execute(f'SELECT body FROM {prefix}blind_trial WHERE cid=%s ORDER BY id', (batch,))
                    rows = [json.loads(r[0]) for r in cur.fetchall()]
                grouped.setdefault(adapter, []).append((batch, state, rows))

        lanes = []
        for adapter, records in sorted(grouped.items()):
            batches, leaders = [], []
            for batch, state, rows in records:
                summary = governance(batch, state)
                batches.append({k: summary[k] for k in ('id', 'phase', 'display_phase', 'counts', 'contamination_count',
                                                       'promotion_status', 'technical_exclusion_count', 'technical_exclusion_reasons')})
                leaders.extend(dict(r, batch_id=batch, batch_phase='unsealed', rank_in_batch=i)
                               for i, r in enumerate(self._shortlist(batch, state, rows), 1))
            def rank(r):
                stats = verified_v1(r)
                return tuple(-stats[k] if stats.get(k) is not None else float('inf') for k in ('annual_return', 'sharpe'))
            board = sorted(strategy_rows(leaders), key=rank)
            best = None
            if board and verified_v1(board[0]):
                first = board[0]
                best = dict(batch_id=first['batch_id'], id=first['id'], v1=verified_v1(first),
                            v3=[{'vault': w['vault'], 'view': w.get('view'), 'diagnostic': w['diagnostic'],
                                 'metrics': w['metrics']} for w in first['windows']
                                if w['vault'].startswith('V3') and 'metrics' in w])
            lane = lane_info(adapter, records[0][1]['config']['tags']['asset_class'])
            lane.update(batch_count=len(batches), unsealed_count=sum(b['phase']=='unsealed' for b in batches),
                        open_count=sum(b['display_phase']=='open' for b in batches), sealed_count=sum(b['phase']=='sealed' for b in batches),
                        completed_no_finalists_count=sum(b['display_phase']=='completed_no_finalists' for b in batches),
                        shortlisted_count=len(board), shortlist_entry_count=len(leaders),
                        contamination_count=sum(b['contamination_count'] for b in batches),
                        batches=batches, best_verified=best)
            research_summary = self._round_summary(batches, sorted(leaders, key=rank))
            if adapter in ('aer_etf', 'trend_mainboard') and (self.workspace / R109_REF).is_file():
                try:
                    new_paths = self._r109_paths(adapter)
                except (OSError, ValueError, KeyError):
                    LOG.warning('R109 归档不可读', exc_info=True)
                else:
                    if research_summary is None:
                        research_summary = dict(title='研究结论', objective='完整 V1 普通扣费净年化 >25%', paths=[])
                    research_summary['paths'].extend(new_paths)
                    research_summary['title'] = '研究结论'
            if research_summary:
                lane['research_summary'] = research_summary
            if lane_id is not None:
                return dict(lane, leaderboard=board)
            lanes.append(lane)
        if lane_id is not None:
            raise HTTPException(404, '研究方向不存在')
        return {'lanes': lanes}

    def _r109_paths(self, adapter):
        ref, projection = self.r109
        paths = []
        for batch, (letter, title, lane) in R109_ROUTES.items():
            if adapter == 'trend_mainboard' and lane != adapter:
                continue
            route = ref['routes'][batch]
            comparisons = []
            for item in projection['finalists']:
                if item['batch_id'] == batch:
                    comparisons.append(dict(id=item['trial_id'], batch_id=batch, definition=item['definition_sha256'],
                                            v1=dict(annual_return=route['v1_cagr'][item['trial_id']])))
            paths.append(dict(id='R109-' + letter, title='R109 ' + letter + ' · ' + title,
                              conclusion=route['summary'], status='已回测', comparisons=comparisons, reports=[]))
        return paths

    def _round_summary(self, batches, leaders):
        """Editorial notes link to live projections; no financial values are read from the notes."""
        root = self.workspace / 'reports/blind-oracle-r107-20261211'
        source = root / 'website-summary.json'
        if not source.is_file():
            return None
        notes = json.loads(source.read_bytes())
        indexed = {b['id']: b for b in batches}
        if not any(p.get('campaign') in indexed for p in notes['paths']):
            return None
        paths = []
        for note in notes['paths']:
            batch = indexed.get(note.get('campaign'))
            item = {k: note[k] for k in ('id', 'title', 'conclusion')}
            item['title'] = 'R107 · ' + item['title']
            item.update(status='待完成', comparisons=[], reports=[])
            unlocked = not note.get('campaign') or (batch and batch['phase'] == 'unsealed')
            if batch:
                item.update(batch=batch, status=batch['promotion_status'])
                item['comparisons'] = [dict(id=r['id'], batch_id=r['batch_id'], definition=r['definition'],
                                             v1=verified_v1(r)) for r in leaders if r['batch_id'] == batch['id']]
            if note['id'] == 'PIT':
                ref = root / 'pit/evidence-ref.json'
                if ref.is_file():
                    evidence = json.loads(ref.read_bytes())
                    item['status'] = '已准入' if evidence.get('admitted') is True else '数据缺口 · 未准入'
                else:
                    item['status'] = '数据证据待核验'
            if not unlocked:
                item['conclusion'] = '批次锁定中；原始报告、候选及收益对比在验真后展示。'
            else:
                for report in note.get('reports', []):
                    path = (root / report['path']).resolve()
                    if not path.is_relative_to(root.resolve()) or path.suffix != '.md':
                        raise ValueError('研究报告路径无效')
                    if path.is_file():
                        item['reports'].append(dict(title=report['title'], path=report['path'],
                                                    text=path.read_text(encoding='utf-8')))
            if note['id'] == 'C' and item['reports']:
                item['status'] = '配置报告已交付'
                try:
                    for candidate in allocation_finalists(self.installation[1], self.workspace):
                        nomination = self._nomination(ALLOCATION, dict(id=candidate['trial_id'], definition=candidate['definition_sha256']))
                        if nomination['status'] == 'unavailable':
                            continue
                        normal, = [s for s in nomination['scenarios'] if s['id'] == 'normal']
                        item['comparisons'].append(dict(id=candidate['trial_id'], batch_id=ALLOCATION,
                                                        definition=candidate['trial_id'], continuous=normal['metrics']))
                except (OSError, ValueError, KeyError):
                    LOG.warning('Allocation projection unavailable', exc_info=True)
            paths.append(item)
        r108_titles = {'r108a-aer17-persistence': ('A', '持续选强与衰减'),
                       'r108b-aer17-volume-breakout': ('B', '量价突破与趋势启动'),
                       'r108d-aer17-exit-recovery': ('D', '全市场退出与恢复')}
        r108_conclusions = {
            'A': '13个新定义均形成不同目标；完整V1最佳21.77%，未达25%。锁定后的2020连续账户未超过父策略，停止本轮近似调参，不代表选强路线穷尽。',
            'B': '17个新定义均形成不同目标；完整V1最佳21.92%，为本轮最高，仍未达25%。B09连续账户24.85%是后续线索，不能换窗口宣布达标。',
            'D': '17个新定义中1个与父策略目标相同；完整V1最佳20.93%，未达25%。退出规则有历史改善，但不能将同一窗口的阈值通过当作独立确认。',
        }
        for campaign, (route, title) in r108_titles.items():
            batch = indexed.get(campaign)
            if batch:
                item = dict(id='R108-' + route, title='R108 ' + route + ' · ' + title,
                            conclusion=r108_conclusions[route] + ' 均为已暴露历史复测，实盘点名证据未完成。',
                            batch=batch, status=batch['promotion_status'], reports=[], comparisons=[])
                try:
                    for candidate in r108_campaign_finalists(self.installation[1], self.workspace, campaign):
                        nomination = self._nomination(campaign, dict(
                            id=candidate['trial_id'], definition=candidate['definition_sha256']))
                        comparison = dict(id=candidate['trial_id'], batch_id=campaign,
                                          definition=candidate['definition_sha256'],
                                          qualification=None if nomination is None else nomination.get('qualified'))
                        if candidate.get('v1'):
                            original = candidate['v1']
                            try:
                                frame, base_frame = self._accounts(original['run_id'] + '/' + original['artifact_sha256'])
                                comparison['v1'] = {**metrics(frame.daily_return),
                                                    'base_metrics': metrics(base_frame.daily_return) if base_frame is not None else None,
                                                    'run_id': original['run_id'],
                                                    'artifact_sha256': original['artifact_sha256']}
                            except (OSError, ValueError, KeyError):
                                comparison['v1'] = {'status': 'unavailable'}
                        if nomination and nomination['status'] != 'unavailable':
                            try:
                                frame, base_frame = self._window_account(continuous_window(nomination))
                                self._check_window(continuous_window(nomination), frame)
                                comparison['continuous'] = {**metrics(frame.daily_return),
                                    'base_metrics': metrics(base_frame.daily_return) if base_frame is not None else None}
                            except (OSError, ValueError, KeyError):
                                comparison['continuous'] = {'status': 'unavailable'}
                        item['comparisons'].append(comparison)
                    if item['comparisons']:
                        item['status'] = batch['promotion_status']
                except (OSError, ValueError, KeyError):
                    LOG.warning('R108 %s projection unavailable', route, exc_info=True)
                paths.append(item)
        if any(campaign in indexed for campaign in r108_titles):
            item = dict(id='R108-C', title='R108 C · 固定选强 × 门控', status='状态待核验',
                        conclusion='白盒组合状态及账户证据待接入。', comparisons=[], reports=[])
            try:
                for candidate in r108_combination_finalists(self.installation[1], self.workspace):
                    nomination = self._nomination(R108_COMBINATION, dict(
                        id=candidate['trial_id'], definition=candidate['definition_sha256']))
                    if nomination['status'] == 'unavailable':
                        continue
                    comparison = dict(id=candidate['trial_id'], batch_id=R108_COMBINATION,
                                      definition=candidate['definition_sha256'])
                    if candidate.get('v1'):
                        original = candidate['v1']
                        try:
                            frame, base_frame = self._accounts(original['run_id'] + '/' + original['artifact_sha256'])
                            comparison['v1'] = {**metrics(frame.daily_return),
                                'base_metrics': metrics(base_frame.daily_return) if base_frame is not None else None,
                                'run_id': original['run_id'], 'artifact_sha256': original['artifact_sha256']}
                        except (OSError, ValueError, KeyError):
                            comparison['v1'] = {'status': 'unavailable'}
                    window = continuous_window(nomination)
                    try:
                        frame, _ = self._window_account(window)
                        self._check_window(window, frame)
                        comparison['continuous'] = metrics(frame.daily_return)
                    except (OSError, ValueError, KeyError):
                        comparison['continuous'] = {'status': 'unavailable'}
                    item['comparisons'].append(comparison)
                if item['comparisons']:
                    item.update(status='已核连续账户', conclusion='五个冻结组合完整V1最高21.38%，均未达25%；仅C03普通执行四格交互为正。三个锁定组合连续账户最高23.53%，历史窗口为已暴露复测，实盘点名证据未完成。')
                report = self.workspace / 'reports/blind-oracle-r108-20261211/validation/root-closeout.md'
                if report.is_file():
                    item['reports'].append(dict(title='R108 范围、结论与墙钟验收', path=str(report.relative_to(self.workspace)), text=report.read_text(encoding='utf8')))
            except (OSError, ValueError, KeyError):
                LOG.warning('R108 combination projection unavailable', exc_info=True)
            paths.append(item)
        return dict(title='R107 / R108 研究结论', objective='完整 V1 普通扣费净年化 >25%', paths=paths,
                    note='研究说明不替代账户证据；收益来自已核账表。技术排除不等于收益失败。')

    @staticmethod
    def _check_window(window, frame):
        if (window['vault'] == 'Continuous' or 'account_refs' in window) and (len(frame), frame.index[0], frame.index[-1]) != (
                window['sessions'], window['start'], window['end']):
            raise ValueError('连续账户区间与归档复核不符')

    def _window_account(self, window):
        if 'account_refs' in window:
            refs = window['account_refs']
            frame, base = self._review_account(refs['candidate']), self._review_account(refs['base'])
            if not frame.index.equals(base.index):
                raise ValueError('连续账户与研究基准交易日不匹配')
            return frame, base
        if window['vault'] == 'Continuous':
            return self._accounts(window['receipt'], continuous=True)
        return self._accounts(window['receipt'])

    def curves(self, batch, tid):
        if batch == R108_COMBINATION or batch in R109_ROUTES and batch != 'r109a-aer17-catchup':
            try:
                candidates = (r108_combination_finalists(self.installation[1], self.workspace) if batch == R108_COMBINATION
                              else [c for c in self.r109[1]['finalists'] if c['batch_id'] == batch])
            except (OSError, ValueError, KeyError):
                LOG.warning('账户投影不可用 %s', batch, exc_info=True)
                return dict(locked=False, trial_id=tid, windows=[],
                            nomination=dict(status='unavailable', title='2020 起连续账户点名复核',
                                            summary='归档复核暂不可核验。'))
            candidate = next((r for r in candidates if r['trial_id'] == tid), None)
            if candidate is None:
                raise HTTPException(404, '入围候选不存在')
            nomination = self._nomination(batch, dict(id=tid, definition=candidate['definition_sha256']))
            windows = [] if nomination is None or nomination['status'] == 'unavailable' else [continuous_window(nomination)]
            if candidate.get('windows'):
                windows = [dict(w) for w in candidate['windows']] + windows
            elif candidate.get('v1'):
                original = candidate['v1']
                windows.insert(0, dict(id='v1-' + tid, vault='V1', status='done', diagnostic=False,
                                       receipt=original['run_id'] + '/' + original['artifact_sha256'], **original['window']))
            adapter = R109_ROUTES[batch][2] if batch in R109_ROUTES else 'aer_etf'
            asset_class = 'equity' if adapter == 'trend_mainboard' else 'etf'
        elif batch == ALLOCATION:
            try:
                candidates = allocation_finalists(self.installation[1], self.workspace)
            except (OSError, ValueError, KeyError):
                LOG.warning('Configuration projection unavailable for %s', batch, exc_info=True)
                return dict(locked=False, trial_id=tid, windows=[],
                            nomination=dict(status='unavailable', title='2020 起连续账户点名复核',
                                            summary='归档复核暂不可核验。'))
            candidate = next((r for r in candidates if r['trial_id'] == tid), None)
            if candidate is None:
                raise HTTPException(404, '配置候选不存在')
            nomination = self._nomination(batch, dict(id=tid, definition=candidate['definition_sha256']))
            windows = [] if nomination['status'] == 'unavailable' else [continuous_window(nomination)]
            adapter, asset_class = 'aer_etf', 'etf'
        else:
            state, rows = self._snapshot(batch, curves=True)
            if state['phase'] != 'unsealed':
                return {'locked': True}
            if tid not in state['finalists']:
                raise HTTPException(404, '入围策略不存在')
            candidate = next(r for r in rows if r['id'] == tid)
            nomination = self._nomination(batch, candidate)
            windows = self._windows(batch, candidate, rows, state.get('holm', {}), nomination)
            adapter, asset_class = state['config']['adapter'], state['config']['tags']['asset_class']
        for window in windows:
            if not window['receipt']:
                continue
            try:
                frame, base = self._window_account(window)
                self._check_window(window, frame)
                lines = {'strategy': series(frame)}
                if base is not None:
                    lines['liquidity_base'] = series(base)
                    pair = frame[['daily_return']].assign(base=base.daily_return)
                    annual = (1. + pair).groupby(pair.index.str[:4]).prod()
                    window['annual_excess'] = (annual.daily_return - annual.base).to_dict()
                nav = (1. + frame.daily_return).cumprod()
                lines.update(market_series(adapter, nav, self.store.archive_root, self.benchmarks))
                if window.get('account_refs', {}).get('parent') or (window['vault'] == 'Continuous' and nomination):
                    parent_ref = window.get('account_refs', {}).get('parent')
                    parents = ([parent_ref] if parent_ref else
                               [r for r in nomination.get('account_refs', []) if r['role'] == 'parent' and r['scenario'] == 'normal'])
                    if parents:
                        parent = self._review_account(parents[0])
                        self._check_window(window, parent)
                        if not parent.index.equals(frame.index):
                            raise ValueError('连续账户与父策略交易日不匹配')
                        lines['parent'] = series(parent)
                window['series'] = lines
            except (OSError, ValueError, KeyError):
                LOG.warning('Blind account readback unavailable for %s', window['id'], exc_info=True)
                window['error'] = '账户账表暂不可核验'
        info = lane_info(adapter, asset_class)
        result = dict(locked=False, trial_id=tid, benchmarks=LABELS, benchmark_groups=GROUPS,
                      default_benchmarks=info['default_benchmarks'], windows=windows)
        if any('parent' in w.get('series', {}) for w in windows):
            control_name = '同日、相近流动性的普通股票' if batch == 'r109c-mainboard-reopening' else '精确父策略'
            result.update(benchmarks=dict(LABELS, parent=control_name),
                          benchmark_groups=dict(GROUPS, research=['parent']))
        if nomination is not None:
            result['nomination'] = nomination
        return result
