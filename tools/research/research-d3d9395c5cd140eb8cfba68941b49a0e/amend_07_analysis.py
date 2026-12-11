"""Add mechanism-specific native evidence before 07 economic review registration."""
from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
ROOT=Path.cwd().resolve(); RUN='research-d3d9395c5cd140eb8cfba68941b49a0e'
ART=ROOT/'artifacts/research-sessions'/RUN
R=ROOT/'reports'/RUN/'candidates/AER243-07'
O=ART/'candidates/AER243-07/evaluation'
a=read_json(R/'analysis.json'); v=read_json(O/'development-review.json'); audit=read_json(R/'mechanism-audit.json'); result=read_json(O/'result.json')
selected=audit['raw_formation']['selected']; assert selected['511260.SH']==491 and selected['511010.SH']==55
roles=v['roles']; periods=v['account_summary']['roles']
i=periods['information:normal']['periods']['new_rule'];m=periods['matched:normal']['periods']['new_rule']
assert i['sessions']==m['sessions']==545 and all(not x['passed'] for x in result['gates'].values())
pp=lambda x:f'{x*100:+.3f}pp'
pct=lambda x:f'{x*100:.3f}%'
gaps='/'.join(pp(v['comparisons']['matched:'+s]['annual_return_gap']) for s in ('normal','cost','delay'))
base='/'.join(pp(v['comparisons']['deployed:'+s]['annual_return_gap']) for s in ('normal','cost','delay'))
fee_i=roles['information:normal']['fees_cny'];fee_m=roles['matched:normal']['fees_cny']
assert fee_i>fee_m
cn_delta=i['asset_pnl_cny']['159919.SZ']-m['asset_pnl_cny']['159919.SZ']
a['pnl_drivers']+=(f' 形成日选十年债{selected["511260.SH"]}日、五年债{selected["511010.SH"]}日。'
    f'普通候选十年债净贡献{i["asset_pnl_cny"]["511260.SH"]:+.2f}元，'
    f'控制五年债{m["asset_pnl_cny"]["511010.SH"]:+.2f}元，沪深300贡献差{cn_delta:+.2f}元；'
    '这些不能证明协方差预测保护，长债趋势是明显替代解释。')
a['risk_and_regimes']+=(f' 相对同10/90份额固定五年债的普通/成本/T+2年化差{gaps}；'
    '候选三情景最大回撤均比必要控制更深，高成本相对控制转负。没有观察到稳定坏期保护。')
a['cost_and_exposure']+=(f' 新规则段沪深300实际平均权重候选/控制'
    f'{pct(i["mean_asset_weights"].get("159919.SZ",0))}/{pct(m["mean_asset_weights"].get("159919.SZ",0))}，'
    f'候选十年债{pct(i["mean_asset_weights"].get("511260.SH",0))}，控制五年债'
    f'{pct(m["mean_asset_weights"].get("511010.SH",0))}；普通现金均重'
    f'{pct(i["mean_cash_weight"])}/{pct(m["mean_cash_weight"])}，费用{fee_i:.2f}/{fee_m:.2f}元。'
    '原始10/90不等于风险封顶、整手和费用之后的实际等额持仓。')
a['controls_and_qualification']+=(f' 第06项50/50在收益前不足一手，未注册、零账户、不计N；'
    f'第07项作为其预先另冻的10/90参数变体完成九账户，不能把06称作已验证的独立机制。'
    f'第07项相对必要控制/真实Base三情景年化差{gaps}/{base}；'
    '普通必要控制的1pp功效虽超过80%，有效成交事件仅6个，低于原12个门槛；高成本及其他原资格门未同时通过。')
a['decision']+=(f' 第07项是第06项整手失败后的低权益参数修订；'
    f'固定10%权益下比较相对股债协方差与固定五年债，完整执行但三情景相对必要控制{gaps}，'
    f'相对Base{base}，普通收益微增、高成本转负、三情景回撤均较控制深。'
    '十年债占主导且费用/现金不同，不能把长债行情归因于协方差保护；当前定义未支持相对固定五年债的稳定增量，原有效事件不足且不通过资格，不晋级。最小重开需独立首发协方差输入、实际期限切换和开盘成交证据，在固定原始10/90配比、三情景及事件功效门不变下再检验。')
assert len(a)==6 and all(a.values())
write_json(R/'analysis.json',a)
print({'gaps':gaps,'base':base,'selected':selected,'fees':[fee_i,fee_m]})