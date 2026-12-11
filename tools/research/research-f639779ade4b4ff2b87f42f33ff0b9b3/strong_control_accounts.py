"""Independent native static controls for the original AER236-01/02 candidates."""
from pathlib import Path
import json
import sys

ROOT = Path.cwd().resolve()
RUN = 'research-f639779ade4b4ff2b87f42f33ff0b9b3'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
sys.path.insert(0, str(ROOT / 'tools'))
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.execution import prepare, variants, account_request, request_for, session_identity
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics, paired_metrics
from quant_research.runner import execute_account, frame_identity
from aer_development_evaluation import financial_review, required_sleeve_participation

ref = session.reference
SPEC = {1: ('511010.SH', '固定五年国债'), 2: ('518880.SH', '固定黄金')}


def pct(value):
    return f'{value * 100:.3f}%'


def run(index):
    code, name = SPEC[index]
    item = 'AER236-%02d' % index
    original = ART / 'candidates' / item
    out = ART / 'strong-controls' / item / 'native-evaluation'
    report = REPORT / 'strong-controls' / item
    out.mkdir(parents=True, exist_ok=True)
    report.mkdir(parents=True, exist_ok=True)
    provider = read_json(ART / 'strong-controls' / item / 'providers.json')['matched']
    original_plan = read_json(original / 'plan-input.json')
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']
    request = request_for(state, original_plan['trial_id'], ROOT)
    frozen = read_json(ART / 'strong-controls' / 'freeze' / 'inventory.json')['items'][item]
    assert frozen['original_trial'] == original_plan['trial_id'] and frozen['static_code'] == code
    assert ref(Path(__file__)) == frozen['execution_code_ref']
    assert ref(ROOT / 'tools/research' / RUN / 'strong_control_provider.py') == frozen['provider_ref']
    with Snapshot.reuse_scope():
        static = prepare(provider, request, ROOT, role='matched')
        old_providers = read_json(original / 'providers-final.json')
        base = prepare(old_providers['deployed'], request, ROOT, role='deployed')
        assert static['sessions'].equals(base['sessions']) and len(static['sessions']) == 609
        assert static['adapter'].sources == base['adapter'].sources
        assert session_identity(static) == session_identity(base)
        assert frame_identity(static['targets']) == frozen['static_targets_sha256']
        assert frame_identity(static['details']['receipt']) == frozen['static_receipt_sha256']
        static['details']['_implementation_check'] = prepare_check(
            static['adapter'], static['targets'], static['details'], static['sessions'],
            request['constraints'])
        static['targets'].rename_axis('trade_date').reset_index().to_parquet(
            out / 'targets-static.parquet', index=False)
        static['details']['receipt'].to_parquet(out / 'receipt-static.parquet', index=False)
        store = RunStore(out / 'run')
        old_store = RunStore(original / 'evaluation' / 'run')
        old_refs = read_json(original / 'evaluation' / 'accounts.json')
        tables = {}
        identities = {}
        refs = {}
        audits = {}
        implementation = {}
        manifest_refs = {}
        for variant, (cost, delay) in variants(request['execution']).items():
            identity = account_request(request, provider, static, cost, delay)
            account_id = canonical_hash(identity)
            key = 'matched:' + variant
            assert frozen['accounts'][key]['account_id'] == account_id
            assert canonical_hash(frozen['accounts'][key]['identity']) == canonical_hash(identity)
            _, refs[key] = execute_account(static['adapter'], store, store, account_id,
                identity, static['targets'], static['details'], cost=cost, delay=delay,
                withdrawal=False)
            tables[key], manifest = store.load_account(account_id, identity, required=True)
            audit = static['adapter'].audit(tables[key], static['targets'], cost)
            assert audit['status'] == 'passed'
            audits[key] = audit
            identities[key] = identity
            implementation[key] = required_sleeve_participation(static['targets'],
                tables[key], [code], check=static['details']['_implementation_check'], delay=delay)
            assert implementation[key]['passed']
            manifest_refs[key] = ref(store.root / 'accounts' / account_id / 'manifest.json')
            for role in ('deployed', 'information'):
                old_key = role + ':' + variant
                old_id = old_refs[old_key]['account_id']
                old_manifest_path = old_store.root / 'accounts' / old_id / 'manifest.json'
                assert ref(old_manifest_path)['sha256'] == old_refs[old_key]['manifest_sha256']
                old_manifest = read_json(old_manifest_path)
                old_tables, old_loaded = old_store.load_account(old_id, old_manifest['identity'], required=True)
                assert old_loaded['audit']['status'] == 'passed'
                assert old_tables['daily_equity'].trade_date.equals(tables[key]['daily_equity'].trade_date)
                tables[old_key] = old_tables
                identities[old_key] = old_manifest['identity']
                manifest_refs[old_key] = ref(old_manifest_path)
        financial = financial_review(tables, 'matched', initial_cash=50000.,
                                     scenarios=('normal', 'cost', 'delay'), identities=identities)
        result = {'scope': 'Post-outcome supplementary native static reference, not a registered trial or independent candidate; original five formal comparisons and qualification unchanged.',
                  'original_trial': original_plan['trial_id'], 'cohort_sessions': 609,
                  'initial_cash': 50000., 'static_code': code,
                  'accounts_computed': 3, 'original_accounts_reused': 6,
                  'account_manifest_refs': manifest_refs, 'static_account_refs': refs,
                  'static_native_audits': audits, 'static_required_participation': implementation,
                  'metrics': {key: metrics(table['daily_equity'].daily_return.to_numpy())
                              for key, table in tables.items()},
                  'comparisons': {role + ':' + variant: paired_metrics(
                      tables['information:' + variant]['daily_equity'],
                      tables[role + ':' + variant]['daily_equity'])
                      for role in ('deployed', 'matched')
                      for variant in ('normal', 'cost', 'delay')},
                  'financial_review': financial,
                  'review_path': str(report / 'review.md'),
                  'freeze_bundle_ref': ref(ART / 'strong-controls' / 'freeze-bundle-ref.json')}
        write_json(out / 'result.json', result)
    bundle = CentralStore().freeze_tree(out)
    write_json(ART / 'strong-controls' / item / 'bundle-ref.json', bundle)
    render(index, result, bundle)
    session.record_delivery(ledger, item_id=item + '-static-strong-reference',
        classification='duplicate', status='completed', result_ref=ref(out / 'result.json'))
    session.record_evidence(ledger, evidence_kind='returns',
        evidence_refs=[ref(out / 'result.json'), ref(report / 'review.md'), bundle])
    print(json.dumps({'item': item, 'static_code': code, 'new_accounts': 3,
                      'reused_accounts': 6,
                      'gaps_pp': {v: round(result['comparisons']['matched:' + v]['annual_return_gap'] * 100, 3)
                                  for v in ('normal', 'cost', 'delay')},
                      'bundle': bundle}, ensure_ascii=False))


def render(index, result, bundle):
    code, name = SPEC[index]
    item = 'AER236-%02d' % index
    report = REPORT / 'strong-controls' / item
    out = ART / 'strong-controls' / item / 'native-evaluation'
    role = result['financial_review']['roles']
    summary = result['financial_review']['account_summary']['roles']
    lines = ['# ' + name + '追加原生强参照', '',
        '原候选同609日、5万元、真实Base与三情景均保留；只新计算 ' + code +
        ' 固定持有控制的3个原生账户，并以原账户manifest逐SHA核验复用候选/Base共6账。'
        '本附加比较在原结果后进行，未注册为新trial或公共comparison，不进入N/M/R及原科学资格。', '',
        '|情景/角色|年化收益|波动|最大回撤|现金均重|费用CNY|成交笔数|',
        '|---|---:|---:|---:|---:|---:|---:|']
    for variant in ('normal', 'cost', 'delay'):
        for r in ('information', 'matched', 'deployed'):
            x = role[r + ':' + variant]
            m = result['metrics'][r + ':' + variant]
            lines.append(f"|{variant}/{r}|{pct(m['annual_return'])}|{pct(m['annual_volatility'])}|{pct(m['max_drawdown'])}|{pct(summary[r + ':' + variant]['periods']['full_cohort']['mean_cash_weight'])}|{x['fees_cny']:.2f}|{x['filled_orders']}|")
    lines += ['', '候选相对固定强参照普通/成本/延迟年化差：' + '/'.join(
        f"{result['comparisons']['matched:' + v]['annual_return_gap']*100:+.3f}pp"
        for v in ('normal', 'cost', 'delay')) + '。', '',
        '普通情景新规则段实持与盈亏：']
    lines += ['', '两段原生账户摘要（普通情景，新规则段不重新起账）：',
              '|角色/切片|交易日|现金均重|主要实际权重|资产净贡献|费用CNY|',
              '|---|---:|---:|---|---|---:|']
    for r in ('information', 'matched', 'deployed'):
        for period in ('full_cohort', 'new_rule'):
            x = summary[r + ':normal']['periods'][period]
            weights = '、'.join(f'{k} {pct(v)}' for k, v in sorted(
                x['mean_asset_weights'].items(), key=lambda pair: -pair[1])[:4])
            pnl = '、'.join(f'{k} {v:+.2f}元' for k, v in sorted(
                x['asset_pnl_cny'].items(), key=lambda pair: -abs(pair[1]))[:4])
            lines.append(f"|{r}/{period}|{x['sessions']}|{pct(x['mean_cash_weight'])}|{weights}|{pnl}|{x['native_flow_totals'].get('commission_cny',0):.2f}|")
    normal = result['comparisons']['matched:normal']['annual_return_gap']
    cost = result['comparisons']['matched:cost']['annual_return_gap']
    delay = result['comparisons']['matched:delay']['annual_return_gap']
    candidate = role['information:normal']
    control = role['matched:normal']
    ca = result['metrics']['information:normal']
    cm = result['metrics']['matched:normal']
    parent = read_json(REPORT / 'candidates' / item / 'analysis.json')
    sentence = ('三情景均胜固定强参照，仍只视为已暴露历史组合线索。'
                if min(normal, cost, delay) > 0 else
                '三情景未持续胜固定强参照，固定载体机会成本削弱原候选解释。')
    sections = {
        '假设与历史判断': '原候选公式和原必要父对照保持冻结。本次追加固定 ' + code +
                          '，只问状态选择是否胜全天候持有；这是原结果后的描述性敏感性分析。',
        '盈亏来源': '普通候选/固定控制年化 ' + pct(ca['annual_return']) + '/' + pct(cm['annual_return']) +
                    '，净差 ' + f'{normal*100:+.3f}pp' +
                    '。上表逐资产净贡献已经包含成交、持仓与费用；原父对照的贡献仍以原复盘为准。',
        '风险与阶段': '普通候选/固定控制波动 ' + pct(ca['annual_volatility']) + '/' +
                      pct(cm['annual_volatility']) + '，最大回撤 ' +
                      pct(ca['max_drawdown']) + '/' + pct(cm['max_drawdown']) +
                      '；成本/延迟相对差 ' + f'{cost*100:+.3f}/{delay*100:+.3f}pp' +
                      '。逐年表现见原生review JSON，已暴露路径不可当作独立阶段验证。',
        '费用与两段暴露': '普通候选/固定控制成交 ' +
                          f"{candidate['filled_orders']}/{control['filled_orders']}笔" +
                          '，费用 ' + f"{candidate['fees_cny']:.2f}/{control['fees_cny']:.2f}元" +
                          '，全期现金 ' + pct(summary['information:normal']['periods']['full_cohort']['mean_cash_weight']) + '/' +
                          pct(summary['matched:normal']['periods']['full_cohort']['mean_cash_weight']) + '。上表另列同账新规则切片。',
        '控制与资格': '候选、固定控制、真实Base三角色同609日/5万元原生三情景；'
                      '新算固定控制三账、旧候选/Base六账经manifest SHA复用。'
                      '附加对照不改变原trial和N/M/R、原1pp/80%功效、PIT、容量及未来确认资格。',
        '研究决策': sentence + '普通/成本/延迟相对固定 ' + code + ' 为 ' +
                    '/'.join(f'{v*100:+.3f}pp' for v in (normal,cost,delay)) +
                    '；原候选独立判断：' + parent['decision']
    }
    for title, value in sections.items():
        lines += ['', title + '：' + value]
    lines += ['', '原始静态仓位沿真实Base各日总目标，并以同一63日44资产协方差风险上限仅向下缩放；'
              '预热不足回退Base，100股整手及佣金最低5元均由原执行引擎处理。'
              '该历史路径已暴露，第一版本PIT与开盘容量未认证；现金、风险、持仓和费用差异限制信号因果归因。',
              '', '追加账户及逐SHA复用原件：`' + str((out / 'result.json').relative_to(ROOT)).replace('\\','/') +
              '`；NAS bundle SHA256 `' + bundle['sha256'] + '`。']
    (report / 'review.md').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')

if __name__ == '__main__':
    run(int(sys.argv[1]))