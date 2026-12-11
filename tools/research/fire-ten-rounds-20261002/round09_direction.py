"""Seal FIRE77 source-only direction approval, before any candidate target."""
from datetime import datetime, timezone
from pathlib import Path
import ast
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-09')
RUN = 'research-8f71cf0e948e4323b0b41952c98a1ba6'
OUT = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
DEST = REPORT / 'receipts/round-09/final-direction-check.json'
assert not DEST.exists()
s = CentralStore()
body, revision = s.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and body['round_number'] == 77 and not body['comparisons']
refs = []
def local(path):
    refs.append(reference(path))
    return read_json(path)
def bind(ref):
    assert file_hash(Path(ref['path'])) == ref['sha256'], ref
    refs.append(ref)

raw = local(REPORT / 'receipts/round-09/source-raw-row-check.json')
assert raw['status'] == 'passed' and raw['NAS_readback'] and raw['financial_rows_checked'] == 50139
assert raw['cash76_original_response_pages'] == raw['FIRE58_original_cashflow_response_pages'] == 40
assert raw['tax_comp_type_captured'] is False
for ref in raw['refs']:
    bind(ref)
inventory = local(OUT / 'draft-original-inventory-v1.json')
assert not inventory['returns_observed_for_current_round'] and not inventory['targets_generated']
for ref in inventory['refs']:
    bind(ref)
plan_path = CHILD / 'reports' / RUN / 'plan-draft-v2.md'
assert file_hash(plan_path) == '74564cc880695e6f8fa5d191b72ddfa9737250c581d142648aa9d959de7a13cd'
refs.append(reference(plan_path))
syntax = local(OUT / 'ast-before-freeze.json')
assert syntax['status'] == 'passed' and not syntax['rankings_generated'] and not syntax['returns_observed']
for ref in syntax['files']:
    bind(ref)
    ast.parse(Path(ref['path']).read_text(encoding='utf-8'))

source = local(OUT / 'source-audit-v2.json')
assert not any(source[k] for k in ('targets_generated', 'rankings_generated', 'returns_observed'))
assert len(source['rows']) == 85
assert all(row['pool'] >= 40 and row['industry_capacity'] >= 10 for row in source['rows'])
a = FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'), initial_cash=1e6))
tail = [row for row in source['rows'] if row['key'] == 'ordinal_joint_tail' and not row['warmup']]
assert len(tail) == 15
for row in tail:
    day = pd.Timestamp(row['formation'])
    pos = a.market.calendar.get_loc(day)
    assert row['window_sessions'] == 120 and row['valid_min'] >= 90
    assert pd.Timestamp(row['window_start']) == a.market.calendar[pos - 120]
    assert pd.Timestamp(row['window_end']) == a.market.calendar[pos - 1]
    assert row['tail_source']['peer_min'] >= 20
    assert row['tail_source']['quantile_algorithm'] == 'numpy linear25% commonownvalidmask strict<;exacttiesexcluded'
pool = pd.read_parquet(OUT / 'source-common-pool-v2.parquet')
annual = pool[pool.source_key.eq('portfolio_annual_cash_floor')]
values = annual[['annual0', 'annual1', 'annual2']].to_numpy(float)
assert np.isfinite(values).all() and (values > 0).all()
assert np.allclose(values.min(axis=1), annual.cash_min, rtol=1e-12, atol=1e-14)
assert np.allclose(values.mean(axis=1), annual.cash_mean, rtol=1e-12, atol=1e-14)
annual_rows = [row for row in source['rows'] if row['key'] == 'portfolio_annual_cash_floor']
for row in annual_rows:
    group = annual[annual.formation_date.eq(pd.Timestamp(row['formation']))]
    x = group[['annual0', 'annual1', 'annual2']].to_numpy(float)
    detail = row['annual_source']
    assert len(group) == row['pool']
    assert abs(float(x.sum(axis=0).min()) - detail['pool_min_of_sum']) < 1e-10
    assert abs(float(x.min(axis=1).sum()) - detail['pool_sum_of_min']) < 1e-10
    assert detail['complement_gap'] > 0
detail = local(OUT / 'input-detail-v1.json')
platforms = [row for row in detail['rows'] if row['key'] == 'investment_cash_book_gap']
assert len(platforms) == 17
assert [row['zero_net_platform']['industry_capacity'] for row in platforms[:2]] == [8, 9]
assert all(row['zero_net_platform']['industry_capacity'] >= 10 for row in platforms[2:])

exact_hashes = set()
for name in ('history-originals.json', 'history-focused-originals.json'):
    history = local(OUT / name)
    for ref in history['references']:
        assert file_hash(Path(ref['readback'])) == ref['sha256']
        assert file_hash(s.resolve(ref['sha256'])) == ref['sha256']
        refs.append(reference(Path(ref['readback'])))
        exact_hashes.add(ref['sha256'])
entry = local(OUT / 'history-entry-originals.json')
assert entry['previous_run'] == 'research-31231ff314a84afaa4bb40fb610b9a4b' and len(entry['refs']) == 10
for ref in entry['refs']:
    assert file_hash(Path(ref['restored'])) == ref['original']['sha256']
    assert file_hash(s.resolve(ref['original']['sha256'])) == ref['original']['sha256']
    refs.append(reference(Path(ref['restored'])))
    exact_hashes.add(ref['original']['sha256'])
campaigns = local(OUT / 'history-previous-campaign-originals.json')
assert campaigns['previous_run'] == entry['previous_run'] and campaigns['trial_count'] == 0
assert len(campaigns['actual_campaigns']) == 10
for ref in campaigns['actual_campaigns']:
    assert file_hash(Path(ref['restored'])) == ref['sha256']
    assert file_hash(s.resolve(ref['sha256'])) == ref['sha256']
    refs.append(reference(Path(ref['restored'])))
    exact_hashes.add(ref['sha256'])

rep_ref = local(CHILD / 'reports' / RUN / 'receipts/representative.json')
bind(rep_ref)
rep = local(Path(rep_ref['path']))
steps = {'archive', 'audit', 'comparison', 'prepare', 'readback', 'replay', 'report'}
assert rep['initial_cash'] == 1e6 and rep['adapter_engine'] == 'FIRERound6'
assert set(rep['steps']) == steps and all(value['status'] == 'passed' for value in rep['steps'].values())
for path, sha in rep['flow_identity'].items():
    assert file_hash(ROOT / 'src/quant_research' / path) == sha == file_hash(CHILD / 'src/quant_research' / path)
refs.extend(ref for step in rep['steps'].values() for ref in step['evidence_refs'])
refs.extend(rep['bindings'][key] for key in ('reference_manifest', 'study_ref'))
for name in ('source-supplement-v1.json', 'source-semantics77-v2.json', 'tax-source-audit-v1.json'):
    local(OUT / name)

review = REPORT / 'round-09-final-direction-review.md'
review.write_text('''# FIRE77 收益前方向核验

父核验中央仍为零候选比较，代表账户七步与当前父/子公共源码绑定通过。完整v2计划及四份私有实现按原SHA封存；本轮85组共同来源检查、三项财务51组共50,139条公司形成记录已独立逐值匹配两批80张原回复页。当年/恰前一年报表、各自原可见日与下一会话可用日、前一年资产原值及实际每形成行业均核对；04旧p_cash原页未捕获comp_type，不能将02/03的工业1声明扩大到它。当前供应商修订资料仍不是首发PIT。

前驱五份最新机器/人读复盘和五份native campaign原计划/结果已逐SHA回读；无独立trial不等没有原件。精确主题检索有界，不证明全史新颖。两项历史实质变体01/05、两项来源问题02/03及灵活04的分工允许；租入字段来源不足的草案已零账户撤回，不凑交付数。

01是同有效mask的线性25%分位严格下尾联合频率，不是渐近尾部依赖或beta中性。15个新规则形成均使用截至前一会话的120实际会话，至少90有效、至少20其他peer；两端边际频率与分位点同值保留。同mask连续下行矩、低beta、原值低方差是必要控制，首两形成共同预热。

02保留纯低|C+S|假设，并执行现金分量、有符号投资调节、CFO、低毛规模四强控。后15形成的精确零净差平台行业容量足够十股，代码/行业规则可能主导平台内选择，不能称连续现金兑现优先；来源行不等独立事件。03在至少一年明确非零FV业务的共同池内问跨年调节变化，04问各项税费支付变化；均保留金额规模、成长和分类范围限制，不称已证明会计风险或有效税率。

05为逐槽依赖已选三维年度现金向量的弱年目标，不是旧F65季度四槽换桶；保留variant关系和逐股最弱年、三年均值、TTM对照。全共同池年度向量的min/mean与既有单位变换结果在明示浮点容差内相符，各形成有跨发行人弱年不重合的来源空间，尚未排序或生成目标。三年均值二级同分与父策略代码规则不同，目标trace须说明是否实际改变选择；greedy并非全局最优，历史实付不保证未来分配。

40%股票十股等权、两债35%/15%、约10%当时NAV目标现金是收益前配置取舍。它不是固定8万元加2万元，也不保证无强卖；原生提款阈值、100万元、969会话、14正数量槽、真实每日Base和全部科学门保持。来源统计、目标干预、成交、活动与功效分开；全五项共同Holm只作旧窗描述。

准许在保持此计划与公式的前提下冻结并prepare全部角色。实际目标、实现声明和同分trace经核对后先运行01完整比较并立即复盘，父核第一项解释后才运行后四。原租入撤回、统计字段TypeError、官方字段substring误中、历史编号及模板引用更正保留；此核验未重算任何策略账户，不授予科学资格或正式替代。
''', encoding='utf-8')
refs += [reference(review), reference(Path(__file__))]
refs = list({(ref['path'], ref['sha256']): ref for ref in refs}.values())
archive = s.archive_evidence(refs, ROOT)
s.resolve_many(ref['sha256'] for ref in refs)
write_json(DEST, {
    'sequence': 9, 'run_id': RUN, 'session_revision': revision,
    'checked_at': datetime.now(timezone.utc).isoformat(), 'candidate_comparisons_at_read': 0,
    'status': 'approved to freeze unchanged definitions and prepare targets; first comparison review before remaining four',
    'financial_rows_checked': 50139, 'original_pages_checked': 80,
    'source_formation_groups': 85, 'active_price_formations': 15,
    'annual_cash_source_rows': len(annual), 'history_exact_unique_objects_verified': len(exact_hashes),
    'representative_steps': {key: rep['steps'][key]['status'] for key in sorted(steps)},
    'parent_backtests': 0, 'NAS_readback': True, 'archive': archive, 'refs': refs
})
s.archive_evidence([reference(DEST)], ROOT)
s.resolve(reference(DEST)['sha256'])
print('FIRE77 final source direction approved; 85 groups, 50139 financial rows, 80 original pages, seven representative steps.', flush=True)
