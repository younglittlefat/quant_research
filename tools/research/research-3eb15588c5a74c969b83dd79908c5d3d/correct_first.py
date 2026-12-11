"""Preserve first report and append the early economic terminology correction."""
from common import *

def main():
    l=ledger();folder=REPORT/'candidates/EMN55-01';old=read_json(folder/'economic-review.json')
    original=[session.reference(folder/'review.md'),session.reference(folder/'economic-review.json')]
    l.store.archive_evidence(original,ROOT)
    report=folder/'review-corrected.md'
    text=(folder/'review.md').read_text(encoding='utf8').replace('持仓毛损益贡献前三','持仓净损益贡献（已含权益及交易费/分红税）前三')
    text+='\n\n首项阶段勘误：原版“持仓毛损益”改为“净损益”；cash_account.py 的 attribution 在第96行加入权益、第216行扣费用/分红税、第255行加价格损益。初稿保持原位，账户、数值、统计及决定均未改。此更正在第二候选执行前完成。\n'
    report.write_text(text,encoding='utf8')
    note={'original_refs':original,'cause':'Source attribution already includes entitlement, transaction fee and dividend tax. Initial report used incorrect gross-PnL term.','correction':'Use net contribution; original bytes preserved; no account changes.','code_ref':session.reference(ROOT/'src/quant_research/markets/cash_account.py'),'future_candidates_executed':False}
    write_json(folder/'first-review-correction.json',note)
    analysis=old['analysis'];analysis['pnl_drivers']+=' 贡献为已含权益及费用/分红税的净损益，初稿术语已追加更正。'
    with session.session_scope(l) as timer,timer.stage('early_economic_correction'):
        r=session.economic_review(l,comparison_id=old['comparison_id'],report_ref=session.reference(report),analysis=analysis,
            evidence_refs=old['evidence_refs']+[session.reference(folder/'first-review-correction.json')],output=folder/'economic-review-corrected.json')
        result=OUT/'campaign'/LANE/'items/EMN55-01/result.json'
        session.record_delivery(l,item_id=old['comparison_id']+':economic-review-corrected',comparison_id=old['comparison_id'],classification='variant',status='completed',result_ref=session.reference(result),economic_review_ref=r)
        timer.event('efficiency_review',reason='Corrected first economic explanation before later candidates',candidate_id='EMN55-01')
    write_json(REPORT/'receipts/first-review-order.json',{'progress':session.task_progress(l),'corrected_review_ref':r,'timing_ref':session.reference(OUT/'timing.jsonl'),'subsequent_candidate_workloads':list(str(p) for p in (OUT/'campaign'/LANE/'items').glob('EMN55-0[2-5]/workload.json')),'observation_tail_failure':'first review successfully registered, unsupported optional event then rejected; retained in failures; use existing event thereafter'})
    print(r)

if __name__=='__main__':main()
