from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
R=Path('D:/git/quant-research-worktrees/sep26-fsta9');RUN='research-0569e0df063a4635a2c1510dca665e11';A=R/'artifacts/research-sessions'/RUN;T=R/'tools/research'/RUN
s=(T/'study.py').read_text(encoding='utf-8-sig')
start=s.index(" dict(item_id='FSTA09-05'")
end=s.index('\n]\n',start)
s=s[:start]+''' dict(item_id='FSTA09-05', key='dividend_price_trap_filter', name='股息价格下跌陷阱过滤',
      slot='flexible', parent_key='dividend_carry', parent='FSTA02-13 已实现分红收益率', classification='variant',
      hypothesis='高股息收益率可能由持续价格下跌抬高；只有过去126日复权价格未下跌时保留股息carry评分，可能降低价格陷阱。',
      formula='clip(previous_daily_dv_ttm,0,20) * I(adjusted_close/adjusted_close.shift(126)>=1); both inputs measured at same date then lag one session; missing dividend or126-day endpoint stays missing/neutral',
      delta='最新股息收益率父策略增加预定零收益价格门，移除已下跌名称的carry评分；可能只是趋势暴露，直接父与Base均保留，不宣称测量支付事件。',
      history_application='FSTA02-13各阶段有描述性carry优势但收益/Sharpe与容量门未过；最新收益率同时受价格变化驱动。本项检验价格陷阱过滤，与持续派息不可观测的原弃选式分开。'),'''+s[end:]
s=s.replace("'dividend_coverage_persistence':dv.gt(0).astype(float).where(dv.notna()).rolling(252,min_periods=168).mean(),", "'dividend_price_trap_filter':(dv.clip(0,20)*close.div(close.shift(126)).ge(1).astype(float)).where(dv.notna()&close.div(close.shift(126)).notna()),")
s=s.replace("ART/'designs.json'", "ART/'designs-v2.json'")
s=s.replace("'designs.json',", "'designs-v2.json',")
s=s.replace("'selection':'2historical", "'supersedes_return_blind_design':ref(ART/'designs.json'),'source_correction_ref':ref(A if False else ART/'dividend-source-correction.json'),'selection':'2historical")
s=s.replace("ref(A if False else ART/'dividend-source-correction.json')", "ref(ART/'dividend-source-correction.json')")
(T/'study_v2.py').write_text(s,encoding='utf-8')
q=T/'review.py';q.write_text(q.read_text(encoding='utf-8').replace('from study import *','from study_v2 import *').replace("if row['key']=='dividend_coverage_persistence': followup='最小后续检验先用独立派息事件核对TTM正值覆盖是否代表持续派息；本日频代理不等于支付次数，原始份额和税务共同Base仍未建立。'", "if row['key']=='dividend_price_trap_filter': followup='最小后续检验在独立预注册后续窗口比较同一价格门与carry父；若要声称分红现金策略，还需原始份额和税务共同Base。趋势暴露解释未排除。'"),encoding='utf-8')
write_json(A/'dividend-source-correction.json',{'prior_design':session.reference(A/'designs.json'),'observed':{'finite_dv_ttm':265953,'all_finite_positive':True,'zero':0,'missing':60633},'reason':'Positive coverage has no nonpositive observed values and would rank missingness, not payout persistence. Discard before any campaign/account/returns.','replacement':'dividend_price_trap_filter','economic_accounts_created':0,'source_ref':session.reference(Path('D:/git/quant-research/artifacts/research-inputs/round5/fsta/daily_basic.parquet'))})
l=MySQLResearchLedger('financial_sector_tactical_allocation',workspace=R)
body=session.load_session(l)[0]
scope=body['round_scope'].replace('正股息收益率覆盖持续性','股息价格下跌陷阱过滤；原正股息覆盖式因源中零值缺失在收益前弃选，原件保留')
write_json(A/'scope-correction.json',{'round_scope':scope})
receipt=session.prepare_session(l,resume=True,round_scope=scope);write_json(A/'scope-correction-receipt.json',receipt)
print('appended study_v2 and source correction; original frozen design unchanged')
