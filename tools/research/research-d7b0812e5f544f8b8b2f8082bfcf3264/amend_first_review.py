"""Append a six-field correction for AER239-01 without rewriting the registered review."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-d7b0812e5f544f8b8b2f8082bfcf3264'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN / 'candidates/AER239-01'
OUT = ART / 'candidates/AER239-01/evaluation'
TRIAL = 'AER239-GOLD_BREADTH_DEFENSE-DEVELOPMENT'
original = read_json(REPORT / 'analysis.json')
assert (REPORT / 'economic-review.json').is_file()
assert not (REPORT / 'analysis-addendum.json').exists()
review = read_json(OUT / 'development-review.json')
summary = review['account_summary']['roles']
fees_i = summary['information:normal']['periods']['new_rule']['native_flow_totals']['commission_cny']
fees_m = summary['matched:normal']['periods']['new_rule']['native_flow_totals']['commission_cny']
assert round(fees_i, 2) == 2652.33 and round(fees_m, 2) == 2565.67
analysis = dict(original)
analysis['decision'] = analysis['decision'].replace(
    '分化且广度足够持六行业49日，弱广度转黄金121日、转长债47日，其余持宽基329日；',
    '形成日目标状态：行业等权49日、黄金121日、长债47日、宽基329日；普通原生行业组正持仓38日；')
analysis['decision'] = analysis['decision'].replace(
    '新规则段现金58.709%/41.753%、费用2864.33/2777.67元、成交282/243笔，',
    f'新规则段现金58.709%/41.753%、费用{fees_i:.2f}/{fees_m:.2f}元；全期费用2864.33/2777.67元、全期成交282/243笔，')
analysis['cost_and_exposure'] = analysis['cost_and_exposure'].replace(
    '普通候选282笔/原生费用2864.33元，控制243笔/2777.67元；',
    '普通全期候选282笔/原生费用2864.33元，控制全期243笔/2777.67元；')
analysis['cost_and_exposure'] += (f' 普通新规则段费用候选{fees_i:.2f}元、控制{fees_m:.2f}元；'
                                  '切片费用与全期费用不可互换。')
assert analysis['decision'] != original['decision']
write_json(REPORT / 'analysis-addendum.json', analysis)
text = ('# AER239-01：状态日与费用期间更正\n\n'
        '原 review.md 与 economic-review.json 已登记，保留原字节。原首段把目标状态日写成“持有日”；'
        '普通原生行业组实际正持仓 38 日，而行业等权目标状态为 49 日。原首段把新规则段现金与全期费用、全期成交接在同一分句；'
        f'新规则段费用候选/控制为 {fees_i:.2f}/{fees_m:.2f} 元，'
        '全期费用为 2864.33/2777.67 元。目标、账表、收益风险、资格均不变。\n\n'
        '更正后的研究决策：' + analysis['decision'] + '\n\n'
        '以下六项解释与原九角色账户及两段摘要配套，原完整数字表仍见 review.md。\n\n' +
        '\n\n'.join(k + '：' + v for k, v in analysis.items()) + '\n')
(REPORT / 'review-addendum.md').write_text(text, encoding='utf-8', newline='\n')
ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
with session.session_scope(ledger) as timer, timer.stage('economic_review_clarification'):
    result_ref = session.reference(OUT / 'result.json')
    evidence = [result_ref, session.reference(OUT / 'development-review.json'),
                session.reference(REPORT / 'review.md'),
                session.reference(REPORT / 'economic-review.json'),
                session.reference(REPORT / 'mechanism-audit.json')]
    new_ref = session.economic_review(
        ledger, trial_id=TRIAL, report_ref=session.reference(REPORT / 'review-addendum.md'),
        analysis=analysis, evidence_refs=evidence,
        output=REPORT / 'economic-review-addendum.json')
    session.record_delivery(
        ledger, item_id='AER239-01-review-clarification', trial_id=TRIAL,
        classification='variant', status='completed', result_ref=result_ref,
        economic_review_ref=new_ref)
    old_reflection = ledger.status()['state']['trials'][TRIAL]['reflection']
    reflection = {**old_reflection, 'trial_id': TRIAL,
                  'observed': analysis['controls_and_qualification'],
                  'explanation': analysis['decision'],
                  'memory_application': (read_json(ART / 'active-designs.json')['definitions'][0]['history']
                                         + ' Corrected current evidence: ' + analysis['decision']),
                  'failure_boundary': analysis['decision'],
                  'learning_refs': list(old_reflection['learning_refs']) +
                                   [new_ref, session.reference(REPORT / 'review-addendum.md')]}
    ledger.reflect(reflection)
    progress = session.task_progress(ledger)
    write_json(ART / 'progress-after-first-correction.json', progress)
    print(json.dumps({k: progress[k] for k in ('N', 'M', 'R', 'ready')}, ensure_ascii=False))