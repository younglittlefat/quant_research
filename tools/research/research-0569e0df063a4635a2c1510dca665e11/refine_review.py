from pathlib import Path
p=Path('D:/git/quant-research-worktrees/sep26-fsta9/tools/research/research-0569e0df063a4635a2c1510dca665e11/review.py')
s=p.read_text(encoding='utf-8')
s=s.replace("'terminal_value_cny':float(d.nav.iloc[-1])*100_000_000", "'held_asset_count':len(symbols),'mean_held_names':float(h[h.shares.gt(0)].groupby('trade_date').ts_code.nunique().reindex(pd.DatetimeIndex(d.trade_date),fill_value=0).mean()),'max_single_stock_weight':float((h.market_value/h.trade_date.map(d.set_index('trade_date').nav*100_000_000)).max()),'terminal_value_cny':float(d.nav.iloc[-1])*100_000_000")
anchor="    a=daily(tables['candidate']);b=daily(tables['base:candidate'])"
insert="""    from quant_research.continuity.implementation import inspect_participation
    from quant_research.runner import frame_identity
    frozen_preflight=read_json(ART/'source-audit.json')[item]['implementation']
    job_targets={role:target for role,target,*_ in read_json(CAMPAIGN/LANE/'plan.json')['account_jobs']}
    participation={}
    for role,value in result['accounts'].items():
        check=value['identity']['implementation_check']
        assert check==frozen_preflight[job_targets[role]],(role,'prepare receipt differs')
        books=tables[role]
        assert frame_identity(books['frozen_targets'])==check['targets_sha256']
        assert frame_identity(books['formation_receipt'])==check['receipt_sha256']
        actual=inspect_participation(books,check,value['identity']['delay'])
        assert actual==value['audit']['implementation'] and actual['status']=='passed'
        participation[role]={'account_id':value['account_id'],'prepare_check':check,'participation':actual,
            'target_and_receipt_hashes_matched':True,'held_assets':int(books['holdings'].loc[books['holdings'].shares.gt(0),'ts_code'].nunique()),
            'base_exception':False}
    folder=REPORT/'candidates'/item
    write_json(folder/'participation-readback.json',{'roles':participation,'base_roles':list(result['base_accounts']),'base_uses_original_exception':True})
"""
assert anchor in s;s=s.replace(anchor,insert+anchor)
s=s.replace("source={'point_in_time_certified':row['key']!='annual_profitability_level','manifest_ref'", "source={'point_in_time_certified':row['key']!='annual_profitability_level','basis':('Original admitted historical PIT membership and snapshot; daily adjusted prices/amount/dv_ttm lag one session verified by frozen source/target code. Provider revisions retain original historical limitations.' if row['key']!='annual_profitability_level' else 'Actual annual announcement lag, age26..515 and finite-value audit passed, but independent first-release revision chain absent; not certified.'),'timing_probe_ref':ref(ART/'source-timing-check.json'),'manifest_ref'")
s=s.replace("平均现金{pct(cand['mean_cash_weight'])}/{pct(base['mean_cash_weight'])}", "实际参与资产{cand['held_asset_count']}只，日均持仓{cand['mean_held_names']:.2f}只，最大单股权重{pct(cand['max_single_stock_weight'])}；平均现金{pct(cand['mean_cash_weight'])}/{pct(base['mean_cash_weight'])}")
s=s.replace("额外父角色单独核验，桥仅传原14角色/audits。", "父费用{parent['total_cost_cny']:,.2f}元、平均现金{pct(parent['mean_cash_weight'])}，用于区分净配置价值与费用/暴露差。额外父角色单独核验，桥仅传原14角色/audits。")
s=s.replace("    lines+=['## 原生各场景'", "    lines += ['## 来源与机制口径','',evidence['source']['basis'],'','实际15个非Base角色已按各自delay调用同一inspect_participation，重核frozen_targets和formation_receipt与收益前check哈希；5个真实Base沿原例外。无固定必需股票表示本式是PIT截面排序，实际持仓资产数和新规则成交仍由原账统计。','', '残差同业均值包含自身，与原父策略一致，不称leave-one-out。股息价格门仅把下跌名称的carry评分置零后再rank，不清仓、不移除持股；缺失值中性也不表示空仓。','']\n    lines+=['## 原生各场景'")
s=s.replace("evidence_refs=[ref(folder/'economic-details.json'),ref(result_path)", "evidence_refs=[ref(folder/'economic-details.json'),ref(folder/'participation-readback.json'),ref(ART/'source-timing-check.json'),ref(result_path)")
p.write_text(s,encoding='utf-8')
