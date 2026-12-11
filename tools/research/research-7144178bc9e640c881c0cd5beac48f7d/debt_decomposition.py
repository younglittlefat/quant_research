"""Check FIRE51-02 target lists against the ratio numerator/denominator proxy."""
from quant_research.adapters.storage import write_json
from study import adapter, OUT, BONDS

a=adapter();f=a.source_frame
rows={}
for role,direction in [('candidate',1),('ratio_control',0)]:
    t,_=a.targets('liability_amount',direction)
    g=t[~t.ts_code.isin(BONDS)].merge(f[['formation_date','ts_code','debt_to_assets','prior_indicator_debt_to_assets',
        'total_assets','prior_balance_total_assets','liability_amount','ratio_decline_control']],
        on=['formation_date','ts_code'],validate='one_to_one')
    ratio_down=g.ratio_decline_control.gt(0)
    amount_down=g.liability_amount.gt(0)
    assets_up=g.total_assets.gt(g.prior_balance_total_assets)
    rows[role]={'stock_targets':len(g),'ratio_down':int(ratio_down.sum()),'liability_amount_down':int(amount_down.sum()),
       'ratio_down_but_liabilities_up':int((ratio_down & g.liability_amount.lt(0)).sum()),
       'ratio_down_and_assets_up':int((ratio_down & assets_up).sum()),
       'both_ratio_and_amount_down':int((ratio_down & amount_down).sum())}
out=OUT/'analysis/FIRE51-02/debt-source-decomposition.json'
write_json(out,{'unit':'170 stock formation targets per role across 17 formation dates; repetitions, not 170 independent issuers or cash debt events',
                'liabilities_proxy':'total_assets CNY * debt_to_assets pct / 100, same fiscal year and visibility','roles':rows})
print(rows)
