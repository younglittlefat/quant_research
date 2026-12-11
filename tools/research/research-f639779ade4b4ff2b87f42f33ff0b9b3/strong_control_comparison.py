"""Post-outcome static strong references, linked without changing the original trials."""
from copy import deepcopy
from pathlib import Path
import json
import sys

ROOT = Path.cwd().resolve()
RUN = 'research-f639779ade4b4ff2b87f42f33ff0b9b3'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CODE = ROOT / 'tools/research' / RUN
sys.path.insert(0, str(ROOT / 'tools'))
from quant_research.adapters.storage import Snapshot, RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.execution import prepare as prepare_provider, variants, account_request, request_for
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import canonical_hash
from aer_development_evaluation import evaluate

ref = session.reference
SPEC = {1: ('511010.SH', '固定五年国债'), 2: ('518880.SH', '固定黄金')}


def setup(index):
    code, name = SPEC[index]
    item = 'AER236-%02d' % index
    original = ART / 'candidates' / item
    folder = ART / 'strong-controls' / item
    report = REPORT / 'strong-controls' / item
    folder.mkdir(parents=True, exist_ok=True)
    report.mkdir(parents=True, exist_ok=True)
    original_plan = read_json(original / 'plan-input.json')
    original_providers = read_json(original / 'providers-final.json')
    original_trial = original_plan['trial_id']
    trial_id = original_trial + ('-STATIC5Y' if index == 1 else '-STATICGOLD')
    path = report / 'plan.md'
    if not path.exists():
        path.write_text('# ' + item + '：' + name + '追加强参照\n\n'
            '本比较在原候选及其经济复盘后补登记，是已暴露窗口的描述性敏感性检验。'
            '候选公式、参数、来源、真实 Base、609 日与 5 万元、三种费用/延迟情景均沿原试验；'
            '仅把原父机制匹配控制换成固定持有 ' + code + '。新控制在原 Base 各日总目标之内，'
            '按同一 63 日全资产协方差风险上限向下缩放；信息不足时回退真实 Base，绝不向上杠杆。'
            '实际 T+1/T+2 开盘、整手、佣金及容量均走原生引擎。这个强参照不是原预注册控制，'
            '不能修改原结果或构成独立样本外验证。\n', encoding='utf-8', newline='\n')
    source = read_json(ART / 'source-check.json')
    provider = deepcopy(original_providers['deployed'])
    provider.update(entrypoint=ref(CODE / 'strong_control_provider.py'),
                    dependencies=[ref(ROOT / 'src/quant_research/lanes/aer_actual.py')],
                    strategy_id='AER236/strong-reference/' + code)
    provider['config'].update(static_code=code, risk_returns_ref=source['returns'],
                              observed_ref=source['observed'])
    providers = {'deployed': original_providers['deployed'],
                 'information': original_providers['information'], 'matched': provider}
    plan = deepcopy(original_plan)
    plan['trial_id'] = trial_id
    plan['direction_id'] = 'aer236-' + ('static5-strong-reference' if index == 1 else 'staticgold-strong-reference')
    plan['expected'] = 'Post-outcome descriptive comparison of unchanged candidate against ' + name
    plan['falsifier'] = 'Candidate fails to improve net returns or risk after native ' + name + ' account costs.'
    plan['diagnostic_question'] = plan['expected']
    plan['memory_application'] += ' Supplementary strong-reference check; original outcome preserved.'
    plan['controls'] = {'matched': provider}
    plan['required_instruments']['matched'] = [code]
    plan['selection_card']['matched_controls'] = ('Supplementary static ' + code + ' at same Base gross and covariance cap; post-outcome descriptive, not original necessary control.')
    plan['data_refs'] += [ref(path), ref(CODE / 'strong_control_provider.py'),
                          ref(original / 'evaluation' / 'result.json'),
                          ref(REPORT / 'candidates' / item / 'review.md')]
    plan['diagnostic_code_ref'] = ref(Path(__file__))
    direction = deepcopy(read_json(original / 'direction-final.json'))
    direction['direction_id'] = plan['direction_id']
    direction['mechanism'] = plan['expected']
    direction['difference'] = 'Unchanged candidate; replace necessary parent matched comparator with static ' + code
    direction['priority_reason'] = 'Prior original plan called out this additional strong reference; post-outcome descriptive check.'
    direction['memory_application'] = plan['memory_application']
    write_json(folder / 'plan.json', plan)
    write_json(folder / 'providers.json', providers)
    write_json(folder / 'direction.json', direction)
    return folder, report, plan, providers, direction


def run(index):
    folder, report, plan, providers, direction = setup(index)
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    with session.session_scope(l) as timer, timer.stage('development_evaluation'):
        l.preflight()
        state = l.status()['state']
        if plan['trial_id'] not in state['trials']:
            if direction['direction_id'] not in state['directions']:
                l.direction(direction)
            l.decide({'mode': 'focused', 'direction_id': direction['direction_id'],
                      'reason': 'Prespecified strong reference mentioned in original plan; supplementary post-outcome descriptive comparison.',
                      'next_action': 'Review the full new nine-account inventory without changing original qualification.'})
            l.plan(plan)
        state = l.status()['state']
        trial = state['trials'][plan['trial_id']]
        if trial['status'] != 'completed':
            out = folder / 'evaluation'
            out.mkdir(exist_ok=True)
            with Snapshot.reuse_scope():
                request = request_for(state, plan['trial_id'], ROOT)
                prepared = {role: prepare_provider(p, request, ROOT, role=role)
                            for role, p in providers.items()}
                for role in ('information', 'matched'):
                    p = prepared[role]
                    declaration = p['details'].get('implementation', {})
                    if declaration.get('version') == 2:
                        p['details']['_implementation_check'] = prepare_check(
                            p['adapter'], p['targets'], p['details'], p['sessions'],
                            request['constraints'])
                scenarios = variants(request['execution'])
                identities = {role + ':' + variant: account_request(
                    request, providers[role], p, cost, delay)
                    for role, p in prepared.items()
                    for variant, (cost, delay) in scenarios.items()}
                accounts = {key: {'account_id': canonical_hash(identity), 'identity': identity}
                            for key, identity in identities.items()}
                spec = session.register_comparison(l, trial_id=plan['trial_id'],
                    account_root=out / 'run', accounts=accounts, candidate_role='information')
                original = ART / 'candidates' / ('AER236-%02d' % index) / 'evaluation'
                old_refs = read_json(original / 'accounts.json')
                old_store = RunStore(original / 'run')
                new_store = RunStore(out / 'run')
                reused = {}
                for role in ('deployed', 'information'):
                    for variant in scenarios:
                        key = role + ':' + variant
                        identity = identities[key]
                        account_id = canonical_hash(identity)
                        assert old_refs[key]['account_id'] == account_id, key
                        old_store.load_account(account_id, identity, required=True)
                        new_store.copy_account_from(old_store, account_id, identity)
                        manifest = new_store.root / 'accounts' / account_id / 'manifest.json'
                        old_manifest = old_store.root / 'accounts' / account_id / 'manifest.json'
                        assert ref(manifest)['sha256'] == ref(old_manifest)['sha256']
                        reused[key] = {'account_id': account_id,
                                       'original_manifest': ref(old_manifest),
                                       'copied_manifest': ref(manifest)}
                write_json(folder / 'reuse-receipt.json', {
                    'comparison_id': spec['comparison_id'], 'original_trial':
                    read_json(ART / 'candidates' / ('AER236-%02d' % index) / 'plan-input.json')['trial_id'],
                    'original_roles_reused': reused,
                    'new_roles_to_compute': ['matched:' + v for v in scenarios]})
                result, bundle, _, _ = evaluate(l, ROOT, out, l.mandate(state),
                                                  providers, trial, 'matched')
            write_json(folder / 'result-reference.json',
                       {'result': ref(out / 'result.json'), 'bundle': bundle})
        else:
            result = read_json(folder / 'evaluation' / 'result.json')
    review(index)
    return result


def review(index):
    code, name = SPEC[index]
    folder, report, plan, providers, direction = setup(index)
    out = folder / 'evaluation'
    data = read_json(out / 'development-review.json')
    result = read_json(out / 'result.json')
    roles = data['roles']
    assert len(roles) == 9 and result['development_accounts'] == 9
    def pct(x): return f'{x * 100:.3f}%'
    def gap(v): return f"{data['comparisons']['matched:' + v]['annual_return_gap'] * 100:+.3f}pp"
    a = roles['information:normal']
    b = roles['matched:normal']
    lines = ['# ' + name + '追加强参照：原生账户经济复盘', '',
        '本试验在原结果后登记；候选、Base、日历及执行引擎不变，唯一比较角色为固定 ' + code + '。'
        '该控制不追认原父机制对照，也不改变原功效、原资格、五个不同候选的计数。', '',
        '|情景/角色|年化收益|波动|最大回撤|费用CNY|现金均重|成交笔数|',
        '|---|---:|---:|---:|---:|---:|---:|']
    for variant in ('normal', 'cost', 'delay'):
        for role in ('information', 'matched', 'deployed'):
            r = roles[role + ':' + variant]
            m = r['metrics']
            lines.append(f"|{variant}/{role}|{pct(m['annual_return'])}|{pct(m['annual_volatility'])}|{pct(m['max_drawdown'])}|{r['fees_cny']:.2f}|{pct(r['mean_cash_weight'])}|{r['filled_orders']}|")
    lines += ['', '候选相对固定强参照年化差：普通 ' + gap('normal') + '，成本 ' + gap('cost') +
              '，延迟 ' + gap('delay') + '。同日目标不等于同额实际成交；两角色均受独立事前风险封顶、整手和费用影响。',
              '普通情景候选/固定参照平均现金 ' + pct(a['mean_cash_weight']) + '/' + pct(b['mean_cash_weight']) +
              '，费用 ' + f"{a['fees_cny']:.2f}/{b['fees_cny']:.2f} 元" + '。',
              '历史报价为当前保留版本，首发 PIT、开盘可成交深度及未来确认未获证明。原科学资格与本附加比较均不构成生产替代认证。']
    path = report / 'review.md'
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    analysis = {
        'hypothesis': '已暴露窗口追加固定 ' + code + ' 强参照检验；候选经济身份未变。',
        'pnl_drivers': '三情景对固定控制年化差 ' + '/'.join(gap(v) for v in ('normal','cost','delay')) +
                       '；真实 Base 的收益另列，现金与费用不相等，不能归因于信号单因子。',
        'risk_and_regimes': '普通候选/固定参照年化波动 ' + pct(a['metrics']['annual_volatility']) + '/' +
                            pct(b['metrics']['annual_volatility']) + '，最大回撤 ' +
                            pct(a['metrics']['max_drawdown']) + '/' + pct(b['metrics']['max_drawdown']) + '。',
        'cost_and_exposure': '普通候选/固定参照现金 ' + pct(a['mean_cash_weight']) + '/' +
                             pct(b['mean_cash_weight']) + '，费用 ' +
                             f"{a['fees_cny']:.2f}/{b['fees_cny']:.2f}元" + '。',
        'controls_and_qualification': '同 cohort 九账户完整；固定控制是补充描述性强参照，原必要控制及资格未变。'
                                       '同一时点与原生实施不代表第一版本 PIT 或开盘深度已认证。',
        'decision': '相对固定强参照 ' + '/'.join(gap(v) for v in ('normal','cost','delay')) +
                    '；不改原候选或原资格。历史已暴露，缺独立确认，不能认证。'
    }
    write_json(report / 'analysis.json', analysis)
    l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    body, _, _ = session.load_session(l)
    matches = [s for s in body['comparisons'] if s.get('trial_id') == plan['trial_id']]
    assert len(matches) == 1
    cid = matches[0]['comparison_id']
    with session.session_scope(l) as timer, timer.stage('economic_review'):
        refs = [ref(out / name) for name in ('result.json', 'development-review.json', 'comparisons.json',
                                           'accounts.json', 'native-audits.json')]
        er = session.economic_review(l, comparison_id=cid, report_ref=ref(path), analysis=analysis,
                                     evidence_refs=refs, output=report / 'economic-review.json')
        original = l.status()['state']['trials'][plan['trial_id']]['reflection']
        l.reflect({**original, 'trial_id': plan['trial_id'], 'observed': analysis['controls_and_qualification'],
                   'explanation': analysis['decision'], 'memory_application': plan['memory_application'],
                   'next_action': 'Preserve original and supplementary descriptive outcomes; require independent prospective evidence.',
                   'failure_boundary': analysis['decision'], 'learning_refs': [er, ref(path)]})
        write_json(report / 'comparison-id.json', {'comparison_id': cid, 'economic_review_ref': er})
        print(json.dumps({'trial': plan['trial_id'], 'comparison_id': cid,
                          'gaps_pp': {v: round(data['comparisons']['matched:' + v]['annual_return_gap']*100,3)
                                      for v in ('normal','cost','delay')},
                          'status': result['status']}, ensure_ascii=False))

if __name__ == '__main__':
    run(int(sys.argv[1]))