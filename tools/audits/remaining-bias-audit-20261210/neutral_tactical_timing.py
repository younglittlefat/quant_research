"""Read current EMN/FSTA results and perturb their archived order-sizing kernels.

Run from the repository with PYTHONPATH=src and the backtesting interpreter.
Reads the two frozen scope.json files, verifies history and writes each timing.json.
Only executes isolated expressions and reads frozen inputs and accounts.
"""

import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from quant_research.adapters.storage import Snapshot
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.historical_replacement import read_active_replacement
from quant_research_observatory.data import ObservatoryData


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LANES = ('equity_market_neutral', 'financial_sector_tactical_allocation')
CASH = 'markets/cash_account.py'
BOOK = 'markets/book.py'
UNITS = 'markets/trading_units.py'
WEIGHT = 'markets/weight_account.py'
SHARED_DATA = Path('D:/bt_shared_data/quant_research')
SNAPSHOTS = (
    SHARED_DATA / 'round6-emn-snapshots-v1/stocks',
    SHARED_DATA / 'period-coverage-20261006/emn/snapshot/stocks',
    SHARED_DATA / 'period-coverage-20261006/fsta-native/fsta',
    SHARED_DATA / 'period-coverage-20261006/fsta-legacy/snapshot/fsta',
    REPO / 'artifacts/snapshots-fsta-v4/fsta',
)
INITIAL_ATTEMPTS = {
    LANES[0]: {'completed_cells_without_proof': 744, 'blocked_cells': 2, 'error': 'StopIteration',
               'cause': '审计器误把嵌套在 if/elif 中的原定量分支当作 requests 循环的直接子节点。',
               'fix': '按 requests.items() 和 AST 后代关系定位原分支；全量重跑。'},
    LANES[1]: {'completed_cells_without_proof': 445, 'blocked_cells': 6, 'error': 'ArrowInvalid',
               'cause': '审计器误要求公开净值表含内部 cash_before；修订探针又误把归一净值 1 当 CNY。',
               'fix': '用首单前净值 1、全现金及计划的冻结本金核空仓，再复算真实份额；全量重跑。'},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def equal(left, right):
    return math.isclose(left, right, rel_tol=1e-10, abs_tol=1e-7)


def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if value is pd.NaT or isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, np.generic):
        return clean(value.item())
    return value


def read_blob(reader, ref):
    raw = reader.resolve_ref(ref).read_bytes()
    require(sha256(raw).hexdigest() == ref['sha256'] and len(raw) == ref.get('bytes', len(raw)),
            '冻结引用字节或 SHA256 不一致')
    return raw


def json_ref(reader, ref):
    return json.loads(read_blob(reader, ref))


@cache
def git_sources(path):
    relative = 'src/quant_research/' + path
    revisions = subprocess.check_output(['git', 'log', '--all', '--format=%H', '--', relative],
                                        cwd=REPO, text=True).splitlines()
    sources = {}
    for commit in revisions:
        item = subprocess.run(['git', 'show', f'{commit}:{relative}'], cwd=REPO, capture_output=True)
        if item.returncode == 0:
            sources[sha256(item.stdout).hexdigest()] = (item.stdout, commit)
    return sources


@cache
def source(reader, path, digest):
    raw, commit = git_sources(path).get(digest, (None, None))
    if raw is None:
        raw = read_blob(reader, {'path': path, 'sha256': digest})
    return ast.parse(raw), {'path': 'src/quant_research/' + path, 'sha256': digest,
                            'bytes': len(raw), 'git_commit': commit}


def assigned(node, name):
    return isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)


def function(tree, name):
    return next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)


def compile_nodes(nodes, path):
    return compile(ast.Module(body=nodes, type_ignores=[]), path, 'exec')


@cache
def cash_kernel(reader, engine_sha, book_sha, units_sha):
    engine, engine_ref = source(reader, CASH, engine_sha)
    book, book_ref = source(reader, BOOK, book_sha)
    units, units_ref = source(reader, UNITS, units_sha)
    replay = function(engine, 'replay')
    branch = next(n for n in ast.walk(replay) if isinstance(n, ast.If)
                  and any(assigned(x, 'allocation') for x in n.orelse)
                  and any(assigned(x, 'target') for x in n.orelse))
    loop = next(n for n in ast.walk(replay) if isinstance(n, ast.For)
                and ast.unparse(n.iter) == 'requests.items()' and branch in ast.walk(n))
    price = next(n for n in loop.body if assigned(n, 'price'))
    investable = next(n for n in ast.walk(replay) if assigned(n, 'investable'))
    require(ast.unparse(price.value) == "quote['open']", '未证实冻结定量价字段为 open')
    ns = {'math': math, 'np': np, 'pd': pd}
    exec(compile_nodes(units.body, units_ref['path']), ns)
    exec(compile_nodes([function(engine, 'transaction_cost')], engine_ref['path']), ns)
    blocker = function(book, 'execution_block')
    volume_reads = [n.lineno for n in ast.walk(blocker) if isinstance(n, ast.Subscript)
                    and ast.unparse(n.slice) == "'volume'"]
    return compile_nodes([investable, *branch.orelse], engine_ref['path']), ns, {
        'engine': engine_ref, 'market': book_ref, 'trading_units': units_ref,
        'source_lines': {'opening': price.lineno, 'request': branch.orelse[0].lineno,
                         'full_session_volume': volume_reads}}


@cache
def weight_kernel(reader, digest):
    tree, ref = source(reader, WEIGHT, digest)
    replay = function(tree, 'simulate_weight_target_portfolio')
    nav = next(n for n in ast.walk(replay) if assigned(n, 'open_nav'))
    quote = next(n for n in ast.walk(replay) if assigned(n, 'open_price')
                 and ast.unparse(n.value) == 'float(open_marks[symbol])')
    request = next(n for n in ast.walk(replay) if assigned(n, 'quantity')
                   and 'target_weight' in ast.unparse(n.value) and 'open_nav / open_price' in ast.unparse(n.value))
    scale = next(n for n in ast.walk(replay) if assigned(n, 'buy_scale'))
    buy_cash = next(n for n in ast.walk(replay) if assigned(n, 'buy_cash_required'))
    order = next(n for n in ast.walk(replay) if isinstance(n, ast.Call) and ast.unparse(n.func) == 'FrozenOrder'
                 and any(k.arg == 'requested_price' and ast.unparse(k.value) == 'open_price' for k in n.keywords))
    return (compile_nodes([nav, quote, request, buy_cash, scale], ref['path']),
            {'engine': ref, 'source_lines': {'opening_nav': nav.lineno, 'opening': quote.lineno,
                                             'request': request.lineno, 'order': order.lineno}})


def read_table(reader, manifest, refs, label, columns=None):
    ref = refs[label]
    spec = manifest['tables'][label]
    require(ref['sha256'] == spec['sha256'], f'{label} 与候选清单摘要不同')
    parquet = pq.read_table(BytesIO(read_blob(reader, ref)), columns=columns, use_threads=False)
    require(parquet.num_rows == spec['rows'], f'{label} 与候选清单行数不同')
    return parquet.to_pandas(use_threads=False)


def account_tables(reader, row, account, verified_account=None):
    root = Path(row['account_root']) / 'accounts' / account['account_id']
    manifest_ref = (verified_account['manifest_ref'] if verified_account else
                    {'path': str(root / 'manifest.json'), 'sha256': account['manifest_sha256']})
    manifest = json_ref(reader, manifest_ref)
    require(manifest_ref['sha256'] == account['manifest_sha256'] and manifest['identity'] == account['identity']
            and canonical_hash(account['identity']) == account['account_id'], '候选账户身份或摘要不同')
    refs = verified_account['tables'] if verified_account else {
        name: {'path': str(root / spec['file']), 'sha256': spec['sha256']}
        for name, spec in manifest['tables'].items()}
    return manifest, manifest_ref, refs


def active_history(reader, lane):
    pointers, reviews = {}, defaultdict(list)
    p = reader.store.prefix
    with reader.store.connection() as con, con.cursor() as cur:
        cur.execute(f"""SELECT h.record_key, JSON_EXTRACT(r.body,'$.service_supersessions'),
                     JSON_EXTRACT(r.body,'$.deliveries') FROM {p}head h JOIN {p}record r
                     USING (kind,record_key,revision) WHERE h.kind='research_session'
                     AND h.record_key LIKE %s AND JSON_LENGTH(r.body,'$.service_supersessions')>0""", (lane + '/%',))
        for key, active, deliveries in cur.fetchall():
            for cid, ptr in json.loads(active).items():
                pointers[key, cid] = ptr
            for delivery in json.loads(deliveries):
                identity = key, delivery.get('comparison_id')
                if identity in pointers and delivery['status'] == 'completed' and delivery.get('economic_review_ref'):
                    require(pointers[identity]['result_ref'] == delivery['result_ref'], '中央历史服务指针与交付不一致')
                    reviews[identity].append(delivery['economic_review_ref'])
    return pointers, reviews


def opening_cash(reader, identity, manifest, refs, targets):
    files = identity['computation_files']
    compiled, ns, kernel = cash_kernel(reader, files[CASH], files[BOOK], files[UNITS])
    orders = read_table(reader, manifest, refs, 'orders')
    marks = read_table(reader, manifest, refs, 'accounting', ['trade_date', 'reported_nav', 'cash_before'])
    fill = orders.loc[orders.fill_quantity.gt(0) & orders.old_quantity.eq(0) & orders.reason.eq('frozen_formation')]
    weights = targets.set_index(['formation_date', 'ts_code']).target_weight
    prior_nav = marks.set_index('trade_date').reported_nav.shift(fill_value=identity['initial_cash'])
    samples = []
    for order in fill.itertuples(index=False):
        weight = weights.get((order.formation, order.ts_code))
        if weight is None or not np.isscalar(weight) or weight <= 0 or not order.formation < order.trade_date:
            continue
        ns_order = {'day': order.trade_date, 'code': order.ts_code, 'last_nav': prior_nav.at[order.trade_date],
                    'reserve': 0., 'old': 0, 'request': {'target_weight': weight}, 'cost_multiple': identity['cost'],
                    'execution_units': identity['execution_units'], 'market': SimpleNamespace(stocks={order.ts_code})}
        actual = ns_order | {'price': order.execution_price}
        exec(compiled, ns, actual)
        if actual['delta'] != order.requested_quantity:
            continue
        for alternative in (order.execution_price * 1.04, order.execution_price * .91):
            altered = ns_order | {'price': alternative}
            exec(compiled, ns, altered)
            if altered['delta'] != actual['delta']:
                samples.append({'trade_date': order.trade_date, 'formation_date': order.formation, 'code': order.ts_code,
                                'order_id': order.target_id, 'prior_nav_cny': actual['last_nav'], 'weight': weight,
                                'opening': order.execution_price, 'requested': actual['delta'], 'filled': order.fill_quantity,
                                'counterfactual_opening': alternative, 'counterfactual_requested': altered['delta']})
                break
        if len(samples) >= 3:
            break
    rejected = orders.loc[orders.status.eq('zero_volume') & orders.requested_quantity.fillna(0).ne(0)]
    volume = {'count': len(rejected), 'sample': rejected.iloc[0].to_dict()} if len(rejected) else {'count': 0}
    sells = orders.loc[orders.fill_quantity.lt(0)]
    exposure = {'sell_fill_rows': len(sells), 'sell_fills_beyond_old_quantity': int(
        (sells.old_quantity + sells.fill_quantity).lt(0).sum())}
    return kernel, samples, volume, ['orders', 'accounting'], exposure


def opening_weight(reader, identity, manifest, refs, targets):
    compiled, kernel = weight_kernel(reader, identity['computation_files'][WEIGHT])
    orders = read_table(reader, manifest, refs, 'trade_ledger')
    if orders.empty:
        return kernel, [], None, ['trade_ledger'], None
    first = orders.trade_date.min()
    group = orders.loc[orders.trade_date.eq(first) & orders.initial_execution_date.eq(first) & orders.side.eq('buy')]
    if group.empty or group.formation_date.nunique() != 1:
        return kernel, [], None, ['trade_ledger'], None
    target = targets.loc[targets.formation_date.eq(group.formation_date.iloc[0]) & targets.target_weight.gt(0)]
    require(set(target.ts_code) == set(group.ts_code) and not group.ts_code.duplicated().any(), '首批订单与空仓目标不齐')
    require(first > group.formation_date.iloc[0], '首批交易形成时钟不符')
    prices = group.set_index('ts_code').requested_price.to_dict()
    weights = target.set_index('ts_code').target_weight.to_dict()
    cash = identity['initial_cash']
    daily = read_table(reader, manifest, refs, 'daily_equity')
    earlier = daily.loc[daily.trade_date.lt(first)]
    require(np.allclose(earlier.nav, 1., rtol=0, atol=1e-10) and np.allclose(earlier.cash_weight, 1.),
            '首批账前现金与空仓本金不符')
    if 'cash_before' in daily:
        require(equal(daily.loc[daily.trade_date.eq(first), 'cash_before'].item(), cash), '首批账前现金不同于本金')
    rate = round(20 * identity['cost']) / 10000
    raw_orders = [(symbol, cash * weight / prices[symbol], prices[symbol]) for symbol, weight in weights.items()]
    samples = []
    for order in group.loc[group.fill_quantity.gt(0)].itertuples(index=False):
        if not equal(order.requested_price, order.price):
            continue
        env = {'cash': cash, 'segregated_value': 0., 'positions': {}, 'symbol': order.ts_code,
               'target_weight': weights[order.ts_code], 'open_marks': prices, 'raw_orders': raw_orders,
               'expected_sell_cash': 0., 'policy': SimpleNamespace(cost_rate=rate)}
        exec(compiled, env)
        requested = env['quantity'] * env['buy_scale']
        if not equal(order.requested_quantity, requested):
            continue
        alternative = order.requested_price * 1.04
        altered = env | {'open_marks': prices | {order.ts_code: alternative},
                         'raw_orders': [(code, cash * weights[code] / alternative, alternative) if code == order.ts_code
                                        else (code, qty, price) for code, qty, price in raw_orders]}
        exec(compiled, altered)
        next_request = altered['quantity'] * altered['buy_scale']
        if not equal(next_request, requested):
            samples.append({'trade_date': first, 'formation_date': order.formation_date, 'code': order.ts_code,
                            'order_id': order.order_id, 'cash_before_cny': cash, 'weight': weights[order.ts_code],
                            'opening': order.price, 'requested': requested, 'filled': order.fill_quantity,
                            'counterfactual_opening': alternative, 'counterfactual_requested': next_request,
                            'adjusted_continuous_units': True, 'buy_scale': env['buy_scale']})
        if len(samples) >= 3:
            break
    return kernel, samples, None, ['trade_ledger', 'daily_equity'], None


def signal_clock(target, receipt, lifecycle):
    formation = pd.to_datetime(target.formation_date)
    fields = {}
    for column in ('available_at', 'factor_known_at', 'industry_known_at', 'listed_date'):
        if column in target:
            stamp = pd.to_datetime(target[column], errors='coerce', utc=True)
            day = stamp.dt.tz_convert('Asia/Shanghai').dt.tz_localize(None).dt.normalize()
            later = day.gt(formation) & target.target_weight.gt(0)
            fields[column] = {'date_values': int(day.notna().sum()), 'values_after_formation': int(later.sum()),
                              'example': target.loc[later].iloc[0].to_dict() if later.any() else None}
    positive = target.target_weight.gt(0)
    listed = target.ts_code.map(lifecycle['listed'])
    delisted = target.ts_code.map(lifecycle['delisted'])
    return {'target_rows': len(target), 'formation_dates': int(formation.nunique()), 'time_fields': fields,
            'formation_receipt_rows': len(receipt), 'formation_receipt_columns': list(receipt),
            'industry_column': 'industry' in target or 'subindustry' in target,
            'industry_vintage_present': 'industry_vintage' in target,
            'dated_master_crosscheck': {'source': 'instrument_basic（当前保留的上市和退市事件日期）',
                'positive_rows': int(positive.sum()), 'listing_date_rows': int((positive & listed.notna()).sum()),
                'before_listing_rows': int((positive & formation.lt(listed)).sum()),
                'after_delisting_rows': int((positive & formation.gt(delisted)).sum()),
                'before_delisting_rows': int((positive & formation.lt(delisted)).sum())},
            'limit': '只核冻结目标的已记录日期；子日时钟、首发修订版本与完整同期合格全集需凭输入另证。'}


def dated_lifecycle(reader):
    with reader.store.connection() as con, con.cursor() as cur:
        cur.execute("SELECT ts_code,list_date,delist_date FROM instrument_basic WHERE data_type='stock'")
        master = pd.DataFrame(cur.fetchall(), columns=['code', 'listed', 'delisted']).set_index('code')
    require(master.index.is_unique, '证券主档代码重复')
    return {column: pd.to_datetime(master[column], format='%Y%m%d', errors='coerce')
            for column in ('listed', 'delisted')}


def position_exposure(reader, manifest, refs, targets, exposure):
    positions = read_table(reader, manifest, refs, 'positions', ['position_before', 'position_after'])
    equity = read_table(reader, manifest, refs, 'daily_equity', ['nav_cny', 'cash_cny', 'market_value_cny'])
    gross = targets.groupby('formation_date').target_weight.apply(lambda weights: weights.abs().sum())
    value = equity.market_value_cny / equity.nav_cny
    return exposure | {'position_rows': len(positions), 'negative_target_rows': int(targets.target_weight.lt(0).sum()),
                       'negative_position_rows': int((positions.position_before.lt(0) | positions.position_after.lt(0)).sum()),
                       'max_target_gross': gross.max(), 'max_marked_exposure': value.max(),
                       'marked_exposure_above_one_days': int(value.gt(1 + 1e-9).sum()),
                       'negative_cash_days': int(equity.cash_cny.lt(-1e-6).sum()),
                       'min_cash_cny': equity.cash_cny.min()}


def inspect(reader, lane, row, historical, lifecycle):
    cid, ref = row['comparison_id'], row['result_ref']
    out = {'comparison_id': cid, 'result_sha256': (ref or {}).get('sha256'), 'cohort': row['cohort'],
           'delivery_status': row['status'], 'plan_item': row['item_id'], 'status': 'evidence_limited'}
    try:
        result = json_ref(reader, ref)
        require(result.get('delivery_comparison_id', cid) == cid, '结果绑定其他比较编号')
        out['result_verified'] = True
        if row['status'] == 'blocked':
            out.update(status='blocked', original_reason=result.get('reason'), workload_ref=result.get('workload_ref'))
            return out
        pointers, reviews = historical
        key = row['record_key'], cid
        require(bool(key in pointers) == bool(result.get('service_supersession')), '历史签回与当前中央指针不齐')
        service = None
        if key in pointers:
            result, checked = read_active_replacement(
                pointers[key], result_ref=ref, comparison_id=cid, lane=lane, task_id=row['run_id'],
                original_plan_ref=row['plan_ref'], original_review_refs=reviews[key], store=reader.store)
            receipt = checked['manifest']
            out['service_verified'] = {k: receipt[k] for k in ('run_id', 'environment', 'artifact_ref', 'build_sha256')}
            out['service_verified']['roles'] = len(receipt['accounts'])
            out['service_verified']['tables'] = sum(len(b['tables']) for b in checked['accounts'].values())
            service = result['service_supersession']['account_refs']
        accounts = result.get('accounts') or result.get('account_refs') or {}
        role = row['candidate_role']
        if role not in accounts:
            role += ':normal'
        account = accounts[role]
        identity = account['identity']
        out.update(role=role, account_id=account['account_id'], engine=identity['engine'],
                   input_identities=identity['sources'], plan_ref=row['plan_ref'])
        require(identity['delay'] == 1 and identity['cost'] == 1 and not identity['withdrawal']
                and equal(identity['initial_cash'], row['initial_cash']), '候选普通格的延迟、费用或本金不符')
        manifest, manifest_ref, refs = account_tables(reader, row, account, service[role] if service else None)
        out['refs'] = {'manifest': manifest_ref, 'frozen_targets': refs['frozen_targets'],
                       'formation_receipt': refs['formation_receipt']}
        targets = read_table(reader, manifest, refs, 'frozen_targets')
        formation = read_table(reader, manifest, refs, 'formation_receipt')
        out['signal_clock'] = signal_clock(targets, formation, lifecycle)
        files = identity['computation_files']
        opener = opening_cash if CASH in files else opening_weight
        kernel, samples, volume, used, exposure = opener(reader, identity, manifest, refs, targets)
        out.update(source=kernel, order_examples=samples, full_session_volume_blocks=volume)
        out['refs'].update({name: refs[name] for name in used})
        if samples or volume and volume['count'] and kernel['source_lines']['full_session_volume']:
            out['status'] = 'hard_lookahead'
        else:
            out['reason'] = '无可由冻结公式、权重和成交三方复现的开盘定量样本。'
        if exposure is not None:
            try:
                out['long_short_leverage'] = position_exposure(reader, manifest, refs, targets, exposure)
                out['refs'].update({name: refs[name] for name in ('positions', 'daily_equity')})
            except (ValueError, RuntimeError, OSError, KeyError) as error:
                out['long_short_leverage_error'] = f'{type(error).__name__}: {error}'
    except (ValueError, RuntimeError, OSError, KeyError, TypeError, StopIteration, AttributeError) as error:
        out['reason'] = f'{type(error).__name__}: {error}'
    return clean(out)


def load_open_quotes(reader, examples):
    pairs = sorted({(sample['trade_date'][:10].replace('-', ''), sample['code']) for sample in examples})
    quotes = {}
    with reader.store.connection() as con, con.cursor() as cur:
        for start in range(0, len(pairs), 350):
            cur.execute('SELECT trade_date,ts_code,open_price,pre_close,adj_factor FROM instrument_daily '
                        'WHERE (trade_date,ts_code) IN %s', (tuple(pairs[start:start + 350]),))
            for day, code, op, prior, factor in cur.fetchall():
                quotes[str(day), code] = {'raw_open': float(op) if op else None,
                                          'previous_close': float(prior) if prior else None,
                                          'adj_factor': float(factor) if factor else None}
    for sample in examples:
        quote = quotes.get((sample['trade_date'][:10].replace('-', ''), sample['code']))
        if quote:
            price = quote['raw_open']
            if price and sample.get('adjusted_continuous_units'):
                price = price * quote['adj_factor'] if quote['adj_factor'] else None
            sample['independent_quote'] = quote | {'matched': bool(price and equal(sample['opening'], price))}


def snapshot_source_table(reader, snapshot, name, columns=None, filters=None):
    item = snapshot.manifest['entries'][name]
    ref = {'path': str(snapshot.root / item['file']), 'sha256': item['sha256']}
    data = pq.read_table(BytesIO(read_blob(reader, ref)), columns=columns, filters=filters, use_threads=False)
    return data.to_pandas(use_threads=False), ref


def frozen_input_audits(reader, lane, entries):
    source_field = 'stocks' if lane == LANES[0] else 'fsta'
    by_snapshot = defaultdict(list)
    for cell in entries:
        if 'order_examples' in cell and cell['order_examples']:
            by_snapshot[cell['input_identities'][source_field]].append(cell)
    results = {}
    for root in SNAPSHOTS:
        if not (root / 'manifest.json').is_file():
            continue
        snapshot = Snapshot(root, verify=False)
        if snapshot.identity not in by_snapshot:
            continue
        cells = by_snapshot.pop(snapshot.identity)
        selected = cells[0]
        if lane == LANES[1]:
            selected = next((c for c in cells if c['plan_item'] == 'FSTA02-14'), selected)
        plan = json_ref(reader, selected['plan_ref'])
        ref = {'path': str(snapshot.root / 'manifest.json'),
               'sha256': sha256((snapshot.root / 'manifest.json').read_bytes()).hexdigest()}
        row = {'comparisons': len(cells), 'manifest_ref': ref, 'representative_result_sha256': selected['result_sha256'],
               'representative_comparison_id': selected['comparison_id'], 'plan_ref': selected['plan_ref'],
               'scope': '共用源的真实输入探针，逐候选硬结论仍须依赖自己的订单证据。'}
        results[snapshot.identity] = row
        try:
            if source_field == 'stocks':
                stock, stock_ref = source(reader, 'lanes/stocks.py', plan['code_files']['lanes/stocks.py'])
                frame, features_ref = snapshot_source_table(reader, snapshot, 'formation_features',
                        ['formation_date', 'ts_code', 'listed_date', 'industry', 'pit_name'])
                example = selected['order_examples'][0]
                day = pd.Timestamp(example['formation_date'])
                universe = frame.loc[pd.to_datetime(frame.formation_date).eq(day)]
                joined = universe.loc[universe.ts_code.eq(example['code'])]
                listed = pd.to_datetime(universe.listed_date.astype(str), format='mixed', errors='coerce')
                row.update(formation_code_ref=stock_ref, feature_ref=features_ref, formation_date=day,
                           cutoff_code_lines={name: function(stock, name).lineno for name in ('annual_source', 'targets')},
                           matching_feature_rows=joined.to_dict('records'), input_cross_section_rows=len(universe),
                           rows_listed_after_formation=int(listed.gt(day).sum()),
                           limitations=['行业字段没有逐行发布版本；有效区间不能充当首发可见时间。',
                                        '该形成源截面没有充当同期全交易所证券名册。'])
                if joined.empty:
                    row['probe_limitation'] = '原特征文件在该候选实单对应的形成日／证券未命中，单独保留形成覆盖缺口。'
            else:
                period, period_ref = snapshot_source_table(reader, snapshot, 'base_targets',
                    ['formation_date', 'ts_code', 'subindustry', 'in_date', 'out_date'])
                example = selected['order_examples'][0]
                day = pd.Timestamp(example['formation_date'])
                pool = period.loc[pd.to_datetime(period.formation_date).eq(day)]
                target = pq.read_table(BytesIO(read_blob(reader, selected['refs']['frozen_targets'])),
                                       columns=['formation_date', 'ts_code'], use_threads=False).to_pandas()
                codes = set(target.loc[target.formation_date.eq(day), 'ts_code'])
                row.update(base_targets_ref=period_ref, formation_date=day, frozen_candidate_members=len(codes),
                           snapshot_base_targets_members=pool.ts_code.nunique(),
                           candidate_codes_outside_snapshot_base_targets=sorted(codes - set(pool.ts_code)) if len(pool) else None,
                           matching_snapshot_base_target_rows=pool.loc[pool.ts_code.eq(example['code'])].to_dict('records'),
                           limitations=['完整同期退市券覆盖及历史行业发布版本待证。'])
                if pool.empty:
                    row['probe_limitation'] = '归档快照的 base_targets 在此候选形成日没有行，无法用于该日的同期池对照。'
                if 'financial_indicator' in snapshot.manifest['entries']:
                    row['financial_announcement_prefix'] = tactical_financial_prefix(reader, snapshot, plan, day, sorted(codes))
        except (ValueError, RuntimeError, OSError, KeyError, StopIteration) as error:
            row['probe_limitation'] = f'{type(error).__name__}: {error}'
    for digest, cells in by_snapshot.items():
        results[digest] = {'comparisons': len(cells), 'scope': '冻结普通账已核。该源身份暂缺已定位的独立形成快照。'}
    return clean(results)


def tactical_financial_prefix(reader, snapshot, plan, day, codes):
    tree, ref = source(reader, 'lanes/fsta.py', plan['code_files']['lanes/fsta.py'])
    annual = function(tree, 'annual_features')
    financial, financial_ref = snapshot_source_table(reader, snapshot, 'financial_indicator')
    balances, balance_ref = snapshot_source_table(reader, snapshot, 'balance_sheet')
    raw, raw_ref = snapshot_source_table(reader, snapshot, 'raw_daily', ['trade_date'])
    calendar = pd.DatetimeIndex(sorted(pd.to_datetime(raw.trade_date).unique()))
    financial = financial.loc[financial.ts_code.isin(codes)]
    balances = balances.loc[balances.ts_code.isin(codes)]
    finance_cut = pd.to_datetime(financial.ann_date, format='%Y%m%d', errors='coerce').lt(day)
    balance_cut = balances[['ann_date', 'f_ann_date']].apply(pd.to_datetime, format='%Y%m%d', errors='coerce').max(axis=1).lt(day)
    from quant_research.core.admission import DecisionClock

    ns = {'pd': pd, 'np': np, 'DecisionClock': DecisionClock}
    exec(compile_nodes([annual], ref['path']), ns)
    build = ns['annual_features']
    full = build(financial, [day], codes, calendar, balances)
    prefix = build(financial.loc[finance_cut], [day], codes, calendar[calendar <= day], balances.loc[balance_cut])
    perturbed = financial.copy()
    perturbed.loc[~finance_cut, 'roe'] = 100000.
    future = build(perturbed, [day], codes, calendar, balances)
    perturbed.loc[finance_cut, 'roe'] = 100000.
    positive = build(perturbed, [day], codes, calendar, balances)
    return {'source_ref': ref, 'line': annual.lineno, 'financial_ref': financial_ref, 'balance_ref': balance_ref,
            'calendar_input_ref': raw_ref, 'sample_date': day, 'rows': len(full),
            'full_equals_prefix': full.equals(prefix), 'future_roe_perturbation_invariant': full.equals(future),
            'visible_roe_positive_control_changes': not full.equals(positive),
            'financial_f_ann_date_present': 'f_ann_date' in financial,
            'balance_f_ann_date_present': 'f_ann_date' in balances,
            'scope': '真实冻结财报样本验证日期推进。财务指标缺实际公告和版本字段，无法验首发时钟。'}


def summarize(scope, entries):
    groups, strategies = {}, defaultdict(list)
    for row, entry in zip(scope['comparisons'], entries, strict=True):
        strategies[row['candidate_id']].append(entry)
        if 'input_identities' in entry:
            source_key = {'inputs': entry['input_identities'], 'engine': entry['engine'],
                          'code': entry.get('source', {}).get('engine', {}).get('sha256')}
            group = groups.setdefault(canonical_hash(source_key), {**source_key, 'counts': Counter()})
            group['counts'][entry['status']] += 1
    rows = []
    for strategy in scope['strategies']:
        cells = strategies[strategy['id']]
        affected = [e['comparison_id'] for e in cells if e['status'] == 'hard_lookahead']
        if affected:
            reason = ('候选普通账户用同次开盘价定量并成交；固定形成目标和期前状态，扰动该开盘价即改变委托量。'
                      if scope['lane'] == LANES[0] else
                      '候选普通账户以同次复权开盘估值计算委托份额并撮合；固定形成目标和期前状态，扰动该开盘价即改变委托份额。')
            status, badge = 'unusable_hard_lookahead', '开盘定量前视'
        elif cells and all(e['status'] == 'blocked' for e in cells):
            status, badge, reason = 'audit_limited', '原比较阻断', '中央当前比较均在原流程阻断，候选普通账户未交付。'
        else:
            status, badge, reason = 'audit_limited', '证据受限', '当前结果缺直接候选反例，已记录对应格的证据缺口。'
        rows.append({'strategy_id': strategy['id'], 'status': status, 'badge': badge, 'reason': reason,
                     'affected_comparisons': affected, 'evidence': cells})
    return rows, groups


def run(lane, workers):
    folder = HERE / lane
    scope = json.loads((folder / 'scope.json').read_bytes())
    require(scope['lane'] == lane, '冻结范围 lane 不符')
    reader = ObservatoryData()
    history = active_history(reader, lane)
    lifecycle = dated_lifecycle(reader)
    for path in (CASH, BOOK, UNITS, WEIGHT, 'lanes/stocks.py', 'lanes/fsta.py'):
        git_sources(path)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        entries = list(pool.map(lambda row: inspect(reader, lane, row, history, lifecycle), scope['comparisons']))
    examples = [sample for entry in entries for sample in entry.get('order_examples', [])]
    load_open_quotes(reader, examples)
    rows, sources = summarize(scope, entries)
    counts = {'strategies': Counter(row['status'] for row in rows), 'comparisons': Counter(e['status'] for e in entries),
              'verified_service_comparisons': sum('service_verified' in e for e in entries),
              'order_examples': len(examples), 'independent_quote_matches': sum(
                  e.get('independent_quote', {}).get('matched', False) for e in examples)}
    dated = [e['signal_clock']['dated_master_crosscheck'] for e in entries if 'signal_clock' in e]
    counts['dated_master_crosscheck'] = {key: sum(e[key] for e in dated) for key in (
        'positive_rows', 'listing_date_rows', 'before_listing_rows', 'after_delisting_rows', 'before_delisting_rows')}
    books = [e['long_short_leverage'] for e in entries if 'long_short_leverage' in e]
    if books:
        counts['long_short_leverage'] = {'completed_books': len(books), **{
            key: sum(b[key] for b in books) for key in ('sell_fill_rows', 'sell_fills_beyond_old_quantity',
                'position_rows', 'negative_target_rows', 'negative_position_rows', 'marked_exposure_above_one_days',
                'negative_cash_days')}, 'max_marked_exposure': max(b['max_marked_exposure'] for b in books),
                'max_target_gross': max(b['max_target_gross'] for b in books)}
    document = {'source_revision': scope['source_revision'], 'rows': rows, 'counts': counts,
                'source_batches': sources, 'frozen_input_probes': frozen_input_audits(reader, lane, entries),
                'audit_attempts': [INITIAL_ATTEMPTS[lane]], 'audit_reproduction': {'script': Path(__file__).name,
                    'opening_method': '提取冻结内核定量语句，逐候选实账恢复订单，固定形成目标与期前状态扰动开盘价。',
                    'signer_verification': 'read_active_replacement，对中央当前签回核全角色、账表与归档。'}}
    (folder / 'timing.json').write_text(json.dumps(document, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    print(lane, counts, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane', choices=LANES)
    parser.add_argument('--workers', type=int, default=6)
    args = parser.parse_args()
    for lane in (args.lane,) if args.lane else LANES:
        run(lane, args.workers)
