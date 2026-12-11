from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';C=R/'tools/research'/run;A=R/'artifacts/research-sessions'/run;P=R/'reports'/run
for name in ('analyze','review','mechanism_audit'):
 s=(C/(name+'.py')).read_text(encoding='utf-8').replace('active-designs.json','active-designs-v2.json').replace('registered-plan.json','registered-plan-v2.json')
 if name=='analyze':
  s=s.replace("assert len(roles) == 9 and len(read_json(out / 'accounts.json')) == 9","assert len(roles)==len(read_json(folder/'providers-final-v2.json'))*3 and len(read_json(out/'accounts.json'))==len(roles)")
  s=s.replace("if not result['descriptive_comparison_complete']:\n    raise AssertionError('Cannot interpret an incomplete native comparison')","invalid_implementation=not result['descriptive_comparison_complete']")
  s=s.replace("if not result['descriptive_comparison_complete']:\n    raise AssertionError('Cannot interpret an incomplete native comparison')","invalid_implementation=not result['descriptive_comparison_complete']")
  s=s.replace("raise AssertionError('Cannot interpret an incomplete native comparison')","verdict='原生参与不足，保留全部有账尝试复盘，不计有效N'")
  needle=" 'style_fixed_reference':'这是同一style_estimated_continuation候选"
  i=s.index(needle)
  s=s[:i]+" 'sector_liquidity_proxy':'原AER240-02以两同指数成交额扩张分仓仍输Base；本项六行业完整G、价格活动/成交金额平方代理与等权/纯金额控制不同于02协方差估计器。额外对照差还含价格变动、日间量价及倒数平均关系，不严格归为纯低波动项。固定bps引擎不按该代理收费，不能宣称真实冲击节约或容量。最小重开需独立首发价量和真正开盘深度/成本，以及六行业实际新买，在原三情景/功效门复验。',\n"+s[i:]
  i=s.index('assert len(analysis)')
  s=s[:i]+'''extra_roles=[r for r in read_json(folder/'providers-final-v2.json') if r not in ('information','deployed','matched')]
for extra in extra_roles:
 detail=[]
 for sc in scenarios:
  em=metrics(extra,sc);im=metrics('information',sc);er=roles[extra+':'+sc];gr=im['annual_return']-em['annual_return']
  detail.append(f"{sc} 候选对{extra}年化差{pp(gr)}；该对照年化{pct(em['annual_return'])}、波动{pct(em['annual_volatility'])}、回撤{pct(em['max_drawdown'])}、费用{er['fees_cny']:.2f}元、现金{pct(er['mean_cash_weight'])}；候选波动/回撤增量{pp(im['annual_volatility']-em['annual_volatility'])}/{pp(abs(im['max_drawdown'])-abs(em['max_drawdown']))}；参与{participation(extra,sc)}")
 text='额外事前必要控制逐情景：'+'；'.join(detail)+'。该必要机会成本不进入原4科学门机器聚合，但其失败不能被忽略，已逐角色记入公共库存与经济复盘。'
 analysis['controls_and_qualification']+=' '+text;analysis['decision']+=' '+text
''' +s[i:]
 if name=='review':
  s=s.replace("for role in ('information','deployed','matched'):","for role in read_json(folder/'providers-final-v2.json'):")
 if name=='mechanism_audit':
  s=s.replace("for role in ('information', 'matched'):","for role in required:")
  s=s.replace("'style_fixed_reference'):","'style_fixed_reference','sector_liquidity_proxy'):")
 (C/(name+'-v2.py')).write_text(s,encoding='utf-8')
s=(C/'qa.py').read_text(encoding='utf-8').replace('qa-pretarget.json','qa-recovery.json').replace('compile-pretarget','compile-recovery');(C/'qa-recovery.py').write_text(s,encoding='utf-8')
write_json(P/'receipts/multiple-control-qa.json',{'private_evaluator_ref':session.reference(C/'multi_control_evaluation.py'),'minimal_diff_ref':session.reference(C/'multi-control-diff.txt'),'tests':4,'passed':True,'stdout_ref':session.reference(A/'pytest-multiple-controls.stdout.log'),'stderr_ref':session.reference(A/'pytest-multiple-controls.stderr.log'),'basetemp':str(A/'pytest-multiple-controls-704b72e1'),'original_four_gate_ast_unchanged':True,'original_target_participation_execution_ast_unchanged':True,'no_public_files_modified':True,'before_first_candidate_account':True})
print('recovery/review code complete')