"""Read and verify frozen AER universe evidence. No account or research writes."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import ast
import json
from pathlib import Path
import random
import sqlite3
import subprocess
from types import ModuleType
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot
from quant_research_signals import aer_core
from quant_research_signals.dynamic_etf import eligibility


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = Path('//FNOS/quant/backtesting_archive/quant_research')
CAS = ARCHIVE / 'objects/sha256'
PERIOD = Path('D:/git/quant-research-period-coverage-20261006')
INVENTORY = 'f026a79b58e9edcc30b7c2cc76d406c18e171b0f0cb9150aefbb618aa7dbaddc'
IMPORTED_TARGETS = 'ac95edabdf5290d8cae34cb748b35f34d58a5426ba70edb945543bf5997e415b'
I77_BINDING = 'c85e1124f0a608d2f3211edbe0170818a5eb359c9a6cb9da949e7dfd16a6801b'
MARKET = '987da1b89c5035e95672e6fc120ba20dd46689c4a915435939d4212268a81bad'
PERIOD_PROVIDER = '724f805c0d60539010fa3b58a8648c08c92175f619803073d7e96d2d482b7112'
CORE_BATCHES = {'frozen-v2': 'fa97b87270dd0c007468bb4201a1f1f2cba6c94a4e2ff5319181b9f13af29933',
                'frozen-v3': 'f55a8b9ba5fca424968477684ffc5ad72c2d87439559f691f2b6ca41b6d6e89d'}
SNAPSHOTS = ('07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb',
             '17d2ac02e8f011aa935992a3611c617242c7dfc52fa217fc84e57aee294501a7')


def digest(raw):
    return sha256(raw).hexdigest()


def cas_path(sha):
    return CAS / sha[:2] / sha[2:4] / sha


def read_ref(ref, alternatives=()):
    sha = ref['sha256']
    original = ref.get('path', '').replace('\\', '/')
    candidates = [*alternatives, cas_path(sha)]
    if original:
        candidates.insert(0, Path(original))
    if original.lower().startswith('//fnos/backtesting_archive/quant_research/'):
        candidates.insert(0, ARCHIVE / original.split('/', 5)[5])
    for segment in ('artifacts/', 'tools/', 'src/'):
        if '/' + segment in original:
            relative = segment + original.split('/' + segment, 1)[1]
            candidates.extend((ROOT / relative, PERIOD / relative))
    for path in dict.fromkeys(candidates):
        if not path.is_file():
            continue
        raw = path.read_bytes()
        if digest(raw) == sha and ('bytes' not in ref or len(raw) == ref['bytes']):
            return raw, path
    # Read packed CAS bytes in place to avoid creating a materialization cache.
    packs = ARCHIVE / 'objects/packs'
    pack_index = packs / 'index.sqlite'
    if pack_index.is_file():
        uri = 'file:////' + pack_index.as_posix().lstrip('/') + '?mode=ro&immutable=1'
        with sqlite3.connect(uri, uri=True) as db:
            member = db.execute('SELECT pack_name, data_offset, byte_size FROM pack_object WHERE sha256=?', (sha,)).fetchone()
        if member:
            name, offset, length = member
            path = packs / name
            with path.open('rb') as handle:
                handle.seek(offset)
                raw = handle.read(length)
            assert digest(raw) == sha and len(raw) == length and ('bytes' not in ref or len(raw) == ref['bytes'])
            return raw, path
    raise FileNotFoundError(sha)


def json_ref(ref, alternatives=()):
    return json.loads(read_ref(ref, alternatives)[0])


def read_workload(row):
    ref = row.get('workload_ref')
    if not ref:
        return None
    record = {'comparison_id': row['comparison_id'], 'workload_sha256': ref['sha256'],
              'plan_sha256': (row.get('plan_ref') or {}).get('sha256')}
    try:
        work = json_ref(ref)
    except FileNotFoundError:
        return {**record, 'verified': False}
    plan_id = row['comparison_id'].split(':')[1]
    assert work['plan_id'] == plan_id
    accounts = work['native_accounts']
    role = row['candidate_role']
    candidate = next((accounts[key] for key in (role, role + ':normal', 'candidate', 'candidate:normal')
                      if key in accounts), None)
    if candidate is None:
        return {**record, 'verified': True, 'candidate_role': role,
                'available_roles': sorted(accounts)}
    identity = candidate['identity']
    return {**record, 'verified': True, 'item_id': work['item_id'], 'engine': identity.get('engine'),
            'sources': identity.get('sources'), 'account_targets_sha256': identity.get('targets'),
            'formation_receipt_sha256': identity.get('formation_receipt'),
            'etf_common_code_sha256': identity.get('computation_files', {}).get('lanes/etf.py')}


def frozen_42():
    root = ROOT / 'artifacts/snapshots/etf'
    manifest = json.loads((root / 'manifest.json').read_bytes())
    refs = {name: {'path': str(root / manifest['entries'][name]['file']),
                   'sha256': manifest['entries'][name]['sha256']}
            for name in ('etf_quotes', 'universe_selection')}
    selected = json_ref(refs['universe_selection'])
    q = pd.read_parquet(BytesIO(read_ref(refs['etf_quotes'])[0]))
    q['trade_date'] = pd.to_datetime(q.trade_date)
    observed = q[q.observed_quote]
    for row in selected['selected']:
        g = q[q.ts_code.eq(row['ts_code'])]
        assert g.family.eq(row['family']).all()
        assert not g.loc[g.trade_date.lt(pd.Timestamp(row['etf_list_date'])), 'eligible'].any()
    cases = []
    for code in ('159828.SZ', '159612.SZ', '159561.SZ'):
        row = next(r for r in selected['selected'] if r['ts_code'] == code)
        g = q[q.ts_code.eq(code)]
        cases.append({'ts_code': code, 'family': row['family'], 'index_code': row['index_code'],
                      'source_list_date': row['etf_list_date'],
                      'first_observed': str(observed.loc[observed.ts_code.eq(code), 'trade_date'].min().date()),
                      'first_eligible': str(g.loc[g.eligible, 'trade_date'].min().date()),
                      'eligible_before_listing': int(g.loc[g.trade_date.lt(pd.Timestamp(row['etf_list_date'])), 'eligible'].sum())})
    group_delisted = [(key, row['ts_code'], row.get('list_date')) for key, group in selected['groups'].items()
                      for row in group['candidates'] if row.get('list_status') == 'D']
    return {'refs': refs, 'snapshot_identity': Snapshot(root, verify=False).identity,
            'rows': len(q), 'codes': sorted(q.ts_code.unique()), 'families': int(q.family.nunique()),
            'source_directory_status_counts': selected['market_status_counts'],
            'selected_status_counts': dict(Counter(row['status'] for row in selected['selected'])),
            'delisted_in_named_benchmark_shortlists': group_delisted,
            'selection_rule': selected['selection_rule'], 'late_listing_cases': cases,
            'classifications_are_constant_per_code': bool(q.groupby('ts_code').family.nunique().eq(1).all()),
            'classification_provenance': '预登记经济基准→当前 Tushare 指数映射→最早挂牌两只→静态 family；保留指数代码/基金基准/挂牌信息，缺逐形成日历史版本发布链。'}


def snapshot_evidence():
    evidence = {}
    for identity in SNAPSHOTS:
        snap = Snapshot(ROOT / 'artifacts/aer-historical-cohorts-preparation-v1/snapshots' / identity,
                        verify=False)
        assert snap.identity == identity
        data = {}
        for key in ('etf_quotes', 'base_quotes', 'universe_selection'):
            entry = snap.manifest['entries'][key]
            raw, _ = read_ref({'path': str(snap.root / entry['file']), 'sha256': entry['sha256']})
            data[key] = json.loads(raw) if key == 'universe_selection' else pd.read_parquet(BytesIO(raw))
        q = data['etf_quotes']
        listed = sorted(data['universe_selection']['selected'], key=lambda r: r['ts_code'])
        evidence[identity] = {'manifest_sha256': digest((snap.root / 'manifest.json').read_bytes()),
                              'table_sha256': {k: snap.manifest['entries'][k]['sha256'] for k in data},
                              'classified_codes': sorted(q.ts_code.unique()),
                              'base_quote_codes': sorted(data['base_quotes'].ts_code.unique()),
                              'selected_directory_records': [{'ts_code': r['ts_code'], 'index_code': r['index_code'],
                                  'list_date': r['etf_list_date'], 'delist_date': r['delist_date'],
                                  'family': r['family'], 'status': r['status']} for r in listed],
                              'varying_family_codes': sorted(q.groupby('ts_code').family.nunique().loc[lambda s:s.gt(1)].index)}
    return evidence


def raw_pages(packet, name, expected):
    raw = packet.read('raw/' + name + '.zip')
    assert {'sha256': digest(raw), 'bytes': len(raw)} == expected[name + '.zip']
    with ZipFile(BytesIO(raw)) as data:
        for page in json.loads(data.read('pages.json')):
            body = data.read(page['member'])
            assert digest(body) == page['sha256'] and len(body) == page['bytes']
            rows = json.loads(body)['data']
            yield page, [dict(zip(rows['fields'], row, strict=True)) for row in rows['items']]


def lifecycle_market(codes_42, other_pools):
    raw, _ = read_ref({'sha256': MARKET})
    with ZipFile(BytesIO(raw)) as packet:
        rows = json.loads(packet.read('directory.json'))
        details = json.loads(packet.read('metadata.json'))
        expected = details['source_versions']
        master = list(raw_pages(packet, 'master', expected))
        sessions = pd.Index(sorted(row['cal_date'] for page, rows_ in master
                                   if page['api'] == 'trade_cal' and page['params']['exchange'] == 'SSE'
                                   for row in rows_))
        delisted = [r for r in rows if r['list_status'] == 'D']
        eligible_delisted = []
        examples = []
        for member in sorted(delisted + [r for r in rows if r['ts_code'] == '588000.SH'],
                             key=lambda r: r['ts_code']):
            code = member['ts_code']
            values = defaultdict(list)
            for page, data in raw_pages(packet, code, expected):
                values[page['api']].extend(data)
            bars = pd.DataFrame(values['fund_daily'], columns=['ts_code','trade_date','close','vol','amount'])
            bars = bars.set_index('trade_date').reindex(sessions).astype({'close': float, 'vol': float, 'amount': float})
            factors = pd.DataFrame(values['fund_adj'], columns=['ts_code','trade_date','adj_factor'])
            adj = factors.set_index('trade_date').reindex(sessions).adj_factor.astype(float)
            mask, amount = eligibility(sessions, member['list_date'], member['delist_date'],
                                       bars.vol, bars.amount, np.log(bars.close * adj).diff())
            mask = pd.Series(np.asarray(mask), index=sessions)
            first = mask.index[mask][0] if mask.any() else None
            last = mask.index[mask][-1] if mask.any() else None
            if member['delist_date']:
                assert not mask.loc[member['delist_date']:].any()
            if member['list_date']:
                assert not mask.loc[mask.index < member['list_date']].any()
            if member['list_status'] == 'D' and last and last >= '20200102':
                eligible_delisted.append(code)
            if code == '588000.SH' or (member['delist_date'] and last and last >= '20200102'):
                examples.append({'ts_code': code, 'name': member['cname'], 'list_date': member['list_date'],
                                 'delist_date': member['delist_date'], 'first_eligible': first,
                                 'last_eligible': last, 'eligible_sessions': int(mask.sum()),
                                 'in_42': code in codes_42, 'in_named_pools': sorted(key for key, pool in other_pools.items() if code in pool),
                                 'raw_pages_sha256': expected[code + '.zip']['sha256']})
        return {'market_package_sha256': MARKET, 'market_count': len(rows), 'delisted_directory_count': len(delisted),
                'missing_delist_dates': sum(not r['delist_date'] for r in delisted),
                'delisted_eligible_since_2020': len(eligible_delisted),
                'delisted_with_eligible_since_2020_in_42': sorted(set(eligible_delisted) & set(codes_42)),
                'examples': examples,
                'limitation': '2026-12-07 Tushare L+D 回溯版本的宽池比较。宽池使用自身成熟与流动性标准，不能替代各命名合同的纳入规则，也不能证明历史发布版本。'}


def core_checks():
    source_key = 'src/quant_research_signals/aer_core.py'
    source_sha = digest(Path(aer_core.__file__).read_bytes())
    base_root = ARCHIVE / 'research/research-aer-core-offense-20261118'
    verified_batches = {}
    for version, sha in CORE_BATCHES.items():
        batch = json_ref({'path': str(base_root / version / 'batch.json'), 'sha256': sha})
        assert batch['source_release']['files'][source_key]['sha256'] == source_sha
        verified_batches[version] = (batch, json_ref(batch['manifest_ref']))
    rows = {}
    for number in range(1, 6):
        item_id = f'AER255-{number:02d}'
        version = 'frozen-v3' if number in (2, 4) else 'frozen-v2'
        batch, roles = verified_batches[version]
        contract = roles['items'][item_id]
        config = contract['providers']['continuous']['candidate']['config']
        packet_ref = config['packet_ref']
        packet = json_ref(packet_ref)['cohorts']['continuous']
        mechanism = packet['roles']['candidate']['mechanism']
        fn = getattr(aer_core, mechanism.rsplit('.', 1)[1])
        refs = packet['references']
        frames = {}
        for name in ('returns', 'observed', 'eligible'):
            frame = pd.read_parquet(BytesIO(read_ref(refs[name])[0])).set_index('trade_date')
            frame.index = pd.to_datetime(frame.index)
            frames[name] = frame
        # The native provider records the verified targets file in the cohort declaration.
        base_ref = refs.get('base') or packet['base_config'].get('base_targets_ref')
        if base_ref is None:
            native = packet.get('native_base_ref') or packet['base_config'].get('native_base_ref')
            if native:
                base_ref = native.get('base_targets_ref')
        if base_ref is None:
            files = list((base_root / version / (item_id + '-native-base-inputs')).glob('*.parquet'))
            assert len(files) == 1
            base_ref = {'path': str(files[0]), 'sha256': files[0].stem}
        base = pd.read_parquet(BytesIO(read_ref(base_ref)[0])).set_index('formation_date')
        base.index = pd.to_datetime(base.index)
        assert set(base) <= set(frames['returns'])
        inputs = {**frames, 'base': base}
        original = fn(inputs).targets['information']
        moves = []
        for years, days in ((9, 17), (-12, 43)):
            offset = pd.DateOffset(years=years, days=days)
            # A fixed day offset avoids collapsing distinct leap-day sessions.
            shift = pd.Timedelta(days=(base.index[0] + offset - base.index[0]).days)
            shifted = fn({k: f.set_axis(f.index + shift) for k, f in inputs.items()}).targets['information']
            pd.testing.assert_frame_equal(original, shifted.set_axis(shifted.index-shift), check_exact=True)
            moves.append(shift.days)
        aliases = [f'ANON-{n:02d}' for n in range(len(base.columns))]
        random.Random(20261209).shuffle(aliases)
        mapping = dict(zip(base.columns, aliases, strict=True))
        try:
            fn({k: f.rename(columns=mapping) for k, f in inputs.items()})
        except Exception as exc:
            rename = {'status': 'hardcoded_identifier', 'known_named_roles': True, 'observed': str(exc)}
            assert 'policy source carrier missing' in str(exc)
        else:
            raise AssertionError('anonymous fixed-role input should be rejected')
        late = '588000.SH'
        pre = original.index < pd.Timestamp('2020-11-16')
        assert not original.loc[pre, late].gt(0).any()
        rows[item_id] = {'source_sha256': source_sha, 'source_commit': batch['source_release']['commit'],
                         'batch_sha256': CORE_BATCHES[version], 'packet_ref': packet_ref,
                         'data_refs': {key: refs[key] for key in frames}, 'base_targets_ref': base_ref,
                         'mechanism': mechanism, 'universe': contract['definition']['universe'],
                         'codes': sorted(base.columns), 'U6': rename,
                         'U7': {'status': 'pass', 'day_shifts': moves, 'rows_per_shift': len(original),
                                'target_cells_per_shift': original.size},
                         'late_listing': {'ts_code': late, 'positive_before_listing': 0,
                                          'prelisting_target_sessions': int(pre.sum())}}
    return rows


def original_cross_section(feature_names):
    rel = 'src/quant_research/lanes/etf.py'
    raw = subprocess.check_output(['git', 'show', '52c5a9377:' + rel], cwd=ROOT)
    assert digest(raw) == '1a644d4f32adebae6bcb12e20d8d10401a01932cee1a3a92d27799455488d3b3'
    old = ModuleType('quant_research.lanes._universe_audit_old')
    old.__package__ = 'quant_research.lanes'
    exec(compile(raw, rel, 'exec'), vars(old))
    snap = Snapshot(ROOT / 'artifacts/snapshots/etf', verify=False)
    for name in ('etf_quotes', 'shares', 'shibor', 'valuation', 'treasury', 'pmi_initial',
                 'margin', 'fx', 'actions_share_actions'):
        entry = snap.manifest['entries'][name]
        read_ref({'sha256': entry['sha256'], 'path': str(snap.root / entry['file'])})
    inputs = old.build(snap)
    feature = 'liquidity_attention'
    name = 'adaptive_etf_rotation'
    weights, dates, _ = old.targets(inputs, name, feature)
    # Real returns and feature ranks, with randomized ordering by blinded codes.
    mapping = dict(zip(inputs['codes'], random.Random(20261209).sample(range(len(inputs['codes'])), len(inputs['codes']))))
    mapping = {k: f'R{v:03}' for k,v in mapping.items()}
    blinded = dict(inputs)
    blinded['codes'] = sorted(mapping.values())
    for key in ('score', 'mom', 'mom126', 'eligible'):
        blinded[key] = inputs[key].rename(columns=mapping).reindex(columns=blinded['codes'])
    blinded['family'] = inputs['family'].rename(index=mapping)
    blinded['features'] = {feature: inputs['features'][feature].rename(columns=mapping).reindex(columns=blinded['codes'])}
    anon, anon_dates, _ = old.targets(blinded, name, feature)
    pd.testing.assert_index_equal(dates, anon_dates)
    restored = anon.rename(columns={v:k for k,v in mapping.items()}).reindex(columns=weights.columns)
    changed = (restored != weights).any(axis=1)
    offset = pd.Timedelta(days=3000)
    shifted = dict(inputs)
    shifted['calendar'] = inputs['calendar'] + offset
    for key in ('score', 'mom', 'mom126', 'eligible'):
        shifted[key] = inputs[key].set_axis(inputs[key].index+offset)
    shifted['features'] = {feature: inputs['features'][feature].set_axis(inputs['features'][feature].index+offset)}
    shifted_targets, shifted_dates, _ = old.targets(shifted, name, feature)
    tree = ast.parse(raw)
    target = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'targets')
    moved = {'2021-07-01': str((pd.Timestamp('2021-07-01')+offset).date()),
             '2026-07-16': str((pd.Timestamp('2026-07-16')+offset).date())}
    for node in ast.walk(target):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in moved:
            node.value = moved[node.value]
    new_period = dict(vars(old))
    exec(compile(ast.Module(body=[target], type_ignores=[]), rel, 'exec'), new_period)
    shifted_equiv, _, _ = new_period['targets'](shifted, name, feature)
    pd.testing.assert_frame_equal(weights, shifted_equiv.set_axis(shifted_equiv.index-offset), check_exact=True)
    per_feature = {}
    for key in sorted(feature_names):
        run = {}
        for direction in (1, 0, -1):
            blinded['features'] = {key: inputs['features'][key].rename(columns=mapping).reindex(columns=blinded['codes'])}
            shifted['features'] = {key: inputs['features'][key].set_axis(inputs['features'][key].index + offset)}
            original, decisions, _ = old.targets(inputs, name, key, direction=direction)
            renamed, _, _ = old.targets(blinded, name, key, direction=direction)
            unnamed = renamed.rename(columns={v:k for k,v in mapping.items()}).reindex(columns=original.columns)
            retimed, _, _ = new_period['targets'](shifted, name, key, direction=direction)
            pd.testing.assert_frame_equal(original, retimed.set_axis(retimed.index - offset), check_exact=True)
            run[str(direction)] = {'u6_different_sessions': int((original != unnamed).any(axis=1).sum()),
                                   'u7_exact_target_cells': original.size, 'decision_count': len(decisions)}
        per_feature[key] = run
    # Hold all quotes and the timestamp-correct prior information fixed. Give one
    # ETF its first non-null label only after the decision, varying that label.
    decision = dates[0]
    probe_code = '511260.SH'
    q = snap.table('etf_quotes').copy()
    earlier = q.ts_code.eq(probe_code) & pd.to_datetime(q.trade_date).le(decision)
    later = q.ts_code.eq(probe_code) & ~earlier
    assert earlier.any() and later.any()
    q.loc[earlier, 'family'] = None
    early_features = {}
    for label in ('govt_10y', 'gold'):
        q.loc[later, 'family'] = label
        snap.frames['etf_quotes'] = q
        rec = old.build(snap)
        assert rec['eligible'].at[decision, probe_code]
        early_features[label] = float(rec['features']['funding_duration'].at[decision, probe_code])
    assert early_features['govt_10y'] != early_features['gold']
    # The legacy entry point slices fixed evaluation dates; the period wrapper replaces both literals.
    return {'code_sha256': digest(raw), 'commit': '52c5a9377', 'snapshot_identity': snap.identity,
            'per_feature': per_feature, 'sample_feature': feature, 'sample_role': 'information', 'U6': {
                'formation_sessions': len(dates), 'target_sessions': len(weights),
                'non_equivariant_target_sessions': int(changed.sum()),
                'sample_first_changed': str(changed.index[changed][0].date()) if changed.any() else None},
            'U3_synthetic_future_reclassification': {'status': 'fail', 'formation_date': str(decision.date()),
                'ts_code': probe_code, 'future_label_to_earlier_funding_duration': early_features,
                'scope': '清空原先已知标签后仅改单纯未来记录，冻结代码把首个非空标签带回样本前。实际冻结表每只标签恒定且均有值，未证明原账户中真实历史重分类。'},
            'U7_legacy_entry': {'day_shift': offset.days, 'original_decisions': len(dates),
                                'shifted_decisions': len(shifted_dates), 'shifted_target_sessions': len(shifted_targets),
                                'parameterized_window_exact_cells': weights.size,
                                'limit': '执行窗口常量；随合同调整两处边界后还原全部权重。'}}


def candidate_contracts(strategy, record):
    if record is None:
        return []
    contracts = []
    for row in record.get('records', []):
        experiment = row.get('experiment')
        if not experiment:
            continue
        provider = row.get('provider', {})
        config = provider.get('config', {})
        entry = provider.get('entrypoint') or {}
        source = {'entry_ref': entry, 'function': provider.get('function'), 'byte_verified': False}
        if entry:
            digest_dir = PERIOD / 'artifacts/all-lane-period-coverage-20261006/aer-provider-inputs/files'
            try:
                raw, path = read_ref(entry, [digest_dir / (entry['sha256'] + '.py')])
            except FileNotFoundError:
                pass
            else:
                source.update(byte_verified=True, read_path=str(path),
                              code_has_family_reference=b'family' in raw, code_bytes=len(raw))
        contracts.append({'trial_id': row['source_id'], 'version': row['version'],
                          'formula_key': experiment['formula_key'], 'formula': experiment['formula'],
                          'universe': experiment['universe'], 'clock': experiment['timing'],
                          'execution_codes': config.get('execution_codes', []),
                          'snapshot_identity': config.get('snapshot_identity'),
                          'source': source, 'definition_source_ref': row['source_ref'],
                          'universe_input_refs': {k:v for k,v in config.items() if
                              k.endswith('_ref') and any(hint in k for hint in
                                  ('eligible', 'market', 'observed', 'risk_returns', 'proxy', 'calendar', 'feature'))}})
    return contracts


def imported_formation(source, candidate_id, cohorts, directory):
    matches = [r for r in source['records'] if r['candidate_id'] == candidate_id]
    completed = []
    for row in matches:
        if row['cohort'] not in cohorts or not row.get('roles', {}).get('candidate'):
            continue
        ref = row['roles']['candidate']['target_ref']
        result = {'cohort': row['cohort'], 'candidate_target_ref': ref,
                  'candidate_receipt_ref': row['roles']['candidate']['receipt_ref'],
                  'target_bytes_verified': False}
        try:
            raw, _ = read_ref(ref)
        except FileNotFoundError:
            pass
        else:
            target = pd.read_parquet(BytesIO(raw))
            index = pd.to_datetime(target['formation_date'])
            violations = [{'ts_code': code, 'count': int((target[code].gt(0) & index.lt(listing)).sum())}
                          for code, listing in directory.items() if code in target]
            result.update(target_bytes_verified=True, rows=len(target), carriers=len(target.columns)-1,
                          positive_before_listing=[row for row in violations if row['count'] > 0])
        completed.append(result)
    return completed


def main():
    scope_raw = (HERE / 'scope.json').read_bytes()
    scope = json.loads(scope_raw)
    inventory = json_ref({'sha256': INVENTORY})
    imported = json_ref({'sha256': IMPORTED_TARGETS})
    i77_ref = {'sha256': I77_BINDING, 'path': str(ARCHIVE / 'research/legacy-top10-migration-20261115/aer/definition-bindings.json')}
    i77 = json_ref(i77_ref)['bindings'][0]
    wanted = {r['id'] for r in scope['strategies']}
    index = {r['candidate_id']: r for r in inventory['strategies'] if r['candidate_id'] in wanted}
    section_42 = frozen_42()
    snapshots = snapshot_evidence()
    listings = {r['ts_code']: pd.Timestamp(r['list_date']) for r in snapshots[SNAPSHOTS[1]]['selected_directory_records']}
    core = core_checks()
    print('AER255 frozen target probes verified', flush=True)
    imported_ids = set(row['candidate_id'] for row in imported['definitions']['adaptive_etf_rotation'])
    features = {index[key]['experiment']['formula_key'].split(':')[1] for key in imported_ids}
    old_probe = original_cross_section(features)
    assert imported['source_ref']['sha256'] == old_probe['code_sha256']
    other_pools = {key: set(row['codes']) for key,row in core.items()}
    other_pools.update({key: set(row['base_quote_codes']) for key,row in snapshots.items()})
    market = lifecycle_market(section_42['codes'], other_pools)
    with ThreadPoolExecutor(max_workers=12) as pool:
        workloads = list(pool.map(read_workload, scope['comparisons']))
    by_id = defaultdict(list)
    for comparison, workload in zip(scope['comparisons'], workloads, strict=True):
        by_id[comparison['candidate_id']].append((comparison, workload))
    rows = []
    for item in scope['strategies']:
        key = item['id']
        record = index.get(key)
        contract = candidate_contracts(item, record)
        cells = by_id[key]
        workloads = [w for _,w in cells if w]
        refs = [{'comparison_id': r['comparison_id'], 'cohort': r['cohort'], **r['result_ref']}
                for r,_ in cells if r.get('result_ref')]
        evidence = {'inventory_kind': record['kind'] if record else None, 'frozen_contracts': contract,
                    'comparison_bindings': workloads}
        status = 'limited'
        flags = ['universe_coverage_unknown']
        if item['item_id'] in core:
            evidence['formation_probe'] = item['item_id']
            flags.append('hardcoded_identifier')
            reason = ('具名债金核心和权益角色的冻结代码与实输已核验。U6 匿名重命名触发缺失命名角色的显式拒绝，'
                      'U7 两次整体平移目标逐格相等，588000.SH 上市前无正目标。只覆盖声明池，未证明历史完整宇宙。')
        elif record and record['kind'] == 'imported_native_definition':
            assert key in imported_ids
            evidence['original_contract'] = record['experiment']
            evidence['original_42_pool_reference'] = 'original_42'
            evidence['original_formation_feature'] = record['experiment']['formula_key'].split(':')[1]
            artifacts = imported_formation(imported, key, {r['cohort'] for r,_ in cells}, listings)
            evidence['imported_formation_artifacts'] = artifacts
            flags.append('family_vintage_unverified')
            reason = ('原合同绑定 42 只按预登记基准及挂牌日选出的载体，冻结行情以逐日 eligible 过滤晚挂牌基金。'
                      '对照宽池发现多只后来退市基金曾合格，42 池未覆盖，归为命名池覆盖有限。固定 family 缺历史发布版本链。'
                      '补测形成清单及逐机制盲测已绑定到原公式。原始冻结表中的真实历史重分类仍未证实。')
            if any(row.get('positive_before_listing') for row in artifacts):
                status = 'fail'
                flags.append('prelisting_target')
                reason = '原冻结补测目标在基金挂牌前已给出正权重，逐格样例与目标文件摘要见证据。'
        elif contract:
            sizes = sorted({len(c['execution_codes']) for c in contract if c['execution_codes']})
            evidence['execution_pool_sizes'] = sizes
            evidence['original_snapshot_probes'] = sorted({c['snapshot_identity'] for c in contract
                                                            if c['snapshot_identity'] in snapshots})
            reason = ('逐项绑定既有公式、入口及执行载体。冻结定义使用已声明的有限载体集合，现有证据未提供'
                      '同期完整清盘／退市与家庭分类版本链。并列补测回执只证明消费冻结目标，U6/U7 单列未完成。')
        elif record and record['kind'] == 'legacy_provenance_instance':
            evidence['original_definition_refs'] = record.get('definition_refs', [])
            reason = ('站点策略 ID 已与旧研究原实例和实际补测工作负载对应。旧实例的命名载体筛选、分类历史版本及'
                      '匿名／平移行为仍缺绑定到逐比较的可执行证据。')
        elif key == i77['inventory_candidate_id']:
            evidence['reconstruction_binding_ref'] = i77_ref
            evidence['reconstruction_definition'] = i77['experiment']
            reason = ('用户批准的可执行重建沿用真实 Base 的 44 只执行载体，候选明确指定 510300.SH／511010.SH；'
                      '另有四只历史载体用于打分。旧代理与重建账户分别保留，宇宙完整性和行为盲测有缺口。')
        else:
            reason = '已绑定网站比较和当前结果引用。暂缺可逐字节对应的原策略选择器、历史载体池来源及 U6/U7 行为证据。'
        evidence['verified_workload_count'] = sum(w.get('verified') is True for w in workloads)
        evidence['unverified_workload_count'] = sum(w.get('verified') is False for w in workloads)
        rows.append({'strategy_id': key, 'item_id': item['item_id'], 'status': status,
                     'reason': reason, 'evidence': evidence, 'result_refs': refs,
                     'flags': flags})
    out = {'schema': 'aer_universe_audit_v1', 'scope_sha256': digest(scope_raw),
           'scope_source_revision': scope['source_revision'],
           'inventory_sha256': INVENTORY, 'counts': {'strategies': len(rows), 'comparisons': len(scope['comparisons']),
               'verified_workloads': sum(r['evidence']['verified_workload_count'] for r in rows)},
           'checks': {'original_42': section_42, 'market_lifecycle': market,
                      'original_snapshots': snapshots, 'legacy_cross_section_probe': old_probe, 'aer255': core},
           'imported_formation_manifest': {'sha256': IMPORTED_TARGETS, 'source_ref': imported['source_ref'],
                                           'snapshot_ref': imported['snapshot_ref'], 'protocol_ref': imported['protocol_ref']},
           'rows': rows}
    (HERE / 'universe.json').write_text(json.dumps(out, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(out['counts'], ensure_ascii=False))


if __name__ == '__main__':
    main()
