"""Read-only explanation of FIRE57-01 old-income target removals."""
from datetime import datetime,timezone
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from study_v3 import adapter,OUT,REPORT,FRAME


def run():
    a=adapter();a.targets('margin_retention',1)
    states=a.state_receipts['margin_retention:candidate']
    frame=a.source_frame
    rows=[]
    for previous,current in zip(states,states[1:]):
        day=pd.Timestamp(current['date']);prior_day=pd.Timestamp(previous['date'])
        g=frame[frame.formation_date.eq(day)].set_index('ts_code')
        now=set(current['income'])
        for code in previous['income']:
            if code not in g.index:
                reason='missing_source_row';data={}
            else:
                r=g.loc[code]
                rev=r.f57_revenue;oldrev=r.f57_prior_revenue
                ok=(pd.notna(rev) and pd.notna(oldrev) and rev>0 and oldrev>0
                    and r.prior57_income_detail_visible<=day and r.available_at<=day
                    and pd.notna(r.end_date) and 0<=(day-r.end_date).days<=550
                    and pd.notna(r.operate_profit) and pd.notna(r.prior57_income_detail_operate_profit)
                    and r.operate_profit>0
                    and r.operate_profit/rev>=r.prior57_income_detail_operate_profit/oldrev)
                if ok:continue
                new_income=(pd.notna(r.available_at) and r.available_at>prior_day)
                new_prior=(pd.notna(r.prior57_income_detail_visible) and r.prior57_income_detail_visible>prior_day)
                reason='new_income_visible_since_prior_formation' if new_income or new_prior else 'without_new_income_visible_since_prior_formation'
                data={'current_income_visible':str(r.available_at),'prior_income_visible':str(r.prior57_income_detail_visible),
                      'current_end_date':str(r.end_date),'current_operating_profit':float(r.operate_profit) if pd.notna(r.operate_profit) else None,
                      'prior_operating_profit':float(r.prior57_income_detail_operate_profit) if pd.notna(r.prior57_income_detail_operate_profit) else None,
                      'current_revenue':float(rev) if pd.notna(rev) else None,
                      'prior_revenue':float(oldrev) if pd.notna(oldrev) else None}
            rows.append({'formation_date':current['date'],'prior_formation_date':previous['date'],'code':code,
                 'reason':reason,'again_in_income_sleeve':code in now,'fallback_full_pool':current['fallback_full_pool'],**data})
    assert len(rows)==sum(s['removed_old_count'] for s in states)
    assert len(rows)==35
    counts={kind:sum(r['reason']==kind for r in rows) for kind in sorted({r['reason'] for r in rows})}
    assert counts=={'missing_source_row':7,'new_income_visible_since_prior_formation':10,
                    'without_new_income_visible_since_prior_formation':18},counts
    reentered=[{'formation_date':r['formation_date'],'code':r['code'],'reason':r['reason'],
                'fallback_full_pool':r['fallback_full_pool']} for r in rows if r['again_in_income_sleeve']]
    assert len(reentered)==3,reentered
    dest=OUT/'analysis/FIRE57-01/retention-source-diagnostic.json'
    write_json(dest,{'run_id':'FIRE57','generated_at_utc':datetime.now(timezone.utc).isoformat(),
      'source_frame_ref':reference(FRAME),'frozen_target_preflight_ref':reference(OUT/'target-preflight-v3.json'),
      'study_ref':reference(OUT.parent.parent.parent/'tools/research/research-1794955741af479ebd122f6c96d10f39/study_v3.py'),
      'rows':rows,'counts':counts,'reentered':reentered,
      'interpretation':'Old income sleeve target slots, not orders; missing source rows and unchanged-visible financial failures are not newly published margin deterioration. A removed old name may reenter via a new paid event or full-pool fallback.'})
    note=REPORT/'candidates/FIRE57-01/measurement-supplement.md'
    lines=['# FIRE57-01 已登记经济复盘的来源计量补注','',
      '本补注保留原`review.md`与中央经济复盘，不重新生成账户。原复盘中35个旧收入名单位置被剔除，按冻结来源帧、旧/新形成日和原续存判断复核：7个在当期来源帧没有行，10个在两次形成之间有本期或上期收入信息变为可见，18个没有新变为可见的收入信息。它们不是35次新的利润率恶化，也不是35笔成交。',
      '', '3个旧名字在被续存判定剔除后仍进入当期收入袖：']
    lines += [f"- {x['formation_date']} {x['code']}；全池fallback={x['fallback_full_pool']}；分类={x['reason']}。" for x in reentered]
    lines += ['', '原因在于新付款挑战者准入仍可重新包含旧名字，且2022-04-07的合法收入池不足五名时会回退全源池。因此门只约束旧名单的直接续存路径，不能宣称严格排除所有不合财务条件的目标。原生账户、实际经济劣于主控制的结论和原资格失败不变。',
      '',f"[诊断原始行]({dest.as_posix()}) SHA `{reference(dest)['sha256']}`。"]
    note.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(counts,reentered,flush=True)


if __name__=='__main__':run()
