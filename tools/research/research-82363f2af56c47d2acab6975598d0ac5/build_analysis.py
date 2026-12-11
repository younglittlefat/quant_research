from pathlib import Path
import json
R=Path.cwd();C=R/'tools/research/research-82363f2af56c47d2acab6975598d0ac5'
# Review mapping is complete before any account; no old branch can apply to a new kind.
p=C/'analyze.py';s=(R/'tools/research/research-dbb40c97f2bd47c9bcc902bb4f8ed928/analyze.py').read_text(encoding='utf-8').replace('research-dbb40c97f2bd47c9bcc902bb4f8ed928','research-82363f2af56c47d2acab6975598d0ac5').replace('AER244','AER245')
a=s.index('kind_detail = {');b=s.index('required_text = ',a);s=s[:a]+"kind_detail = d['history']\n"+s[b:]
a=s.index("if d['item_id'] in ('AER245-01'");b=s.index("bad = review['bad_windows']",a)
s=s[:a]+'''sr=read_json(REPORT/'receipts/strong-reference-summary.json')
for old in [x for x in sr['rows'] if x['candidate']==d['item_id']]:
 old_returns=old['annual_return_by_scenario']; gaps=[metrics('information',sc)['annual_return']-old_returns[sc] for sc in scenarios]
 strong_text+=(f"精确旧原账{old['historical_item']} {old['historical_role']}角色，bundle SHA{old['bundle_sha256']}，普通账户{old['native_accounts']['normal']['account_id']}；普通/成本/T+2年化{'/'.join(pct(old_returns[sc]) for sc in scenarios)}，本候选相对该原账{'/'.join(pp(x) for x in gaps)}。"+old['comparability']+"原账按NAS SHA回读，无旧收益重算。")
''' +s[b:]
a=s.index('# Translate the old exact judgment');b=s.index('assert len(analysis)',a)
s=s[:a]+'''new_judgment = {
 'gold_unconditional_overlay':'旧AER240-01条件黄金叠加仍三情景输Base；本次只改变同30%非TEN袖的择时，不重判其旧父。能否支持持续分散由当前相对父/Base的各情景差和黄金净贡献判断，股金固定各半旧参照资产结构不同。最小重开需独立首发股金及债收益、同风险袖原生开盘/整手以及原事件功效门验证。',
 'sector_diagonal_shrinkage':'旧AER240-04普通Cov估计虽胜等权但输Base；本次50%收缩只检验估计器增量，内部六权变动与最终44风险cap/现金不同。胜旧父不足，须对旧matched同核等权机会成本解释。最小重开为独立行业收益/协方差样本及完整行业实际新买，在原三情景与功效门不放宽下验证。',
 'metals_relative_pricing':'旧AER227-05商品信息买金属股失败、AER228-01直接商品同信号也失败，本次双方实持与样本外误差配置不是因果传导证明；固定各半只识别择时/配置总体增量，仍未隔离beta/alpha估计。最小重开是独立首发有色期货/权益收益、稳定关系与完整原生双腿开盘，在原三情景/事件功效门复验。',
 'realized_distribution_risk':'I89/I128底层估值和A211公告前需求失败未被撤销；本次只检验已实现基金分配政策的风险配比，不双计现金，不获事件全集/首发资格。最小重开为真实完整现金/拆分首发记录和足够独立变化，再按原门核现金机会成本。',
 'style_estimated_continuation':'旧AER239-05 MID/CN原始领先不是本MID/RED精确父；本次过去63日估计后20日误差可非零，但不是剥尽全部市场风险。与同20日raw动量控制的各情景差单独解释，固定各半追加必要比较已收益前冻结，不增加候选N。最小重开为独立风格/市场首发样本、样本外beta稳定与双腿切换，在同固定各半及原三情景/事件功效门核验。',
 'style_fixed_reference':'这是同一style_estimated_continuation候选对固定MID/RED各半的必要机会成本比较；信息provider/公式key完全同一，不新增N。原始20日动量比较结论保持，固定对照差回答择时增量而不能独立证明beta因果。最小重开需独立样本在同静态篮子机会成本及原科学门下复验。'}[d['kind']]
analysis['decision'] += ' '+new_judgment+' 机制真实主导切换与篮子变化另见mechanism-audit原账，不能把目标状态/买笔数当独立事件。'
''' +s[b:]
p.write_text(s,encoding='utf-8')
p=C/'strong_reference.py';s=p.read_text(encoding='utf-8');a=s.index('OLD = {');b=s.index('ledger = ',a)
s=s[:a]+'''OLD = {
 'parent01':('research-e49bca5b589040df93b7605390b0ad6f','AER240-01','information','AER245-01','同来源同30%袖直接父；本次matched重放旧provider目标，非旧目标文件字节同一。'),
 'sector_equal':('research-e49bca5b589040df93b7605390b0ad6f','AER240-04','matched','AER245-02','同核心同六行业等权低换手机会成本；同窗口本金/scenario原账，独立Base cap并非实现风险事后匹配。'),
 'gold_static':('research-a0fb832845a44cfcad8f14e8856aaf9e','AER241-03','matched','AER245-01','同TEN核但CN/GOLD各半而非原Base其他持仓，资产结构不同，属于已曝光配置参考而非同目标必要控制。')}
''' +s[b:]
s=s.replace("for new_item, (old_run, old_item, role) in OLD.items():","for label, (old_run, old_item, role,new_item,comparability) in OLD.items():").replace("ART / 'strong-readback' / old_item","ART / 'strong-readback' / label").replace("'historical_role': role, 'historical_bundle_sha256':","'historical_role': role,'comparability':comparability, 'historical_bundle_sha256':").replace("'historical_role': row['historical_role'],","'historical_role': row['historical_role'],'comparability':row['comparability'],")
p.write_text(s,encoding='utf-8')
p=C/'mechanism_audit.py';s=p.read_text(encoding='utf-8');a=s.index("for column in (");b=s.index('    if column in receipt:',a)
s=s[:a]+"for column in ('bond_core','risk_sleeve','gold_overlay','sector_gross','shrinkage','alpha','beta','sample_out_error20','futures20','producer_share','red_cash_yield','cn_cash_yield','red_downside','cn_downside','red_share','mid_share','risk_scale','target_gross'):\n"+s[b:]
s=s.replace("if definition['kind'] == 'style_with_bond_core':\n            subset = p.loc[p.ts_code.isin(('159919.SZ', '510500.SH'))]","if definition['kind'] in ('sector_diagonal_shrinkage','metals_relative_pricing','realized_distribution_risk','style_estimated_continuation','style_fixed_reference'):\n            subset = p.loc[p.ts_code.isin(required[role])]\n            if definition['kind']=='sector_diagonal_shrinkage':subset=subset.loc[subset.ts_code.ne('511260.SH')]")
p.write_text(s,encoding='utf-8')
# Preserve v2 accepted bytes and append exact implementation/count clarification.
(R/'reports/research-82363f2af56c47d2acab6975598d0ac5/plan-implementation-clarification.md').write_text('父已收益前通过v2。旧草案N5/M=R6是错误预期：三个集合均按中央candidate/formula/provider去重，以真实回执为准；同05仅增必要比较不增N。公共原描述性evaluation严格三个角色，故使用两comparison，不改公共框架；05信息provider、公式、key不改。02六行业均动态new_trade，TEN holding；本次matched目标精确重放旧AER240-04，参与声明同新六行业new_trade，不把旧父全部holding当本轮动态资格。zero variance数值容忍为1e-28，score同inf直接同分。原v1/v2字节保留。',encoding='utf-8')
print('analysis/maps/helpers complete before first account')