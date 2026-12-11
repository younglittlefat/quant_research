from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference,stage_session
import ast,subprocess
for path in Path(__file__).parent.glob('*.py'):ast.parse(path.read_text(encoding='utf-8-sig'))
for name in ('history-originals.json','history-extra-originals.json'):
    q=read_json(OUT/name)
    for r in q['references']:
        path=Path(r['readback']);assert file_hash(path)==r['sha256'];path.read_text(encoding='utf-8-sig')
args=['rg','-n','recp_tax_rends|c_cash_equ_end_period|c_recp_cap_contrib|现金等价物|税费返还|吸收投资','reports','tools/research','-g','*.md','-g','*.py']
r=subprocess.run(args,cwd=ROOT,encoding='utf-8',capture_output=True)
(OUT/'history/local-exact-fields.stdout.txt').write_text(r.stdout,encoding='utf-8');(OUT/'history/local-exact-fields.stderr.txt').write_text(r.stderr,encoding='utf-8')
assert r.returncode in (0,1)
proof=read_json(OUT/'source-component-proof.json');finance=read_json(OUT/'financial-raw-mapping.json')
assert len(finance['rows'])==51 and all(x['actual_raw_value_and_own_dates_match'] for x in finance['rows'])
write_json(REPORT/'receipts/source-final.json',{'plan_ref':reference(REPORT/'plan-draft-v2.md'),'study_ref':reference(Path(__file__).with_name('study.py')),'policy_ref':reference(Path(__file__).with_name('policy.py')),'source_rules_ref':reference(Path(__file__).with_name('sources.py')),'audit_ref':reference(OUT/'source-audit-v1.json'),'components_ref':reference(OUT/'source-component-proof.json'),'finance_ref':reference(OUT/'financial-raw-mapping.json'),'history_refs':[reference(OUT/n) for n in ('history-originals.json','history-extra-originals.json')],'source_history_readback_sha_checked':True,'provenance_initial_column_collision_failed':True,'ranking_generated':False,'targets_generated':False,'returns_observed':False,'continuation_value':'Actualsources complete; remaining usefulevidence is frozen targetdifference andaccounts. No more sourceexpansion. Firstnativecomparison immediate economicreview thenparent feedback.'})
write_json(OUT/'phase-history-ended.json',stage_session(ledger(),span_id=read_json(OUT/'phase-history.json')['span_id']))
write_json(OUT/'phase-direction-wait.json',stage_session(ledger(),phase='parent_direction_wait'))
print('FIRE74 source/history completed; actual parentdirectionwait started; allAST passed',flush=True)
