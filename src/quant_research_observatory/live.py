"""Observe the existing daily-signal service and broker-sync evidence, read only."""
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import urllib.request

from quant_research.adapters.central import CentralStore
from .lookahead import LIVE_AUDIT_NOTES

_LANE_LABELS = {
    'bank_dividend': 'A 股现金分红',
    'a_share_dividend_income': 'A 股现金分红',
    'bank_fire_cashflow': 'FIRE 现金流',
    'adaptive_etf_rotation': '自适应 ETF 轮动',
    'trend_following': '趋势跟随',
    'equity_market_neutral': '股票市场中性',
    'financial_sector_tactical_allocation': '金融板块战术配置',
}

_REPAIRED_LEDGER_SOURCE = 'reports/live-repaired-ledgers-20261208/summary.json'


def compute_live_twr(rows):
    """Compute capital-flow-adjusted Time-Weighted Return (TWR) curve and risk stats.

    Each item in `rows` is a dict with keys:
      as_of_date, total_value, initial_capital, cash (optional),
      ledger_trade_count (optional), metadata_json (optional dict or JSON str).
    """
    by_date = {}
    for row in rows or []:
        date = str(row.get('as_of_date') or '')[:10]
        val = row.get('total_value')
        init_cap = row.get('initial_capital')
        if not date or val is None or init_cap is None:
            continue
        val_f = float(val)
        init_f = float(init_cap)
        if val_f <= 100.0 or init_f <= 0.0:
            continue
        by_date[date] = {
            'as_of_date': date,
            'total_value': val_f,
            'initial_capital': init_f,
            'cash': float(row['cash']) if row.get('cash') is not None else None,
            'ledger_trade_count': row.get('ledger_trade_count'),
            'metadata_json': row.get('metadata_json'),
        }
    dates = sorted(by_date.keys())
    if not dates:
        return {
            'status': 'no_series',
            'start_date': None,
            'end_date': None,
            'trading_days': 0,
            'total_return': None,
            'annual_return': None,
            'max_drawdown': None,
            'annual_volatility': None,
            'sharpe': None,
            'capital_flows': [],
            'nav_series': [],
            'annualization_note': '暂无可用逐日实盘净值记录',
        }

    # Extract capital_flows from latest snapshot metadata (cumulative flow list)
    latest_meta_raw = by_date[dates[-1]].get('metadata_json')
    if isinstance(latest_meta_raw, str):
        try:
            latest_meta = json.loads(latest_meta_raw) if latest_meta_raw else {}
        except Exception:
            latest_meta = {}
    elif isinstance(latest_meta_raw, dict):
        latest_meta = latest_meta_raw
    else:
        latest_meta = {}

    flows_by_date = {}
    flow_records = []
    seen_flow_ids = set()
    for fl in latest_meta.get('capital_flows') or []:
        if not isinstance(fl, dict):
            continue
        fid = fl.get('flow_id')
        if fid and fid in seen_flow_ids:
            continue
        if fid:
            seen_flow_ids.add(fid)
        ed = str(fl.get('effective_date') or '')[:10]
        amt = float(fl.get('amount') or 0.0)
        if ed and amt != 0.0:
            flows_by_date[ed] = flows_by_date.get(ed, 0.0) + amt
            flow_records.append({
                'effective_date': ed,
                'amount': amt,
                'flow_id': fid,
            })

    init_cap = by_date[dates[0]]['initial_capital']
    nav = 1.0
    peak = 1.0
    mdd = 0.0
    prev_v = init_cap
    daily_rets = []
    nav_series = []

    for d in dates:
        v = by_date[d]['total_value']
        flow = flows_by_date.get(d, 0.0)
        denom = prev_v + flow
        ret = (v / denom - 1.0) if denom > 0 else 0.0
        nav *= (1.0 + ret)
        if nav > peak:
            peak = nav
        dd = (nav / peak - 1.0) if peak > 0 else 0.0
        if dd < mdd:
            mdd = dd
        daily_rets.append(ret)
        nav_series.append({
            'date': d,
            'nav': round(nav, 6),
            'equity': round(v, 2),
            'drawdown': round(dd, 6),
        })
        prev_v = v

    n_days = len(dates)
    total_return = nav - 1.0
    annual_return = None
    annual_volatility = None
    sharpe = None
    annualization_note = '按 252 交易日年化（已按资金流水做时间加权 TWR 调整）'

    if n_days >= 20:
        annual_return = (nav ** (252.0 / n_days) - 1.0) if nav > 0 else -1.0
        mean_r = sum(daily_rets) / n_days
        var_r = sum((x - mean_r) ** 2 for x in daily_rets) / (n_days - 1)
        std_r = math.sqrt(var_r) if var_r > 0 else 0.0
        annual_volatility = std_r * math.sqrt(252.0)
        sharpe = (mean_r / std_r * math.sqrt(252.0)) if std_r > 0 else None
    else:
        annualization_note = f'实盘仅 {n_days} 个交易日（不足 20 日），年化收益/波动/Sharpe 不做外推'

    return {
        'status': 'available',
        'start_date': dates[0],
        'end_date': dates[-1],
        'trading_days': n_days,
        'total_return': total_return,
        'annual_return': annual_return,
        'max_drawdown': mdd,
        'annual_volatility': annual_volatility,
        'sharpe': sharpe,
        'capital_flows': flow_records,
        'nav_series': nav_series,
        'annualization_note': annualization_note,
    }


def _repaired_bt(metrics, *, window, basis, caveat=None):
    if not isinstance(metrics, dict) or metrics.get('annual_return') is None:
        return None
    return {
        'window': window,
        'sessions': metrics.get('sessions'),
        'annual_return': metrics.get('annual_return'),
        'total_return': metrics.get('total_return'),
        'max_drawdown': metrics.get('max_drawdown'),
        'annual_volatility': metrics.get('annual_volatility'),
        'sharpe': metrics.get('sharpe'),
        'basis': basis,
        'caveat': caveat,
        'debiased_repaired': True,
        'source': _REPAIRED_LEDGER_SOURCE,
    }


def _load_live_backtest_audit(workspace=None):
    """Load repaired live ledgers and the frozen continuous scorecards for shadow strategies."""
    root = Path(workspace) if workspace else Path(__file__).resolve().parents[2]
    audit_path = root / 'reports' / 'live-deployed-strategies-audit-20261208' / 'summary.json'
    repaired_path = root / 'reports' / 'live-repaired-ledgers-20261208' / 'summary.json'

    audit_data = {}
    if audit_path.exists():
        try:
            audit_data = json.loads(audit_path.read_text(encoding='utf-8'))
        except Exception:
            audit_data = {}

    repaired = {}
    if repaired_path.exists():
        try:
            repaired = json.loads(repaired_path.read_text(encoding='utf-8'))
        except Exception:
            repaired = {}

    accounts = repaired.get('accounts') or {}
    etf_cells = repaired.get('etf_repaired_cells') or {}
    repaired_bt = {}

    # 1. Bank 2-stock repaired ledger (prefer latest 2026-12-07 full span, else 2025-12-31)
    bank_acc = accounts.get('bank') or {}
    bank_2026 = ((bank_acc.get('2026-12-07') or {}).get('two_banks') or {}).get('normal')
    bank_2025 = ((bank_acc.get('2025-12-31') or {}).get('two_banks') or {}).get('normal')
    bank_m = bank_2026 or bank_2025
    if isinstance(bank_m, dict):
        b_win = f"{bank_m.get('start', '2022-01-04')} — {bank_m.get('end', '2026-12-07')}"
        repaired_bt['bank_income_v2_equal_weight'] = _repaired_bt(
            bank_m,
            window=b_win,
            basis='去前视修订 · 两股真实账（前收折百股、月末净额再平衡）',
            caveat='缺2019 PIT名册（2022起）',
        )

    # 2. FIRE I9A3 PreOpenV2 repaired clock (strictly `candidate`, never `archived_clock`)
    fire_m = (((accounts.get('fire-prevclose') or {}).get('2026-09-30') or {}).get('candidate') or {}).get('normal')
    if isinstance(fire_m, dict):
        f_win = f"{fire_m.get('start', '2020-01-02')} — {fire_m.get('end', '2026-09-30')}"
        repaired_bt['bank_fire_i9a3_exdiv_reentry_margin_veto'] = _repaired_bt(
            fire_m,
            window=f_win,
            basis='去前视修订 · PreOpenV2 前收定股（剔除开盘查全天量）',
        )

    # 3. ETF Top1 purged labels + repaired clock (strictly `top1_purged_and_clock_fixed`)
    top1_m = (etf_cells.get('top1_purged_and_clock_fixed') or {}).get('normal')
    if isinstance(top1_m, dict):
        repaired_bt['adaptive_etf_rotation_top1'] = _repaired_bt(
            top1_m,
            window='2020-01-02 — 2026-09-30',
            basis='去前视修订 · 逐日截断清洗未到期标签 + 修订开盘时钟',
        )

    # 4. AER228-05 purged labels + repaired clock (strictly `aer228_purged_and_clock_fixed`)
    aer_m = (etf_cells.get('aer228_purged_and_clock_fixed') or {}).get('normal')
    if isinstance(aer_m, dict):
        repaired_bt['aer228_05_gold_bond'] = _repaired_bt(
            aer_m,
            window='2020-01-02 — 2026-09-30',
            basis='去前视修订 · 逐日截断清洗未到期标签 + 修订开盘时钟',
        )

    # 5. T43 opening: only include when repaired report explicitly certifies zero-delta paired guard
    t43_cert = repaired.get('t43_opening')
    if isinstance(t43_cert, dict) and t43_cert:
        t43_audit_m = (((audit_data.get('strategies') or {}).get('t43_crossasset_opening') or {})
                       .get('metrics_and_diagnostics') or {}).get('metrics')
        if isinstance(t43_audit_m, dict):
            repaired_bt['t43_crossasset_opening'] = _repaired_bt(
                t43_audit_m,
                window='2020-01-02 — 2026-09-30',
                basis='去前视修订 · 96对开盘守卫账本逐笔复核零差额',
            )

    for report, roles in (('42f5b1855fb743cf92b3026089d89c32', {'TS99-01', 'TS99-04'}),
                          ('719aa7013ca248c19aeab476eb9ef2aa', {'TS102-01'})):
        path = Path('reports') / f'research-{report}' / 'scorecard.json'
        if (root / path).exists():
            for row in json.loads((root / path).read_text(encoding='utf-8'))['accounts']:
                if row['role'] in roles and (row['cohort'], row['scenario']) == ('continuous_2020', 'normal'):
                    metrics = row['metrics']
                    sid = 'trend_mainboard_' + row['role'].lower().replace('-', '_') + '_shadow'
                    repaired_bt[sid] = {**_repaired_bt(metrics, window='2020-01-02 — 2026-12-07',
                                                       basis='冻结连续账户，年化采用日历 CAGR'),
                                        'annual_return': metrics['calendar_cagr'], 'source': path.as_posix()}

    for report, trial, key in (
        ('blind-oracle-r105-20261210/r105d-aer17-regime-offense', '62b1fc04e0684ad5ae0657a2494c4205', '2a089478'),
        ('blind-oracle-r106-20261211/r106d-aer17-trend-cash', 'feca49e41a39402e844372659aabb11c', '2c2adbc5'),
    ):
        path = root / 'reports' / report / 'summary.json'
        if path.exists():
            row = next(t for t in json.loads(path.read_bytes())['trials'] if t['trial_id'] == trial)
            cell = next(a for a in row['accounts'] if a['role'] == 'candidate' and a['scenario'] == 'normal')
            m = dict(annual_return=cell['cagr_252'],total_return=cell['net_return'],max_drawdown=cell['max_drawdown'],sessions=cell['sessions'])
            repaired_bt['blind_etf_'+key+'_shadow'] = {
                **_repaired_bt(m,window='2018-01-02 — 2024-12-31',basis='黑盒冻结 V1 · 已暴露历史，非影子收益'),
                'debiased_repaired': False, 'caveat': '历史选择偏差保留；尚无实盘替代资格',
                'source': path.as_posix(),
            }

    all_sids = set((audit_data.get('strategies') or {}).keys()) | set(repaired_bt.keys())
    out = {}
    for sid in all_sids:
        entry = (audit_data.get('strategies') or {}).get(sid) or {}
        out[sid] = {
            'backtest': repaired_bt.get(sid),
            'recommendation': entry.get('recommendation'),
            'hard_lookahead_severity': entry.get('hard_lookahead_severity'),
            'selection_risk': entry.get('selection_risk'),
        }
    return out


def fetch_live_daily(store=None, service_url='http://127.0.0.1:8000', workspace=None):
    """Fetch dedicated view for currently active daily-trading strategies:
    both historical backtest return/risk and live-since-deployment return/risk (TWR).
    """
    base = service_url.rstrip('/')
    overview_data = None
    try:
        with urllib.request.urlopen(urllib.request.Request(base + '/api/daily-signals/strategy-overview'), timeout=8) as resp:
            overview_data = json.load(resp)
    except Exception:
        overview_data = None

    raw_strategies = []
    if isinstance(overview_data, dict) and overview_data.get('strategies'):
        raw_strategies = overview_data['strategies']
    else:
        # Graceful fallback to /api/daily-signals/config
        try:
            with urllib.request.urlopen(urllib.request.Request(base + '/api/daily-signals/config'), timeout=8) as resp:
                cfg = json.load(resp)
            raw_strategies = [s for s in cfg.get('strategies', []) if s.get('enabled')]
        except Exception as exc:
            return {
                'status': 'unavailable',
                'label': '每日实盘信号服务暂不可读',
                'generated_at': datetime.now(timezone.utc).isoformat(),
                'error': type(exc).__name__,
                'strategies': [],
                'shadow_strategies': [],
                'summary': {},
            }

    audit_map = _load_live_backtest_audit(workspace)
    active_ids = [s['strategy_id'] for s in raw_strategies if s.get('enabled', True)]

    snapshots_by_sid = {sid: [] for sid in active_ids}
    db_error = None
    if active_ids:
        store = store or CentralStore()
        try:
            sources = [(s['strategy_id'], 'ths_portfolio_sync') for s in raw_strategies if s.get('enabled', True)
                       and (s.get('signal_level') != 'research_shadow_signal'
                            or s.get('engine_id') not in ('trend_mainboard_shadow_daily_signal', 'blind_etf_shadow_daily_signal'))]
            sources.extend((s['strategy_id'], 'research_shadow_ledger') for s in raw_strategies
                           if s.get('enabled', True) and s.get('signal_level') == 'research_shadow_signal')
            placeholders = ','.join(['(%s,%s)'] * len(sources))
            sql = (
                'SELECT strategy_id, source, as_of_date, cash, total_value, initial_capital, '
                'ledger_trade_count, metadata_json '
                'FROM daily_signal_portfolio_snapshot '
                f"WHERE (strategy_id, source) IN ({placeholders}) "
                'AND total_value IS NOT NULL AND total_value > 100 '
                'AND initial_capital IS NOT NULL AND initial_capital > 0 '
                'ORDER BY strategy_id ASC, as_of_date ASC, updated_at ASC, id ASC'
            )
            with store.connection() as con, con.cursor() as cur:
                cur.execute(sql, tuple(value for pair in sources for value in pair))
                cols = [c[0] for c in cur.description]
                paper = {}
                for row in cur.fetchall():
                    rec = dict(zip(cols, row))
                    ledgers = paper if rec['source'] == 'research_shadow_ledger' else snapshots_by_sid
                    ledgers.setdefault(rec['strategy_id'], []).append(rec)
                snapshots_by_sid.update(paper)
        except Exception as exc:
            db_error = type(exc).__name__

    strategies = []
    shadow_strategies = []
    for entry in raw_strategies:
        if not entry.get('enabled', True):
            continue
        sid = entry['strategy_id']
        level = entry.get('signal_level', 'unknown')
        lp = entry.get('live_performance') or {}
        latest_run = (entry.get('latest_signal') or {}).get('latest_run') or {}
        twr = compute_live_twr(snapshots_by_sid.get(sid) or [])
        audit_entry = audit_map.get(sid) or {}
        audit_note = LIVE_AUDIT_NOTES.get(sid)

        contributed = lp.get('contributed_capital')
        total_val = lp.get('total_value')
        if contributed is None and twr['nav_series']:
            init_c = snapshots_by_sid[sid][0].get('initial_capital')
            flow_sum = sum(f['amount'] for f in twr['capital_flows'])
            contributed = float(init_c) + flow_sum if init_c is not None else None
        if total_val is None and twr['nav_series']:
            total_val = twr['nav_series'][-1]['equity']
        pnl = (float(total_val) - float(contributed)) if (total_val is not None and contributed is not None) else None

        # Prefer TWR total return when series exists, fall back to strategy-overview live_return_pct
        live_total_ret = twr['total_return']
        if live_total_ret is None and lp.get('live_return_pct') is not None:
            live_total_ret = float(lp['live_return_pct']) / 100.0

        lane_id = entry.get('lane_id')
        item = {
            'strategy_id': sid,
            'name': entry.get('display_name') or sid,
            'lane_id': lane_id,
            'lane_name': _LANE_LABELS.get(lane_id, lane_id or '未分类'),
            'signal_level': level,
            'enabled': bool(entry.get('enabled', True)),
            'latest_signal': {
                'as_of_date': latest_run.get('as_of_date'),
                'status': latest_run.get('status'),
                'order_count': latest_run.get('order_count'),
                'target_symbol_count': latest_run.get('target_symbol_count'),
                'finished_at': latest_run.get('finished_at'),
            },
            'backtest': audit_entry.get('backtest'),
            'live': {
                'status': twr['status'] if twr['status'] == 'available' else (lp.get('status') or 'unavailable'),
                'start_date': twr['start_date'],
                'as_of_date': lp.get('as_of_date') or twr['end_date'],
                'trading_days': twr['trading_days'],
                'initial_capital': lp.get('initial_capital'),
                'contributed_capital': contributed,
                'total_value': total_val,
                'pnl': pnl,
                'cash': lp.get('cash'),
                'cash_weight_pct': lp.get('cash_weight_pct'),
                'invested_weight_pct': lp.get('invested_weight_pct'),
                'holding_count': lp.get('holding_count'),
                'ledger_trade_count': lp.get('ledger_trade_count'),
                'holdings': lp.get('holdings') or [],
                'total_return': live_total_ret,
                'annual_return': twr['annual_return'],
                'max_drawdown': twr['max_drawdown'],
                'annual_volatility': twr['annual_volatility'],
                'sharpe': twr['sharpe'],
                'capital_flows': twr['capital_flows'],
                'annualization_note': twr['annualization_note'],
                'nav_series': twr['nav_series'],
            },
            'audit': audit_note or {
                'status': 'unchecked',
                'badge': audit_entry.get('recommendation') or '待核验',
                'recommendation': audit_entry.get('recommendation'),
                'reason': audit_entry.get('selection_risk') or '',
                'report': 'reports/live-deployed-strategies-audit-20261208/README.md',
            },
            'recommendation': audit_entry.get('recommendation'),
            'hard_lookahead_severity': audit_entry.get('hard_lookahead_severity'),
        }
        if level == 'research_shadow_signal':
            shadow_strategies.append(item)
        else:
            strategies.append(item)

    total_contrib = sum(float(s['live']['contributed_capital']) for s in strategies if s['live'].get('contributed_capital') is not None)
    total_equity = sum(float(s['live']['total_value']) for s in strategies if s['live'].get('total_value') is not None)
    total_pnl = total_equity - total_contrib if total_contrib > 0 else None
    fix_cnt = sum(1 for s in strategies if s.get('recommendation') == 'FIX_OR_REPLACE')
    keep_cnt = sum(1 for s in strategies if s.get('recommendation') == 'KEEP_WITH_MONITORING')

    return {
        'status': 'available' if not db_error else 'partial',
        'label': '每日实盘交易策略 · 历史回测与实盘对比',
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'db_error': db_error,
        'summary': {
            'active_count': len(strategies),
            'shadow_count': len(shadow_strategies),
            'total_contributed_capital': round(total_contrib, 2),
            'total_equity': round(total_equity, 2),
            'total_pnl': round(total_pnl, 2) if total_pnl is not None else None,
            'total_pnl_pct': (total_pnl / total_contrib) if (total_pnl is not None and total_contrib > 0) else None,
            'fix_or_replace_count': fix_cnt,
            'keep_monitoring_count': keep_cnt,
        },
        'strategies': strategies,
        'shadow_strategies': shadow_strategies,
        'evidence': '实时读取每日信号服务 (/api/daily-signals/strategy-overview) + NAS MySQL 同花顺同步账本逐日快照 (TWR 资金加权) + 2026-12-08 去前视修订重测账本 (reports/live-repaired-ledgers-20261208/summary.json)。',
    }


def classify_live(config, portfolio=None, execution=None):
    portfolio, execution = portfolio or {}, execution or {}
    mode = config.get('signal_level', 'unknown')
    confirmed = bool(portfolio.get('source') == 'ths_portfolio_sync'
                     and portfolio.get('ledger_scope') == config['strategy_id']
                     and (portfolio.get('ledger_trade_count') or 0) > 0)
    if mode == 'research_shadow_signal':
        status, label = 'shadow', '研究影子信号'
    elif confirmed and config.get('enabled'):
        status, label = 'live_evidence', '启用 · 有实盘账本证据'
    elif confirmed:
        status, label = 'historical_live', '有历史实盘证据 · 当前停用'
    elif config.get('enabled'):
        status, label = 'configured', '已启用 · 实盘成交未证实'
    else:
        status, label = 'disabled', '未启用'
    return {'status': status, 'label': label, 'mode': mode, 'confirmed_trade_history': confirmed,
            'execution_status': execution.get('status'),
            'execution_attempted': (bool(execution['execution_attempted'])
                                    if execution.get('execution_attempted') is not None else None),
            'note': '启用、生成信号、提交订单及实际成交分别记录；有历史成交不代表今天已成交。'}


def fetch_live(store=None, service_url='http://127.0.0.1:8000'):
    # This URL is deployment configuration, never a request-supplied proxy target.
    request = urllib.request.Request(service_url.rstrip('/')+'/api/daily-signals/config')
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            config = json.load(response)
    except Exception as exc:
        return {'status': 'unavailable', 'label': '每日信号服务暂不可读', 'strategies': [],
                'evidence': '未将研究Base推断为实盘策略。', 'error': type(exc).__name__,
                'generated_at': datetime.now(timezone.utc).isoformat()}
    store = store or CentralStore()
    def query(cur, sql):
        cur.execute(sql)
        keys = [col[0] for col in cur.description]
        return [dict(zip(keys, row)) for row in cur.fetchall()]
    try:
        with store.connection() as con, con.cursor() as cur:
            portfolios = query(cur, 'SELECT strategy_id,as_of_date,source,ledger_scope,ledger_trade_count,'
                               'cash,total_value,initial_capital,updated_at FROM daily_signal_portfolio_snapshot '
                               'WHERE is_current=1 AND strategy_id IS NOT NULL ORDER BY updated_at')
            signals = query(cur, 'SELECT strategy_id,run_id,as_of_date,trade_date,status,order_count,finished_at '
                            'FROM (SELECT strategy_id,run_id,as_of_date,trade_date,status,order_count,finished_at,'
                            'ROW_NUMBER() OVER(PARTITION BY strategy_id ORDER BY updated_at DESC,id DESC) rn '
                            'FROM daily_signal_run) x WHERE rn=1')
            executions = query(cur, 'SELECT strategy_id,status,execution_attempted,updated_at FROM '
                               '(SELECT strategy_id,status,execution_attempted,updated_at,'
                               'ROW_NUMBER() OVER(PARTITION BY strategy_id ORDER BY updated_at DESC,id DESC) rn '
                               'FROM daily_signal_auto_trade_strategy_result) x WHERE rn=1')
            fills = query(cur, 'SELECT strategy_id,COUNT(*) filled_orders,MAX(updated_at) last_fill_record_at '
                          'FROM daily_signal_auto_trade_order WHERE filled_shares>0 GROUP BY strategy_id')
        portfolio = {v['strategy_id']: v for v in portfolios}
        signal = {v['strategy_id']: v for v in signals}
        execution = {v['strategy_id']: v for v in executions}
        fill = {v['strategy_id']: v for v in fills}
        rows = []
        for entry in config.get('strategies', []):
            sid = entry['strategy_id']; p = portfolio.get(sid, {}); s = signal.get(sid, {})
            state = classify_live(entry, p, execution.get(sid))
            rows.append({'strategy_id': sid, 'name': entry.get('display_name', sid),
                         'lane_id': entry.get('lane_id'), 'enabled': bool(entry.get('enabled')),
                         'engine_id': entry.get('engine_id'), **state,
                         'last_signal_date': s.get('as_of_date'), 'signal_status': s.get('status'),
                         'last_signal_order_count': s.get('order_count'),
                         'last_signal_run_id': s.get('run_id'), 'portfolio_date': p.get('as_of_date'),
                         'ledger_trade_count': p.get('ledger_trade_count'),
                         'last_execution_date': str(execution.get(sid, {}).get('updated_at') or '') or None,
                         'confirmed_filled_orders': fill.get(sid, {}).get('filled_orders'),
                         'last_fill_record_at': str(fill.get(sid, {}).get('last_fill_record_at') or '') or None,
                         'equity': float(p['total_value']) if p.get('total_value') is not None else None,
                         'evidence': 'daily_signal配置 / 最新signal run / ths_portfolio_sync策略账本 / 自动交易回执',
                         'research_verdict': entry.get('research_verdict'),
                         'audit': LIVE_AUDIT_NOTES.get(sid)})
        return {'status': 'available', 'label': '每日信号与实盘证据', 'strategies': rows,
                'generated_at': datetime.now(timezone.utc).isoformat(),
                'evidence': '现有每日信号服务 + NAS MySQL的信号、策略账本及成交回执；只读。'}
    except Exception as exc:
        return {'status': 'partial', 'label': '仅取得信号配置，实盘证据不可读',
                'generated_at': datetime.now(timezone.utc).isoformat(), 'error': type(exc).__name__,
                'evidence': '数据库读取失败，没有把未知实盘状态填成未交易。',
                'strategies': [{'strategy_id': e['strategy_id'], 'name': e.get('display_name'),
                                'lane_id': e.get('lane_id'), 'enabled': e.get('enabled'),
                                'status': 'unknown', 'label': '实盘状态未知',
                                'mode': e.get('signal_level')} for e in config.get('strategies', [])]}
