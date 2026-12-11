"""Rebuild the older cash summary from NAS originals and append a text-only correction."""
from pathlib import Path
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.delivery import inspect_accounts, verify_review
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
PARENT = 'three-lane-research-20260925'
OLD = 'research-47c857de41fc4649acc0af245b2c6426'
REPORT = ROOT / 'reports' / PARENT
store = CentralStore()
body, revision = store.get('research_session', 'adaptive_etf_rotation/' + OLD)
trial = 'AER222-DURATION_DRAWDOWN-DEVELOPMENT'
spec = next(c for c in body['comparisons'] if c.get('trial_id') == trial)
review_ref = [d['economic_review_ref'] for d in body['deliveries']
              if d.get('trial_id') == trial and d.get('economic_review_ref')][-1]
review = read_json(store.resolve(review_ref['sha256']))
hashes = {str(Path(r['path']).resolve()): r['sha256'] for r in review['account_refs']}
frozen = {role: {'account_id': a['account_id'], 'manifest_sha256': hashes[str(
          (Path(spec['account_root']) / 'accounts' / a['account_id'] / 'manifest.json').resolve())]}
          for role, a in spec['accounts'].items()}
observed = inspect_accounts(spec, frozen_refs=frozen, workspace=ROOT,
                            recovery_root=ROOT / 'artifacts' / PARENT / 'historical-readback')
assert observed['complete'] and not observed['errors'] and not observed['missing_roles']
verified = verify_review(review_ref, spec, observed, ROOT)
store.resolve_many(r['sha256'] for r in verified)
roles = observed['account_summary']['roles']
candidate = roles['information:normal']['periods']['new_rule']
control = roles['matched:normal']['periods']['new_rule']
assert candidate['sessions'] == control['sessions'] == 545
assert abs(control['mean_cash_weight'] - 0.07356294264476647) < 1e-12
assert store.get('research_session', 'adaptive_etf_rotation/' + OLD) == (body, revision)
refs = [reference(ROOT / 'reports' / OLD / 'candidates/AER222-01/review.md'),
        reference(ROOT / 'reports' / OLD / 'README.md'),
        reference(ROOT / 'reports/research-efficiency-round11/README.md'),
        reference(Path(__file__).resolve())]
result = {'old_run_id': OLD, 'session_revision_unchanged': revision, 'review_ref': review_ref,
          'native_summary_rebuilt': True, 'roles_verified': len(roles), 'accounts_replayed': 0,
          'period': {'start': control['start'], 'end': control['end'], 'sessions': 545},
          'candidate_cash_percent': 100 * candidate['mean_cash_weight'],
          'control_cash_percent': 100 * control['mean_cash_weight'],
          'control_bond_percent': 100 * control['mean_asset_weights']['511260.SH'],
          'cash_delta_percentage_points': 100 * (candidate['mean_cash_weight'] - control['mean_cash_weight']),
          'old_incorrect_text': {'control_cash_percent': 3.553, 'control_bond_percent': 96.446,
                                 'cash_delta_percentage_points': 55.395},
          'scope': 'Append-only prose correction. Original machine summary was correct. Account identities, returns, qualification and completed session unchanged.',
          'affected_originals': refs}
out = REPORT / 'receipts/historical-cash-text-correction.json'
assert not out.exists()
write_json(out, result)
text = ('# AER222-01 历史现金占用文字勘误\n\n'
        '2026-09-25新研究对照旧原件时发现，AER222-01及其根报告、Round11父汇总把固定511260控制的新规则期现金写为3.553%、国债仓位96.446%、候选现金差55.395个百分点。\n\n'
        '已从NAS原生账户重新构建全部9角色的v2摘要：2021-10-08至2023-12-29共545会话，控制现金为7.3562942645%，国债仓位92.6437057355%；候选现金58.9487171125%，正确差为51.5924228480个百分点。原冻结机器摘要本来就是这些正确值，错误仅在自然语言转写和父汇总沿用。\n\n'
        '旧报告和中央completed记录不覆写。收益、风险、账户身份和不获正式资格的结论均未改变；零交易重放。[逐原件回执](receipts/historical-cash-text-correction.json)保留来源SHA、核验范围和旧错误文字。\n')
md = REPORT / 'historical-correction.md'
assert not md.exists()
md.write_text(text, encoding='utf-8')
store.archive_evidence(refs + [reference(out), reference(md)], ROOT)
store.resolve_many(r['sha256'] for r in refs + [reference(out), reference(md)])
key = 'adaptive_etf_rotation/' + OLD + '-cash-text-correction-20260925'
published = store.put('operational_review', key, {**result, 'correction_ref': reference(md), 'receipt_ref': reference(out)})
assert store.get('operational_review', key)[1] == published
print('Nine original roles verified; prose correction appended; no account replay or session change', flush=True)
