"""Keep old evidence and append the narrowly affected economic explanation."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, economic_review, record_delivery
from quant_research.continuity.contracts import require

root = Path(__file__).resolve().parents[3]
run = Path(__file__).parent.name
out = root / 'artifacts/research-sessions' / run
report = root / 'reports' / run
ledger = MySQLResearchLedger('trend_following', workspace=root)
checks = []
for model in ('tail_budget', 'ulcer_budget', 'liquidity_budget', 'breadth_budget'):
    r = read_json(out / 'candidates' / model / 'economic-analysis.json')
    a, p = r['attribution']['candidate:normal'], r['attribution']['control:parent7:normal']
    actual = [s for s in r['pnl_delta_vs_parent_cny'] if a['average_nav_weight'].get(s, 0) > 0 or p['average_nav_weight'].get(s, 0) > 0]
    old_top = max(r['pnl_delta_vs_parent_cny'], key=r['pnl_delta_vs_parent_cny'].get)
    actual_top = max(actual, key=lambda s: r['pnl_delta_vs_parent_cny'][s])
    checks.append({'model': model, 'original_top_asset': old_top, 'actual_top_asset': actual_top,
                   'affected': old_top not in actual, 'actual_participating_assets': actual})
require([c['model'] for c in checks if c['affected']] == ['breadth_budget'], 'correction scope differs')
model = 'breadth_budget'
r = read_json(out / 'candidates' / model / 'economic-analysis.json')
old_ref = reference(out / 'candidates' / model / 'economic-review.json')
old = read_json(old_ref['path'])
analysis = dict(old['analysis'])
analysis['pnl_drivers'] = '候选净损益22750.05元，主要贡献为黄金7634.98元、日本ETF5701.49元、有色ETF4638.90元。相对直接父策略，七只实际参与资产的净贡献差全部为负；负差最小是香港ETF159920.SZ的-568.49元，负差最大是黄金518880.SH的-5468.88元，日本ETF少4384.36元。原报告从完整归因表的未持有资产中挑出了0元，这不构成有效的经济改善。配置减少、现金占用和真实成交共同形成上述差异，不能只凭收益差作因果结论。'
notes = read_json(report / 'economic-conclusions.json')
analysis['decision'] = notes[model] + ' 本次更正只解释已完成账户，不修改策略、归因数字、资格或候选数；保留实际部署Base。'
old_text = Path(old['report_ref']['path']).read_text(encoding='utf-8')
text = old_text.replace('# 宏观趋势广度预算：完整历史比较与经济复盘', '# 宏观趋势广度预算：经济解释更正（账户不变）', 1)
text = text.replace(old['analysis']['pnl_drivers'], analysis['pnl_drivers']).replace(old['analysis']['decision'], analysis['decision'])
text = text.replace('\n\n正式trial', '\n\n本稿更正[原报告](review.md)把未持有资产零贡献选作“最大变化”的说明。原报告、原复盘绑定和全部账户原件保留；前四项逐一核对仅本项受影响，检查与更正关系见 explanation-correction.json。\n\n正式trial', 1)
path = report / 'candidates' / model / 'review-correction.md'
require(not path.exists(), 'do not overwrite a correction')
path.write_text(text, encoding='utf-8')
proof = {'trial_id': r['trial_id'], 'parent_mechanism': r['parent_mechanism'], 'correction_of': old_ref,
         'old_report_ref': old['report_ref'], 'corrected_report_ref': reference(path),
         'original_analysis_ref': reference(out / 'candidates' / model / 'economic-analysis.json'),
         'original_driver_ref': reference(out / 'report-corrections/review-before-inactive-assets.py'),
         'checks': checks, 'accounts_rerun': 0, 'metrics_changed': False, 'qualification_changed': False,
         'scope': 'Narrative ranking now includes actual candidate/parent exposures only; when all deltas are negative say least negative.'}
proof_path = report / 'candidates' / model / 'explanation-correction.json'
write_json(proof_path, proof)
with session_scope(ledger) as timer, timer.stage('economic_explanation_correction'):
    binding = economic_review(ledger, trial_id=r['trial_id'], report_ref=reference(path), analysis=analysis,
                              evidence_refs=[*old['evidence_refs'], old_ref, reference(proof_path), proof['original_driver_ref']],
                              output=out / 'candidates' / model / 'economic-review-correction.json')
    record_delivery(ledger, item_id=r['trial_id'] + '-explanation-correction', classification='variant',
                    status='completed', trial_id=r['trial_id'], result_ref=reference(proof_path), economic_review_ref=binding)
print(json.dumps({'affected': ['breadth_budget'], 'old_reports_preserved': 4, 'new_review_ref': binding, 'accounts_rerun': 0}, ensure_ascii=False))
