"""Reusable, same-calendar RMB market references from the existing price store."""
from collections import OrderedDict
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import threading
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.core.evaluation import metrics
from .benchmark_evidence import MANIFEST_PATH, load_benchmark_evidence


CATALOG = [
    dict(id='treasury', code='511010.SH', name='5年国债 ETF', category='国债参考',
         description='国泰上证5年期国债ETF；存在久期与价格波动，不等同无风险利率。',
         source_url='https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-03-19/511010_20260319_W8OE.pdf'),
    dict(id='csi300', code='510300.SH', name='沪深300 ETF', category='股票参考',
         description='华泰柏瑞沪深300ETF，人民币市场收益参考。',
         source_url='https://star.sse.com.cn/assortment/fund/list/etfinfo/basic/index.shtml?FUNDID=510300'),
    dict(id='nasdaq100', code='513100.SH', name='纳斯达克100 ETF', category='股票参考',
         description='国泰纳斯达克100ETF；人民币交易价格含汇率及QDII溢价影响。',
         source_url='https://www.sse.com.cn/disclosure/fund/etflist/detail.shtml?fundid=513100'),
]
METHOD = ('同一交易日历的复权收盘价参考，首日收盘归一化为1；252会话年化，'
          '不含投资者交易佣金或整手约束；冻结快照截止日前采用已留存供应商复权因子，'
          '其后新交易日沿用 MySQL 日更复权因子。'
          '仅公告证实的停牌日沿用前一有效复权价格作持有估值，不视为成交价；'
          '其余缺价不补，不用于替换原研究Base或原科学判定。')


class BenchmarkStore:
    def __init__(self, store=None):
        self.store = store or CentralStore()
        self._lock = threading.RLock()
        self._prices = {}
        self._marks = {}
        self._cache = OrderedDict()
        self._evidence = None
        self._evidence_checked_at = 0.
        self.source = {'status': 'loading', 'generated_at': None, 'revision': None}

    def refresh(self):
        """One bounded query; database credentials never leave CentralStore."""
        codes = tuple(x['code'] for x in CATALOG)
        with self.store.connection() as con, con.cursor() as cur:
            cur.execute('SELECT ts_code,trade_date,close_price,adj_factor FROM instrument_daily '
                        'WHERE data_type=%s AND ts_code IN (%s,%s,%s) ORDER BY ts_code,trade_date',
                        ('etf', *codes))
            rows = cur.fetchall()
        revision = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
        if (self._evidence is None or self._evidence['source']['source_revision'] != revision
                or time.monotonic() - self._evidence_checked_at >= 3600):
            # Only fully verified objects enter this single-version cache.
            evidence = load_benchmark_evidence(self.store)
            self._evidence = evidence
            self._evidence_checked_at = time.monotonic()
        self.load_rows(rows, evidence=self._evidence, extend_from_db=True)

    def load_rows(self, rows, *, evidence=None, extend_from_db=False):
        prices, seen, serial = {}, set(), []
        observed_quotes = set()
        evidence_end = {
            code: max(fmap)
            for code, fmap in (evidence or {}).get('factors', {}).items()
            if fmap
        }
        for code, date, close, factor in rows:
            day = pd.Timestamp(str(date)).strftime('%Y-%m-%d')
            if (code, day) in seen:
                raise ValueError('Duplicate benchmark session')
            seen.add((code, day))
            serial.append([code, day, str(close), str(factor)])
            if close is not None and np.isfinite(float(close)) and float(close) > 0:
                observed_quotes.add((code, day))
            if evidence is not None:
                end_day = evidence_end.get(code)
                if extend_from_db and end_day is not None and day > end_day:
                    # Days strictly after the frozen evidence cutoff use daily MySQL adj_factor.
                    pass
                else:
                    # Never mix rounded historic DB factors within the frozen evidence window.
                    factor = evidence['factors'].get(code, {}).get(day)
            if close is None or factor is None:
                continue
            if float(close) <= 0 or float(factor) <= 0:
                continue
            value = float(close) * float(factor)
            if not np.isfinite(value) or value <= 0:
                continue
            prices.setdefault(code, {})[day] = value
        marks = {}
        for code, declarations in (evidence or {}).get('halts', {}).items():
            for day, declaration in declarations.items():
                if (code, day) in observed_quotes:
                    raise ValueError('Observed quote contradicts declared non-trading session')
                previous = declaration['previous_session']
                if previous in prices.get(code, {}):
                    prices[code][day] = prices[code][previous]
                    marks.setdefault(code, {})[day] = declaration
        evidence_source = (evidence or {}).get('source', {})
        revision = hashlib.sha256(json.dumps([serial, evidence_source.get('source_revision'), bool(extend_from_db)],
                                             separators=(',', ':')).encode()).hexdigest()
        with self._lock:
            self._prices = prices
            self._marks = marks
            if self.source.get('revision') != revision:
                self._cache.clear()
            self.source = dict(status='available', revision=revision,
                               generated_at=datetime.now(timezone.utc).isoformat(),
                               database_table='instrument_daily', row_count=len(serial),
                               factor_evidence=evidence_source,
                               last_dates={code: max(values) for code, values in prices.items() if values})

    def for_dates(self, dates):
        days = tuple(pd.Timestamp(day).strftime('%Y-%m-%d') for day in dates)
        if len(days) < 2 or len(set(days)) != len(days) or tuple(sorted(days)) != days:
            return {'items': [], 'nav': [], 'status': 'unavailable',
                    'reason': '需要至少两个不重复、递增的真实策略交易日。', 'method': METHOD}
        with self._lock:
            key = (self.source['revision'], days)
            if key in self._cache:
                self._cache.move_to_end(key)
                return deepcopy(self._cache[key])
            items, curves = [], {}
            for entry in CATALOG:
                prices = self._prices.get(entry['code'], {})
                absent = [d for d in days if d not in prices]
                item = {**entry, 'window': {'start': days[0], 'end': days[-1]}, 'sessions': len(days),
                        'method': METHOD, 'source_revision': self.source['revision']}
                marked = [d for d in days if d in self._marks.get(entry['code'], {})]
                item['valuation_only_dates'] = marked
                if days[0] in marked:
                    item.update(status='unavailable', metrics=None, missing_sessions=0,
                                reason='首日处于公告停牌，不能以持有估值作为可买入收盘价。')
                elif absent:
                    item.update(status='unavailable', metrics=None, missing_sessions=len(absent),
                                reason='同周期行情或复权因子不完整；未补值。', missing_dates=absent[:8])
                else:
                    values = np.asarray([prices[d] for d in days], dtype=float)
                    returns = np.r_[0., values[1:]/values[:-1]-1.]
                    item.update(status='available', metrics=metrics(pd.Series(returns)), missing_sessions=0)
                    if marked:
                        item['valuation_note'] = '公告停牌日仅按前一有效复权价格估值：' + '、'.join(marked)
                    curves[entry['id']] = values / values[0]
                items.append(item)
            result = {'items': items, 'nav': [{'date': day, **{name: float(v[i]) for name, v in curves.items()}}
                                             for i, day in enumerate(days)],
                      'status': 'available' if len(curves) == len(CATALOG) else 'partial',
                      'method': METHOD, 'source': dict(self.source)}
            self._cache[key] = result
            while len(self._cache) > 256:
                self._cache.popitem(last=False)
            return deepcopy(result)

    def for_window(self, start, end):
        """Use CSI300's actual sessions only when a strategy account calendar is unavailable."""
        with self._lock:
            dates = sorted(d for d in self._prices.get('510300.SH', {}) if start <= d <= end)
        return self.for_dates(dates)
