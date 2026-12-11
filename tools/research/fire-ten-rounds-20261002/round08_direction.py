"""FIRE76 source-only parent verification before targets; no account execution."""
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261002-08')
RUN = 'research-31231ff314a84afaa4bb40fb610b9a4b'
OUT = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'
DEST = REPORT / 'receipts/round-08/final-direction-check.json'
assert not DEST.exists()
s = CentralStore()
body, revision = s.get('research_session', 'bank_fire_cashflow/' + RUN)
assert body['status'] == 'active' and body['round_number'] == 76 and not body['comparisons']
refs = []
def local(path):
    refs.append(reference(path))
    return read_json(path)
def bind(ref):
    assert file_hash(Path(ref['path'])) == ref['sha256'], ref
    refs.append(ref)

source = local(OUT / 'source-audit-v2.json')
detail_receipt = local(OUT / 'source-detail-audit.json')
probe = local(OUT / 'formula-source-probe-v1.json')
component = local(OUT / 'source-components.json')
correction = local(OUT / 'source-semantics-correction-v2.json')
for doc in (source, detail_receipt, probe):
    assert not any(doc[k] for k in ('rankings_generated', 'targets_generated', 'returns_observed'))
    for key, ref in doc.items():
        if key.endswith('_ref'):
            bind(ref)
assert not component['targets_generated'] and not component['returns_observed']
bind(component['manifest_ref'])
assert correction['sourcecalls_actual_old_label_withdrawn']
bind(correction['correction_of']); bind(correction['preserved_failure'])
assert len(source['rows']) == len(probe['rows']) == 85
assert all(r['pool'] >= 40 and r['industry_capacity'] >= 10 for r in source['rows'])
price = [r for r in probe['rows'] if r['key'] == 'common_tail_coskeW' and not r['warmup']]
tax = [r for r in probe['rows'] if r['key'] == 'deferred_tax_net_stability']
assert len(price) == 15 and len(tax) == 17
assert all(r['sameownmask_count_min'] >= 90 and r['coskew_decomposition_max_abs_error'] < 1e-12 for r in price)
assert all(r['centered_mean_max'] < 1e-12 for r in price)
assert len(detail_receipt['summaries']) == 68
financial = pd.read_parquet(detail_receipt['source_pool_ref']['path'])
assert len(financial) == detail_receipt['rows'] == 52530
assert not financial.duplicated(['key', 'formation_date', 'ts_code']).any()
assert (financial.prior64_balance_fiscal_end == financial.end_date - pd.DateOffset(years=1)).all()
assert financial.prior64_balance_total_assets.gt(0).all()
assert (financial.prior64_balance_visible < financial.formation_date).all()
assert (financial.cash76_visible < financial.formation_date).all()
assert (financial.cash76_available <= financial.formation_date).all()
assert (financial.available_at <= financial.formation_date).all()
assert (financial.formation_date - financial.end_date).dt.days.between(0,550).all()
assert financial.cash76_comp_type.astype(str).eq('1').all()
assert not financial.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托').any()
assert financial.cash76_n_cashflow_act.eq(financial.cash75_n_cashflow_act).all()
manifest = local(OUT / 'provider-cashcomponents-manifest-v2.json')
assert not manifest['errors'] and len(manifest['pages']) == 40
assert not any(manifest[k] for k in ('targets_called','accounts_called','returns_seen'))
requested = manifest['fields'].split(',')
chunks = []
for page in manifest['pages']:
    bind({'path':page['path'], 'sha256':page['sha256']})
    raw_page = read_json(Path(page['path']))
    assert page['fields'] == raw_page['data']['fields'] == requested
    assert len(raw_page['data']['items']) == page['rows']
    if page['rows']:
        chunks.append(pd.DataFrame(raw_page['data']['items'], columns=requested))
raw = pd.concat(chunks, ignore_index=True)
for column in ('ann_date','f_ann_date','end_date'):
    raw[column] = pd.to_datetime(raw[column], errors='coerce')
raw = raw[raw.report_type.astype(str).eq('1') & raw.end_date.dt.month.eq(12) & raw.end_date.dt.day.eq(31)].copy()
raw['visible'] = raw[['ann_date','f_ann_date']].max(axis=1)
raw = raw.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'], keep='last')
assert len(raw) == component['company_years'] == 35829
a = FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'), initial_cash=1e6))
ix = a.market.calendar.searchsorted(raw.visible.to_numpy(), side='right')
raw['available'] = pd.to_datetime([a.market.calendar[i] if i<len(a.market.calendar) else pd.NaT for i in ix])
fields = {
    'nonminor_mixed_payment':['c_pay_dist_dpcp_int_exp','incl_dvd_profit_paid_sc_ms'],
    'reported_working_cash':['im_net_cashflow_oper_act','net_profit','decr_inventories','decr_oper_payable','incr_oper_payable'],
    'deferred_tax_net_stability':['decr_def_inc_tax_assets','incr_def_inc_tax_liab','n_cashflow_act'],
    'inorganic_cash_budget':['n_cashflow_act','n_disp_subs_oth_biz','c_pay_acq_const_fiolta'],
}
all_fields = sorted(set(c for cs in fields.values() for c in cs))
for column in all_fields:
    raw[column] = pd.to_numeric(raw[column], errors='coerce')
joined = financial.merge(raw[['ts_code','end_date','visible','available','comp_type',*all_fields]], on=['ts_code','end_date'], validate='many_to_one')
assert len(joined) == len(financial)
assert joined.cash76_visible.eq(joined.visible).all() and joined.cash76_available.eq(joined.available).all()
assert joined.cash76_comp_type.astype(str).eq(joined.comp_type.astype(str)).all()
for key, columns in fields.items():
    rows = joined[joined.key.eq(key)]
    for column in columns:
        assert rows['cash76_' + column].notna().all() and rows['cash76_' + column].eq(rows[column]).all(), (key,column)
asset = stocks.annual_source(a.context.snapshot('stocks'), 'balance_detail', ['total_assets'])
asset['previous_fiscal'] = asset.end_date
asset.end_date += pd.DateOffset(years=1)
j = financial.merge(asset, on=['ts_code','end_date'], how='left', validate='many_to_one')
assert j.prior64_balance_total_assets.eq(j.total_assets).all()
assert j.prior64_balance_fiscal_end.eq(j.previous_fiscal).all()
assert j.prior64_balance_visible.eq(j.balance_detail_visible).all()
minor = financial[financial.key.eq('nonminor_mixed_payment')]
assert minor.cash76_c_pay_dist_dpcp_int_exp.gt(0).all()
assert minor.cash76_incl_dvd_profit_paid_sc_ms.ge(0).all()
assert minor.cash76_incl_dvd_profit_paid_sc_ms.le(minor.cash76_c_pay_dist_dpcp_int_exp).all()
inorganic = financial[financial.key.eq('inorganic_cash_budget')]
assert inorganic.cash76_c_pay_acq_const_fiolta.ge(0).all()
assert all(r['capture_CFO_equal'] == r['rows'] for r in detail_receipt['summaries'])
originals = local(OUT / 'history-originals.json')
assert len(originals['queries']) == 17
exact_hashes = set()
for ref in originals['references']:
    assert file_hash(Path(ref['readback'])) == ref['sha256']
    assert file_hash(s.resolve(ref['sha256'])) == ref['sha256']
    refs.append(reference(Path(ref['readback']))); exact_hashes.add(ref['sha256'])
entry = local(OUT / 'history-entry-originals.json')
assert entry['previous_run'] == 'research-4f336a16ee924bf885421c11ba8b3b7d' and len(entry['refs']) == 10
exact = local(OUT / 'history-exact-originals.json')
assert len(exact['previous_comparisons']) == 5 and exact['previous_trial_count'] == 0
for r in entry['refs'] + exact['refs']:
    assert file_hash(Path(r['restored'])) == r['original']['sha256']
    assert file_hash(s.resolve(r['original']['sha256'])) == r['original']['sha256']
    refs.append(reference(Path(r['restored']))); exact_hashes.add(r['original']['sha256'])
extra = local(OUT / 'history-extra-originals.json')
projection_count = 0
for r in extra['rows']:
    p = Path(r['readback']); refs.append(reference(p))
    if p.name == 'database-projection.json':
        projection_count += 1  # Current MySQL projection is not the old declared object's bytes.
    else:
        assert file_hash(p) == r['sha256']
        assert file_hash(s.resolve(r['sha256'])) == r['sha256']
        exact_hashes.add(r['sha256'])
refs.append(reference(ROOT / 'artifacts/fire-ten-rounds-20261002/round08-history-legacy-tax-projection.json'))
rep_ref = local(CHILD / 'reports' / RUN / 'receipts/representative.json')
bind(rep_ref); rep = local(Path(rep_ref['path']))
assert rep['initial_cash'] == 1e6 and rep['adapter_engine'] == 'FIRERound6'
steps = {'archive','audit','comparison','prepare','readback','replay','report'}
assert set(rep['steps']) == steps and all(row['status'] == 'passed' for row in rep['steps'].values())
for path, sha in rep['flow_identity'].items():
    assert file_hash(ROOT / 'src/quant_research' / path) == sha == file_hash(CHILD / 'src/quant_research' / path)
refs.extend(ref for step in rep['steps'].values() for ref in step['evidence_refs'])
refs.extend(rep['bindings'][key] for key in ('reference_manifest','study_ref'))
refs.extend(reference(CHILD / 'tools/research' / RUN / name) for name in ('sources.py','policy.py','study.py','common.py','capture_sources.py','source_build.py','source_audit.py','formula_source_probe.py'))
refs.extend(reference(CHILD / 'reports' / RUN / name) for name in ('plan-draft.md','plan-clarification-v2.md'))
review = REPORT / 'round-08-final-direction-review.md'
review.write_text('''# FIRE76 收益前方向核验

父只读核验中央仍为0新候选比较，代表账户七步与父/子当前公共源码绑定通过。五方向采用四个来源问题加一灵活项的收益前调整；01/02/03/05保留variant，04为当前检索范围内new。前驱五项完整机器/人读复盘、五项原生计划/结果和精确相关历史已回读；旧库当前投影与旧SHA原件分列，检索未命中不证明新颖性。

85组形成来源、68组财务共同池共52,530行已逐值核对40张成功原始回复页，年度、comp_type、各自可见日、下一会话可用日、前一年资产原值与原可见日均相符；29个请求字段与各页实际字段一致。35,829公司年度是来源覆盖，不是独立事件。财务共同池每形成排除实际金融标签，缺值不填零；新旧直接CFO相等不能认证首次披露PIT。首次SSL错误、初稿取得/处置双列池不足21及请求次数错误标签均保留，更正不抹旧字节。

01是原值共同三阶矩，含线性beta乘peer三阶矩；15个非预热形成共同池1076—1575、同mask至少100有效会话，分解最大误差4.50e-15。不是去beta、不是只看下跌；低beta、原值低方差、自身偏度是必要控制。首两形成共同预热，首次新信号2022-07-06。

02扣少数股东现金后的P−M仍含利息及其他利润实付，不能称母公司普通股分红或现金上划。03严格使用间接CFO和三个有符号列示营运调节，decr_oper_payable按官方中文为应收减少；必要CFO控制也为间接CFO。04低净递延税调节允许互抵，来源池有9905个异号公司形成、4个非零精确抵消，均非独立公司数；须在实际选择及账户解释分量、同分和行业，不能称低税务不确定性。05保留有符号取得业务净支付，固定购建支出控制不等完整FCF；处置款缺值不能填零。

100万元、969会话、原14槽、容量/费用/提款、真实每日Base与原科学门保持。50%股票十股各5%、35/15两债为本轮设计选择，非新长期约束；raw排序、行业最多2、代码升序同分、reverse仅倒主分，两债holding语义均已核代码。五方向全五项共同Holm另汇总；原生单项family=1不作批次晋级。固定形成来源次数不替代目标差、成交、活动或功效。

准许按当前澄清版冻结并prepare；须核实际全部目标及声明后，才运行第一项完整比较并先完成经济复盘。后四项等待父核首项解释。当前核验未生成目标或账户，未观察本轮候选收益；之后的通过或失败必须对应原账。没有正式替代或新认证Base结论。
''', encoding='utf-8')
refs.extend([reference(Path(__file__)), reference(review)])
refs = list({(r['path'],r['sha256']):r for r in refs}.values())
archive = s.archive_evidence(refs, ROOT)
s.resolve_many(ref['sha256'] for ref in refs)
write_json(DEST, {
    'sequence':8,'run_id':RUN,'session_revision':revision,'checked_at':datetime.now(timezone.utc).isoformat(),
    'candidate_comparisons_at_read':0,'source_formation_rows':85,'financial_formation_groups':68,
    'financial_rows_checked_against_original_pages_and_prior_assets':len(financial),
    'successful_response_pages':len(manifest['pages']),'requested_fields':len(requested),'raw_request_count':'not directly instrumented; see correction',
    'price_nonwarmup_formations':len(price),'minimum_paired_price_sessions':min(r['sameownmask_count_min'] for r in price),
    'maximum_coskew_identity_error':max(r['coskew_decomposition_max_abs_error'] for r in price),
    'tax_opposite_sign_company_formations':sum(r['opposite_sign_count'] for r in tax),
    'tax_exact_nonzero_cancellation_company_formations':sum(r['exact_cancel_nonzero_count'] for r in tax),
    'history_exact_unique_objects_verified':len(exact_hashes),'legacy_current_projections':projection_count,
    'representative_steps':{k:rep['steps'][k]['status'] for k in sorted(steps)},
    'parent_backtests':0,'NAS_readback':True,'archive':archive,'refs':refs,
    'status':'approved for unchanged freeze and target prepare; first complete comparison and review before remaining four',
    'limits':'Current vendor revisions and exposed cohort; incomplete history search does not certify novelty. Partial cash components and net tax cancellation limits remain; no formal eligibility or replacement granted.'
})
s.archive_evidence([reference(DEST)], ROOT); s.resolve(reference(DEST)['sha256'])
print('FIRE76 direction passed', len(financial), 'financial rows, 40 source pages, seven representative steps, NAS; no parent backtest', flush=True)
