"""Observe the existing daily-signal service and broker-sync evidence, read only."""
from datetime import datetime, timezone
import json
import urllib.request

from quant_research.adapters.central import CentralStore
from .lookahead import LIVE_AUDIT_NOTES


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
