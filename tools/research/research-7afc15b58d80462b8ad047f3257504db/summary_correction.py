from common import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
from datetime import datetime,timezone
logs=[p for p in (OUT/'stdout').glob('*summary.txt') if "SyntaxError: unmatched ')'" in p.read_text(encoding='utf-8-sig',errors='replace')];assert len(logs)==1
write_json(REPORT/'receipts/summary-script-correction.json',{'at_utc':datetime.now(timezone.utc).isoformat(),'failed_stdout_ref':reference(logs[0]),'original_script_ref':reference(ROOT/'tools/research'/RUN/'summary.py'),'corrected_script_ref':reference(ROOT/'tools/research'/RUN/'summary_v2.py'),'reason':'Report-only summary source had unmatched closingparenthesis before any summary output. Keep original code/stdout, use associatedv2.','scope':'No account/source/target/qualification/centralcomparison change; actual taskprogress alreadyN=M=R5ready.'})
p=REPORT/'process-deviations.md';s=p.read_text(encoding='utf-8');s+='\n最终报告汇总脚本summary.py因括号SyntaxError在任何汇总输出前失败，真实stdout和原源码保留；summary_v2.py只移除多余括号，关联回执summary-script-correction.json。修复为报告生成，不重跑账户，原进度N=M=R=5ready与105唯一campaign账户保持。先前过程说明保留process-deviations-v1.md。\n';p.write_text(s,encoding='utf-8');print('Reportsummary-only failure associated andretained',flush=True)
