from common import *
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import reference
oldsem=read_json(OUT/'source-semantics.json')
write_json(OUT/'source-semantics-correction-v2.json',{'correction_of':reference(OUT/'source-semantics.json'),'successful_original_pages_including_empty_terminators':len(read_json(OUT/'provider-cashcomponents-manifest-v2.json')['pages']),'sourcecalls_actual_old_label_withdrawn':True,'request_count':'not direct perHTTP instrumentation; initialsuccess35+SSLfailure1 andsubsequent5missing-pageHTTP requests with35cachedpages reconstruct41, outputpageprints themselves notrequestcount','preserved_failure':reference(OUT/'provider-cashcomponents-manifest.json'),'vintage_and_all_semantics_unchanged':True,'targets_generated':False,'returns_observed':False})
p=REPORT/'plan-draft.md';text=p.read_text(encoding='utf-8');text=text.replace('若直接CFO/NP/分量解释差异','若未减W的间接CFO/NP/分量解释差异')
text+='\n父收益前澄清（2026-10-03）：01所有y/b均按自身同一最终有效mask中心化，当前混合三阶矩包含线性beta×peer偏度分量，未去beta；低beta/自身偏度控制辨识它但不自动消除。04净税调节可因两分项异号抵消，另存每形成抵消数量及毛/净比；不称低税务不确定性。03必要CFO控制严格为同源未减W的间接CFO，本文失败边界已同步，未加账户。原source-semantics.json的sourcecalls_actual=40标签撤回，正确量是40成功原始回复页（含空尾页）；失败及缓存复用分列source-semantics-correction-v2.json，旧JSON未覆盖。\n'
(REPORT/'plan-clarification-v2.md').write_text(text,encoding='utf-8')
print('parentclarifications preserved beforetargets',flush=True)
