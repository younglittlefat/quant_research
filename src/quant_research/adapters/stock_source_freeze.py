"""Build an auditable SH/SZ daily source and measure the R94 universe without accounts."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

import numpy as np
import pandas as pd

from .central import CentralStore, artifact_file_identity
from .etf_source_freeze import put
from .stock_source_capture import ALIASES, DAILY, END, FIELDS, START, a_share, master, read_pages

ORIGINAL = {v[0]: k for k, v in ALIASES.items()}
CDR_NOTICE = 'https://www.sse.com.cn/disclosure/listedinfo/announcement/c/new/2026-10-27/689009_20261027_GCOE.pdf'
RULES = {
    'star': ('20190722', 200, 1, 'https://edu.sse.com.cn/tib/ysptj/c/4863748.shtml'),
    'chinext': (START, 100, 100, 'https://investor.szse.cn/knowledge/stock/chinext/t20200729_580056.html'),
    'main': (START, 100, 100, 'https://docs.static.szse.cn/www/lawrules/rule/repeal/rules/W020230217564423808793.pdf'),
}


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def parquet(frame):
    return frame.to_parquet(index=False, engine='pyarrow', compression='zstd')


def market_asof(packet, session):
    """Expose the session's economic facts without later tickers, lifecycle ends or vintage audit columns."""
    frame = pd.read_parquet(BytesIO(packet.read('market/'+session[:6]+'.parquet')),
                            filters=[('trade_date','==',session), ('listed','==',True)])
    return frame.drop(columns=[c for c in frame if c.endswith('_source_code')])


def actions_asof(packet, session):
    """Known implemented rights, one row per identical entitlement even if alias publication dates differ."""
    rows = pd.read_parquet(BytesIO(packet.read('implemented_dividends.parquet')))
    if rows.empty:
        return rows
    known = rows.loc[rows.imp_ann_date < session].copy()
    # A later vendor ticker is retrospective shorthand. Never use it before its own activation.
    for old, (new, effective, _, _) in ALIASES.items():
        if session < effective:
            known = known.loc[~((known.entity_id == old) & (known.source_code == new))]
    entitlements = ['entity_id','end_date','record_date','ex_date','pay_date','div_listdate',
                    'cash_div_tax','stk_bo_rate','stk_co_rate','stk_div']
    known['historical_code'] = [code == active_code(key, date) for key,date,code in
                                zip(known.entity_id, known.imp_ann_date, known.source_code)]
    known = known.sort_values(['historical_code','imp_ann_date'], ascending=[False,True], kind='stable')
    identity = known[entitlements].copy()
    rates = ['cash_div_tax','stk_bo_rate','stk_co_rate','stk_div']
    identity[rates] = identity[rates].astype(float).fillna(0.)
    return known.loc[~identity.duplicated()].drop(columns='historical_code')


def entity(code):
    return ORIGINAL.get(code, code)


def active_code(key, date):
    change = ALIASES.get(key)
    return change[0] if change and date >= change[1] else key


def board(code):
    if code.startswith(('688', '689')):
        return 'star'
    return 'chinext' if code.startswith('30') else 'main'


def ordinary_share(code):
    # SSE reserved 689 for STAR depositary receipts. Keep both the evidence and board lot metadata.
    return a_share(code) and not (code.endswith('.SH') and code.startswith('689'))


def alive(date, listing, delisting):
    return bool(listing and listing <= date and (not delisting or date < delisting))


def limit_state(up, down, proven_exempt):
    # An exchange-proven IPO exemption overrides vendor indicative/sentinel prices.
    placeholder = (down == .01) & np.isin(up, (99999.999, 100000., 999999.999, 1000000.))
    native = np.isfinite(up) & np.isfinite(down) & (down > 0) & (up > down) & ~placeholder
    return np.where(proven_exempt, 'unrestricted', np.where(native, 'native', 'missing'))


def name_state(rows, sessions):
    """0 normal, 1 risk warning, -1 unknown. Calendar-date announcements become usable next session."""
    state = np.full(len(sessions), -1, dtype=np.int8)
    for row in sorted(rows, key=lambda r: (r['start_date'] or '', r['ann_date'] or '')):
        if not row['start_date'] or not row['ann_date'] or not row['name']:
            continue
        start = max(bisect_left(sessions, row['start_date']), bisect_right(sessions, row['ann_date']))
        stop = bisect_right(sessions, row['end_date']) if row['end_date'] else len(sessions)
        label = row['name'].upper().replace(' ', '')
        state[start:stop] = int(label.startswith(('ST', '*ST', 'SST', 'S*ST', 'PT')))
    return state


def membership(amounts, eligible_today):
    """Amounts are in CNY. Only confirmed full-day halts are represented as zero."""
    observed = np.isfinite(amounts).all(axis=0) & ((amounts > 0).sum(axis=0) >= 18)
    base = eligible_today & observed
    medians = np.median(amounts, axis=0)
    threshold = float(np.quantile(medians[base], .2, method='linear')) if base.any() else None
    selected = base & (medians >= max(20_000_000, threshold)) if threshold is not None else base
    return selected, medians, threshold


def implemented(row, cutoff):
    if row['div_proc'] != '实施' or not row['imp_ann_date'] or row['imp_ann_date'] >= cutoff:
        return False
    return any((row[k] or 0) > 0 for k in ('cash_div_tax', 'stk_bo_rate', 'stk_co_rate', 'stk_div'))


def records(path):
    for page, rows in read_pages(path):
        for row in rows:
            yield dict(row, source_ref=path.name+'/'+page['member'], vintage_id=page['sha256'])


def corporate_actions(paths, cutoff):
    # Keep distinct announced versions. Aliased copies of identical facts share one economic row.
    actions, counts = {}, Counter()
    for path in paths:
        for row in records(path):
            counts['provider_rows'] += 1
            if row['div_proc'] == '实施' and not row['imp_ann_date']:
                counts['implementation_without_announcement_all_history'] += 1
            dates = [row[k] for k in ('imp_ann_date','record_date','ex_date','pay_date','div_listdate') if row[k]]
            if not implemented(row, cutoff) or max(dates) < START:
                continue
            vendor_code = row.pop('ts_code')
            key = entity(vendor_code)
            ref, vintage = row.pop('source_ref'), row.pop('vintage_id')
            # Alias histories give different proposal dates for the very same implemented right.
            # The implementation notice, fiscal period, settlement terms and rates identify it.
            signature = (key, tuple(row[k] for k in ('end_date','imp_ann_date','record_date','ex_date','pay_date',
                'div_listdate')), tuple(row[k] or 0 for k in ('cash_div_tax','stk_bo_rate','stk_co_rate','stk_div')))
            action = dict(entity_id=key, **row, known_at=row['imp_ann_date'],
                source_code=vendor_code, source_ref='dividend/'+ref, vintage_id=vintage)
            if signature in actions:
                counts['identical_copies'] += 1
                if vendor_code == active_code(key, row['imp_ann_date']):
                    actions[signature] = action
                continue
            actions[signature] = action
            for leg, amount, settlement in [('cash','cash_div_tax','pay_date'), ('bonus','stk_bo_rate','div_listdate'),
                                            ('conversion','stk_co_rate','div_listdate')]:
                if (row[amount] or 0) > 0:
                    counts[leg] += 1
                    for field in ('record_date','ex_date',settlement):
                        if not row[field]:
                            counts[leg+'_missing_'+field] += 1
    rights = defaultdict(list)
    for row in actions.values():
        rights[row['entity_id'], row['imp_ann_date'], row['record_date'], row['ex_date']].append(row)
    for versions in rights.values():
        for row in versions:
            row['overlapping_implementation'] = len(versions) > 1
        if len(versions) > 1:
            counts['overlapping_implementation_groups'] += 1
            counts['overlapping_implementation_rows'] += len(versions)
    return list(actions.values()), dict(counts)


def day_tables(path, date):
    """Verify original response bytes and pagination before deriving any columns."""
    tables = defaultdict(list)
    manifest = []
    offsets = Counter()
    with ZipFile(path) as z:
        for page in json.loads(z.read('pages.json')):
            api = page['api']
            raw = z.read(page['member'])
            if sha256(raw).hexdigest() != page['sha256'] or len(raw) != page['bytes']:
                raise ValueError(f'{path.name}: invalid raw page')
            data = json.loads(raw)['data']
            if (page['params']['trade_date'] != date or page['params']['offset'] != offsets[api]
                    or data['fields'] != FIELDS[api].split(',') or len(data['items']) != page['rows']):
                raise ValueError(f'{path.name}: invalid {api} manifest')
            offsets[api] += page['rows']
            tables[api].extend(data['items'])
            manifest.append(page)
    if set(tables) != set(DAILY) or not tables['daily'] or not tables['stk_limit'] or not tables['daily_basic'] or not tables['adj_factor']:
        raise ValueError(f'{date} incomplete cross-section')
    return tables, manifest


def by_entity(rows, api, date, alias_audit):
    """Prefer the ticker actually in force. Authoritative alias proof permits supplemental fields."""
    result = {}
    for row in rows:
        code = row[0]
        if not a_share(code):
            continue
        key = entity(code)
        previous = result.get(key)
        if previous is not None:
            if previous[0] == code:
                raise ValueError(f'{api} duplicate {code} {date}')
            alias_audit[key][api+'_overlap'] += 1
            if previous[2:] != row[2:]:
                alias_audit[key][api+'_different_values'] += 1
            if code != active_code(key, date):
                continue
        result[key] = row
    return result


def halt_rows(rows):
    groups = defaultdict(set)
    for code, _, timing, kind in rows:
        if a_share(code):
            groups[entity(code)].add((kind, timing or ''))
    return groups


def halt_state(events, has_bar):
    if not events:
        return 'no_event'
    if all(kind == 'R' for kind, _ in events):
        return 'resumption' if not any(t for _, t in events) else 'timed_resumption'
    if events == {('S','')} and not has_bar:
        return 'full_day'
    return 'timed_halt' if any(t for _, t in events) else 'uncertain_halt'


class Coverage:
    def __init__(self, stocks, sessions, prior_sessions, names, ipo):
        self.stocks = {entity(code): row for code, row in stocks.items()}
        self.keys = sorted(self.stocks)
        self.columns = pd.Index(self.keys, name='entity_id')
        self.positions = {key: i for i, key in enumerate(self.keys)}
        self.ordinary = np.array([ordinary_share(k) for k in self.keys])
        self.lot_min = np.array([RULES[board(k)][1] for k in self.keys], dtype=np.int16)
        self.lot_step = np.array([RULES[board(k)][2] for k in self.keys], dtype=np.int16)
        self.sessions = sessions
        full = prior_sessions + sessions
        self.list_index = np.array([bisect_left(full, self.stocks[k]['list_date'] or '99999999')-len(prior_sessions) for k in self.keys])
        self.delist_index = np.array([bisect_left(sessions, self.stocks[k]['delist_date'] or '99999999') for k in self.keys])
        self.is_delisted = np.array([self.stocks[k]['list_status'] == 'D' for k in self.keys])
        self.ipo_rule = np.array([self.stocks[k]['list_date'] in ipo.get(k, ()) and self.stocks[k]['list_date'] >=
            {'star':'20190722', 'chinext':'20200824', 'main':'20230410'}[board(k)] for k in self.keys])
        self.names = np.column_stack([name_state(names.get(k, []), sessions) for k in self.keys])
        self.winddown = defaultdict(list)
        for key in self.keys:
            for row in names.get(key, []):
                date, ann = row['start_date'], row['ann_date']
                if row.get('change_reason') == '退市整理期' and date and date >= '20210101' and ann and ann < date:
                    self.winddown[date].append(self.positions[key])
        self.amounts = np.full((20,len(self.keys)), np.nan)
        self.streak = np.zeros(len(self.keys), dtype=int)
        self.annual = defaultdict(Counter)
        self.delisted_admitted = defaultdict(set)
        self.listed_by_year = defaultdict(set)
        self.quoted_by_year = defaultdict(set)
        self.widths = []
        self.warmup = {}
        self.unmatched = {}
        self.alias_audit = defaultdict(Counter)
        self.bar_counts = Counter()
        self.samples = defaultdict(dict)
        self.outside_life = defaultdict(Counter)
        self.no_bar = Counter()
        self.action_unknown = np.zeros(self.names.shape, dtype=bool)

    def restrict_unverified_actions(self, actions):
        """From public implementation onward, unresolved settlement terms cannot certify pool eligibility."""
        periods = defaultdict(list)
        for row in actions:
            periods[row['entity_id'], row['end_date']].append(row)
            if row['overlapping_implementation'] and row['entity_id'] in self.positions:
                # An aggregate implementation and its components can share both record and ex date.
                # The rates cannot be summed. Retain the disputed right through its settlement.
                settlement = max(row[k] or '' for k in ('record_date','ex_date','pay_date','div_listdate'))
                start = bisect_right(self.sessions, row['imp_ann_date'])
                stop = bisect_right(self.sessions, settlement) if settlement else len(self.sessions)
                self.action_unknown[start:stop, self.positions[row['entity_id']]] = True
        for (key, _), versions in periods.items():
            if key not in self.positions:
                continue
            notices = defaultdict(list)
            for row in versions:
                notices[row['imp_ann_date']].append(row)
            dates = sorted(notices)
            for idx, date in enumerate(dates):
                if any(self.incomplete_terms(row) for row in notices[date]):
                    start = bisect_right(self.sessions, date)
                    stop = bisect_right(self.sessions, dates[idx+1]) if idx+1 < len(dates) else len(self.sessions)
                    self.action_unknown[start:stop, self.positions[key]] = True

    @staticmethod
    def incomplete_terms(row):
        shares = any((row[k] or 0) > 0 for k in ('stk_div','stk_bo_rate','stk_co_rate'))
        required = ['record_date','ex_date']
        if shares:
            required.append('div_listdate')
        if (row['cash_div_tax'] or 0) > 0:
            required.append('pay_date')
        breakdown_missing = shares and not (row['stk_co_rate'] or row['stk_bo_rate'])
        return breakdown_missing or any(not row[field] for field in required)

    def frame(self, i, tables, source_pages):
        date = self.sessions[i]
        year = date[:4]
        annual = self.annual[year]
        bar_rows = by_entity(tables['daily'], 'daily', date, self.alias_audit)
        for row in tables['daily']:
            code = row[0]
            if not a_share(code):
                annual['excluded_raw_daily_other_venue_type'] += 1
                continue
            self.bar_counts[code] += 1
            if entity(code) not in self.positions:
                detail = self.unmatched.setdefault(code, dict(first=date, last=date, days=0,
                    source_ref='days/'+date+'.zip/'+source_pages[0]['member'], vintage_id=source_pages[0]['sha256'],
                    known_at=source_pages[0]['fetched_at']))
                detail.update(last=date, days=detail['days']+1)
        frame = pd.DataFrame(index=self.columns)
        for api in ('daily','adj_factor','stk_limit','daily_basic'):
            rows = bar_rows if api == 'daily' else by_entity(tables[api], api, date, self.alias_audit)
            values = pd.DataFrame.from_dict(rows, orient='index', columns=FIELDS[api].split(','))
            if not values.empty and not values['trade_date'].eq(date).all():
                raise ValueError(f'{api} outside {date}')
            values = values.drop(columns=['trade_date']).rename(columns={'ts_code':api+'_source_code'})
            if api == 'stk_limit':
                values = values.rename(columns={'pre_close':'limit_pre_close'})
            frame = frame.join(values)
        has_bar = frame.daily_source_code.notna().to_numpy()
        historical = (i >= self.list_index) & (i < self.delist_index)
        self.listed_by_year[year].update(self.columns[historical & self.ordinary])
        self.quoted_by_year[year].update(self.columns[has_bar & historical & self.ordinary])
        annual['before_listing_or_after_delisting_bars'] += int((has_bar & ~historical).sum())
        annual['roster_without_bar_days'] += int((historical & ~has_bar).sum())
        self.no_bar.update(self.columns[historical & ~has_bar])
        for key in self.columns[has_bar & ~historical]:
            self.outside_life[key][year] += 1
        risk = self.names[i].copy()
        # stock_st is a positive list. Its absence cannot prove normality for an unconfirmed name.
        risk_codes = {entity(r[0]) for r in tables['stock_st'] if a_share(r[0]) and r[3] == 'ST'}
        risk_positions = [self.positions[k] for k in risk_codes if k in self.positions]
        annual['stock_st_only_positive_days'] += int((risk[risk_positions] != 1).sum())
        risk[risk_positions] = 1
        groups = halt_rows(tables['suspend_d'])
        halts = np.full(len(frame), 'no_event', dtype=object)
        for key, events in groups.items():
            if key in self.positions:
                pos = self.positions[key]
                halts[pos] = halt_state(events, has_bar[pos])
        age = i - self.list_index + 1
        ipo_exempt = self.ipo_rule & (age >= 1) & (age <= 5)
        unrestricted = ipo_exempt.copy()
        unrestricted[self.winddown[date]] = True
        bands = limit_state(frame.up_limit.to_numpy(float), frame.down_limit.to_numpy(float), unrestricted)
        counted = historical & has_bar & self.ordinary
        annual['excluded_cdr_bars'] += int((historical & has_bar & ~self.ordinary).sum())
        annual['bar_days'] += int(counted.sum())
        for state in ('native','unrestricted','missing'):
            mask = counted & (bands == state)
            annual[state] += int(mask.sum())
            if mask.any() and state not in self.samples[year]:
                j = np.flatnonzero(mask)[0]
                self.samples[year][state] = [date, active_code(self.keys[j], date)]
        annual['st_unknown_on_bar'] += int((counted & (risk < 0)).sum())
        annual['daily_basic_missing_on_bar'] += int((counted & (frame.turnover_rate.isna() | frame.circ_mv.isna()).to_numpy()).sum())
        annual['factor_missing_on_bar'] += int((counted & ~frame.adj_factor.gt(0).to_numpy()).sum())
        action_known = ~self.action_unknown[i]
        annual['unresolved_action_on_bar'] += int((counted & ~action_known).sum())
        amounts = frame.amount.to_numpy(float) * 1000
        amounts[~historical] = np.nan
        amounts[historical & (halts == 'full_day')] = 0
        self.amounts[i % 20] = amounts
        close = frame.close.gt(0).to_numpy()
        valid = counted & close & frame.vol.gt(0).to_numpy() & (amounts > 0)
        selected, medians, threshold = membership(self.amounts, valid & action_known & (age >= 100) & (risk == 0) &
            np.isin(halts, ['no_event','resumption']))
        self.streak = np.where(counted & close, self.streak + 1, 0)
        if date == '20150105':
            self.warmup = {str(n): {'all':int((self.streak >= n).sum()), 'in_pool':int((selected & (self.streak >= n)).sum())} for n in (121,253)}
        self.widths.append(dict(trade_date=date, eligible=int(selected.sum()), q20_cny=threshold))
        self.delisted_admitted[year].update(self.columns[selected & self.is_delisted])
        annual['post_delist_admissions'] += int((selected & (i >= self.delist_index)).sum())
        frame['trade_date'] = date
        frame['ticker'] = [active_code(k,date) for k in self.keys]
        frame['min_buy_qty'] = self.lot_min
        frame['buy_qty_step'] = self.lot_step
        frame['listed'] = historical
        frame['ordinary_share'] = self.ordinary
        frame['limit_state'] = bands
        frame['limit_evidence'] = np.where(ipo_exempt, 'ipo_first_five', np.where(unrestricted, 'winddown_first', bands))
        frame['st_state'] = risk
        frame['suspend_state'] = halts
        frame['median_amount20_cny'] = medians
        frame['eligible'] = selected
        frame['action_terms_known'] = action_known
        return frame.loc[historical | has_bar].reset_index()


def finish_directory(coverage):
    directory = []
    for key in coverage.keys:
        row = coverage.stocks[key]
        rule = board(key)
        common = dict(entity_id=key, board=rule, security_type='ordinary_share' if ordinary_share(key) else 'CDR',
            lot_min=RULES[rule][1], lot_step=RULES[rule][2],
            rule_valid_from=RULES[rule][0], rule_source=RULES[rule][3], listing=row['list_date'],
            delisting_exclusive=row['delist_date'], snapshot_status=row['list_status'], identity_state='reconciled')
        interval = dict(ticker=key, valid_from=row['list_date'], valid_to=row['delist_date'],
            known_at=row['known_at'], vintage_id=row['vintage_id'], source_ref=row['source_ref'])
        if key in ALIASES:
            new, effective, ref, digest = ALIASES[key]
            directory.append(dict(common, **dict(interval, valid_to=effective)))
            interval.update(ticker=new, valid_from=effective, known_at=ref.split('/')[0], vintage_id=digest,
                source_ref='notices/'+ref.split('/')[1])
        directory.append(dict(common, **interval))
    for code, rec in sorted(coverage.unmatched.items()):
        directory.append(dict(entity_id=code, ticker=code, identity_state='unresolved_daily_only',
            valid_from=None, valid_to=None, **rec))
    return directory


def build(raw, package):
    stocks, sessions = master(raw/'master.zip')
    calendars = defaultdict(list)
    for r in records(raw/'prior_calendar.zip'):
        calendars[r['exchange']].append(r['cal_date'])
    prior = sorted(calendars['SSE'])
    if prior != sorted(calendars['SZSE']) or len(set(prior)) != len(prior) or len(prior) < 100:
        raise ValueError('invalid prior sessions for listing age')
    names = defaultdict(list)
    for row in records(raw/'namechange.zip'):
        names[entity(row['ts_code'])].append(row)
    ipo = defaultdict(set)
    for row in records(raw/'new_share.zip'):
        if row['issue_date'] and row['ipo_date'] and row['ipo_date'] < row['issue_date']:
            ipo[entity(row['ts_code'])].add(row['issue_date'])
    coverage = Coverage(stocks, sessions, prior, names, ipo)
    paths = sorted((raw/'dividend').glob('*.zip'))
    actions, completeness = corporate_actions(paths, END)
    coverage.restrict_unverified_actions(actions)
    raw_inventory, members = {}, {}
    package.parent.mkdir(parents=True, exist_ok=True)
    tmp = package.with_suffix('.partial')
    if package.exists():
        raise FileExistsError(package)
    with ZipFile(tmp, 'w', allowZip64=True) as z:
        def write(name, data):
            members[name] = dict(sha256=sha256(data).hexdigest(), bytes=len(data))
            put(z, name, data, ZIP_STORED if name.endswith(('.zip','.parquet','.PDF')) else 8)

        def include(path):
            name = path.relative_to(raw).as_posix()
            data = path.read_bytes()
            write('raw/'+name, data)
            raw_inventory[name] = members['raw/'+name]

        for name in ('master.zip','prior_calendar.zip','new_share.zip','namechange.zip'):
            include(raw/name)
        for _, _, ref, digest in ALIASES.values():
            path = raw/'notices'/ref.split('/')[1]
            include(path)
            if raw_inventory['notices/'+path.name]['sha256'] != digest:
                raise ValueError(f'notice mismatch {ref}')
        monthly = []
        raw_rows = Counter()
        retries = Counter()
        timings = []
        for i, date in enumerate(sessions):
            path = raw/'days'/(date+'.zip')
            include(path)
            tables, pages = day_tables(path, date)
            for p in pages:
                raw_rows[p['api']] += p['rows']
                retries[p['api']] += len(p['retry_errors'])
            monthly.append(coverage.frame(i, tables, pages))
            for row in tables['suspend_d']:
                if a_share(row[0]):
                    timings.append(row)
            if i+1 == len(sessions) or sessions[i+1][:6] != date[:6]:
                write('market/'+date[:6]+'.parquet', parquet(pd.concat(monthly, ignore_index=True)))
                monthly.clear()
        write('suspensions.parquet', parquet(pd.DataFrame(timings, columns=FIELDS['suspend_d'].split(','))))
        div_codes = sorted(set(stocks) | set(coverage.bar_counts))
        if {p.stem for p in paths} != set(div_codes):
            raise ValueError('dividend captures differ from full outer identity union')
        for path in paths:
            include(path)
        write('implemented_dividends.parquet', parquet(pd.DataFrame(actions)))
        widths = pd.DataFrame(coverage.widths)
        write('pool_width.parquet', parquet(widths))
        annual = {}
        for year, group in widths.groupby(widths.trade_date.str[:4]):
            counts = coverage.annual[year]
            if counts['post_delist_admissions']:
                raise ValueError(f'post-delisting membership {year}')
            annual[year] = dict(counts, sessions=len(group), min=int(group.eligible.min()),
                median=float(group.eligible.median()), max=int(group.eligible.max()),
                listed_entities=len(coverage.listed_by_year[year]), quoted_entities=len(coverage.quoted_by_year[year]),
                future_delisted_in_pool=len(coverage.delisted_admitted[year]), delisted_in_calendar_year_in_pool=sum(
                    coverage.stocks[k]['delist_date'][:4] == year for k in coverage.delisted_admitted[year]))
        directory = finish_directory(coverage)
        quoted = set.union(*coverage.quoted_by_year.values())
        reconciliation = dict(aliases={k:dict(new_code=v[0], effective=v[1], notice='https://static.cninfo.com.cn/finalpage/'+v[2],
            notice_sha256=v[3], old_code_daily_rows=coverage.bar_counts[k], new_code_daily_rows=coverage.bar_counts[v[0]],
            **coverage.alias_audit[k]) for k,v in ALIASES.items()}, daily_only_unresolved=coverage.unmatched,
            quoted_outside_listing=dict(coverage.outside_life), active_roster_missing_bar_days=dict(coverage.no_bar),
            no_quotes_entire_window=[k for k in coverage.keys if k not in quoted and ordinary_share(k)])
        write('directory.json', encoded(directory))
        write('identity_reconciliation.json', encoded(reconciliation))
        write('raw_inventory.json', encoded(raw_inventory))
        metadata = dict(schema='qr-stock-source-v1', start=START, cutoff=END, calendar='SSE == SZSE', sessions=len(sessions),
            roster_entities=len(stocks), roster_status=dict(Counter(r['list_status'] for r in stocks.values())),
            ordinary_share_entities=int(coverage.ordinary.sum()), excluded_cdr_source=CDR_NOTICE,
            raw_a_share_daily_codes=len(coverage.bar_counts), raw_members=len(raw_inventory),
            annual=annual, warmup_20150105=coverage.warmup, native_limit_samples=coverage.samples,
            corporate_actions=completeness, implemented_versions=len(actions), raw_daily_endpoint_rows=dict(raw_rows),
            ipo_rules={'star':['20190722',RULES['star'][3]], 'chinext':['20200824',RULES['chinext'][3]],
                'main_sz':['20230410',RULES['main'][3]], 'main_sh':['20230410',
                'https://www.sse.com.cn/disclosure/listedinfo/announcement/c/new/2023-04-07/603125_20230407_KFWF.pdf']},
            daily_page_retries=dict(retries), unresolved_codes=sorted(coverage.unmatched),
            clock={'raw_vintage':'pages.json fetched_at UTC, SHA-256 and page parameters for every response',
                   'directory':'retrospective identity evidence only. valid_to and delisting are exclusive. Market listed flag is session specific.',
                   'daily':'local close, available for next session. No historical vendor revision timestamps available.',
                   'name':'announcement strictly before formation date and effective interval inclusive. Risk-positive daily list overrides. -1 unknown, 0 normal, 1 risk.',
                   'actions':'only positive implemented versions with imp_ann_date strictly before cutoff. For formation require imp_ann_date < t. Record, ex, payment and tradability are separate event clocks.',
                   'limit':'IPO exemption needs new_share.issue_date == listing and board-specific rule in force. Post-2020 delisting reform: previously announced wind-down first session is exempt. Unconfirmed sentinel pairs are missing. See https://edu.sse.com.cn/tips/risk2/c/5717423.shtml and SZSE rule 3.3.15.',
                   'amount':'daily amount thousands CNY, median_amount20_cny CNY, turnover_rate percent, circ_mv ten-thousands CNY, vol lots.',
                   'halt':'full_day requires S with blank timing, no R and no bar. All timed/ambiguous S and timed R excluded on formation day. Original intervals in suspensions.parquet.',
                   'identity':'entity_id is stable. Historical ticker in ticker. *_source_code is vendor evidence only.',
                   'pool':'100 listed sessions inclusive, actual positive close/volume/amount, normal confirmed name, no known suspension. A positive implementation with unresolved required settlement dates or undocumented share breakdown restricts membership from publication. Past 20 market days all amounts known and >=18 positive. Compare against max(CNY 20m, linear P20 of pre-threshold medians).'},
            limitations=['Provider snapshot has historical economic dates but no complete history of corrections or original publication times.',
                         'Unproven no-limit days remain missing. Native price observations and no-limit evidence are distinct.',
                         'Only dividend cash, bonus and conversion announcements are in the action table. Merger consideration, rights issues and delisting compensation require additional terms.',
                         'A closing bar does not certify opening auction availability. Keep timed/ambiguous events separate.',
                         '2013 calendar is used only for listing age. No prices before 2014 are used for warmup.'])
        write('metadata.json', encoded(metadata))
        put(z, 'member_hashes.json', encoded(members))
    tmp.replace(package)
    return metadata


def archive(package, restored):
    identity = artifact_file_identity(package)
    store = CentralStore()
    ref = store.freeze_tree(package.parent, expected_files={package.name:identity}, io_workers=1)
    store.restore_tree(ref['sha256'], restored)
    if artifact_file_identity(restored/package.name) != identity:
        raise ValueError('CAS readback differs')
    with ZipFile(restored/package.name) as z:
        hashes = json.loads(z.read('member_hashes.json'))
        if sorted(z.namelist()) != sorted([*hashes,'member_hashes.json']):
            raise ValueError('incomplete packet inventory')
        for name, expected in hashes.items():
            data = z.read(name)
            if len(data) != expected['bytes'] or sha256(data).hexdigest() != expected['sha256']:
                raise ValueError(f'restored member differs {name}')
    return dict(package=identity, bundle_sha256=ref['sha256'], uri=ref['uri'], members_verified=len(hashes),
        manifest_bytes=(package.parent/'artifact_bundle.json').stat().st_size)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', type=Path)
    parser.add_argument('package', type=Path)
    parser.add_argument('restored', type=Path)
    parser.add_argument('--archive-existing', action='store_true', help='resume NAS publication of a completed packet')
    args = parser.parse_args()
    if not args.archive_existing:
        build(args.raw, args.package)
    print(json.dumps(archive(args.package, args.restored), indent=2))
