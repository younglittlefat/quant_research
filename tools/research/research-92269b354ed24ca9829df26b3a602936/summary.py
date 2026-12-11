"""FIRE60 reviewer-facing result from registered native account books."""
from quant_research.adapters.storage import read_json, write_json
from study_v2 import ROOT, RUN, OUT, REPORT, MODELS

ITEMS=[f'FIRE60-{i:02}' for i in range(1,6)]
def pct(v):return f'{100*v:.3f}%'
def pp(v):return f'{100*v:+.3f}'

def main():
    progress=read_json(REPORT/'receipts/task-progress-final.json')
    inventory=read_json(REPORT/'receipts/account-inventory.json')
    assert progress['ready'] and (progress['N'],progress['M'],progress['R'])==(5,5,5)
    assert inventory['role_paths']==105 and inventory['reference_cells_inherited']==1872
    data=[read_json(OUT/'analysis'/item/'metrics.json') for item in ITEMS]
    rows=[]
    for m in data:
        by={v['role']:v for v in m['roles']};cash=m['cash_bridges']
        rows.append({'item_id':m['item_id'],'mechanism':m['name'],
          'candidate_annual_return':by['candidate']['annual_return'],
          'candidate_volatility':by['candidate']['annual_volatility'],
          'candidate_drawdown':-by['candidate']['max_drawdown'],
          'control_annual_return':by['control']['annual_return'],
          'parent_annual_return':by['parent']['annual_return'],
          'reverse_annual_return':by['reverse']['annual_return'],
          'deployed_base_annual_return':by['base:candidate']['annual_return'],
          'control_gap':m['comparisons']['control']['normal']['annual_return_gap'],
          'parent_gap':m['comparisons']['parent']['normal']['annual_return_gap'],
          'base_gap':m['comparisons']['base:candidate']['normal']['annual_return_gap'],
          'withdrawal_terminal_nav_cny':by['candidate_withdrawal']['terminal_nav_cny'],
          'withdrawal_total_wealth_cny':by['candidate_withdrawal']['total_wealth_cny'],
          'double_cost_withdrawal_terminal_nav_cny':by['candidate_withdrawal_cost']['terminal_nav_cny'],
          'double_cost_withdrawal_total_wealth_cny':by['candidate_withdrawal_cost']['total_wealth_cny'],
          'withdrawal_net_paid_coverage':cash[0]['net_paid_coverage'],
          'double_cost_net_paid_coverage':cash[1]['net_paid_coverage'],
          'reserve_breach_days':by['candidate_withdrawal']['reserve_breaches'],
          'double_cost_reserve_breach_days':by['candidate_withdrawal_cost']['reserve_breaches'],
          'forced_sales':by['candidate_withdrawal']['forced_sales'],
          'double_cost_forced_sales':by['candidate_withdrawal_cost']['forced_sales'],
          'qualification_eligible':m['qualification']['eligible'],
          'review':str(REPORT/'candidates'/m['item_id']/'review.md')})
    assert all(not r['qualification_eligible'] for r in rows)
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':60,
        'N':5,'M':5,'R':5,'reference_cells_inherited':1872,
        'reference_recomputed':0,'items':rows})
    lines=['# FIRE60：银行盈利、信用与存贷余额五项研究','',
      f'中央任务 `{RUN}` 完成5个实质候选、5次100万元原生同cohort完整比较及5份经济复盘，N/M/R=5/5/5；1872/1872长期参考继承、旧参考重算0。正式替代/新认证Base均0，生产不变。',
      '',
      '2022-01-04—2025-12-31共969会话、各角色空仓起账、17个60会话形成日。普通/双费/T+2/提款/双费提款及反向均真实运行，账户有订单、仓位、现金与NAV。01—04固定50%银行、35%/15%两国债目标；05依冻结压力门在50%与25%银行预算间切换。真实每日Base有自己的黄金/carry与不同资产池，比较总体经济结果但不声称纯银行信号因果。',
      '',
      '| 候选 | 净年化 | 波动 | 回撤幅度 | 对control/pp | 对parent/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| [{r['item_id']} {r['mechanism']}](candidates/{r['item_id']}/review.md) | {pct(r['candidate_annual_return'])} | {pct(r['candidate_volatility'])} | {pct(r['candidate_drawdown'])} | {pp(r['control_gap'])} | {pp(r['parent_gap'])} | {pp(r['base_gap'])} |")
    lines += ['',
      '01净利息增长略胜利润增长控制，但败同池匹配与反向。02手续费变动在同前期收入分母下胜净利息/归母利润增量控制，不过反向更强；这只是同分母替代排序未复现候选差异，不能排除盈利、价值或价格共同解释。03减值负担变化败当期低负担强控。04存贷余额增量差胜存款单边、败低贷款单边与反向。05胜两个静态预算的普通财富，但净实付提款覆盖低固定50%；[干预资格补注](candidates/FIRE60-05/intervention-qualification-note.md)表明3个差异形成日仅一次真正进入压力，未达原12次目标干预门。五项均败真实Base和原正式资格。',
      '',
      '| 候选 | 提款末NAV/元 | NAV+已付提款财富/元 | 双费提款末NAV/财富/元 | 净实付覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['item_id']} | {r['withdrawal_terminal_nav_cny']:,.2f} | {r['withdrawal_total_wealth_cny']:,.2f} | {r['double_cost_withdrawal_terminal_nav_cny']:,.2f} / {r['double_cost_withdrawal_total_wealth_cny']:,.2f} | {pct(r['withdrawal_net_paid_coverage'])} / {pct(r['double_cost_net_paid_coverage'])} | {r['reserve_breach_days']}/{r['double_cost_reserve_breach_days']} | {r['forced_sales']}/{r['double_cost_forced_sales']} |")
    lines += ['',
      '净实付覆盖=(实际到账分红现金−实际已发生股息税)/已付提款；卖出本金、应收分红不计。已有费税进入账户NAV，未重复扣减。'+str(inventory['role_paths'])+'个角色路径、'+str(inventory['unique_account_identities'])+'个唯一账户身份及'+str(inventory['physical_manifests'])+'个物理manifest已从原账核验。实际财报为当前供应商修订版，首发PIT和历史银行分类标签尚缺可追溯证据；暴露历史窗不能转称独立未来确认。',
      '',
      '[收益前修正冻结计划](plan-v2.md)、[首版来源池关联更正](preaccount-pool-correction.md)、[来源SHA抄录勘误](source-sha-erratum.md)、[逐候选经济复盘](candidates/)、[机器总表](candidate-summary.json)、[执行复盘](process-review.md)、[中央进度](receipts/task-progress-final.json)、[NAS异目录回读](receipts/archive.json)可核。下一获授权FIRE轮从中心领取新task61。']
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    process=['# FIRE60 执行与证据边界','',
      '前驱FIRE59已completed，本轮中心领取新task60，1872长期参考格继承、旧参考重算0。先精确检索历史FIRE及银行来源/存贷旧家族并回读NAS原文；精确词无命中不作新颖性证明。真正来源`income_vip`与`balancesheet_vip`各12页、报表单位人民币，原页SHA和字段缺值保留；银行当前分类及供应商最新修订不等于首发PIT。',
      '',
      '父收益前审读草案，01—03、05定下强控制及资本动作，04从不当“现金兑现”利润式改为存款减贷款账面增量/前资产。首正式代码/计划在目标前冻结后，其五项全字段交集被父只读审查发现是非必要池限制；旧设计、目标/实施预检成功原件不改，当时0账户0收益。另立`study_v2.py`、`plan-v2.md`、designs/target-preflight/feasibility-v2，把五项改为各自必要字段池；公式、门槛、cohort、角色预算不随账户收益改变。修正版冻结后17日预检全过，05真实仅一次进入压力状态。来源哈希在两份冻结计划中有一次截短抄录，[勘误](source-sha-erratum.md)保留原字节并指出原source-audit及实际绑定full-grid SHA正确。',
      '',
      '代表百万真实Base七步验证通过；第一次代表脚本读session包装层发生KeyError，随后仅改取record并重新验证，失败事实保留。初段history_reading实际混合历史/来源/设计工作，不回填为纯历史时钟；各阶段按实际边界结束。',
      '',
      '五项严格依次每次完整账户后即读取21个角色路径、订单/仓位/现金/NAV、实际费税、提款现金桥、强控、坏年、反向与原资格函数，登记经济复盘后才运行下一项。05原生订单/仓位证明2025-06-26目标→次日成交由约52.606%银行降至24.132%，T+2于6月30日成交；3个与固定50%有差的形成日不等于3次独立切换，原campaign最低12次干预未达。原bootstrap已运行而独立功效评价未运行；原资格`switching=false`是双费/T+2相对真实Base非负检查，和实际预算切换并不矛盾。原review不改，另立同comparison关联补注。',
      '',
      '所有五项仅暴露历史描述，未改变生产、原资金或科学门；未宣称零错误、长期alpha或正式确认。中央N/M/R、原生账户身份、NAS哈希及异目录角色回读在最终回执。']
    (REPORT/'process-review.md').write_text('\n'.join(process)+'\n',encoding='utf-8')
    conclusion=('FIRE60 completed five distinct native 1m-CNY same-cohort bank comparisons and all five economic reviews; '
      '1872/1872 long-reference cells inherited without recomputation. Net interest growth beats profit-growth but loses matched and reverse controls; '
      'fee-change beats same-denominator NII and NI controls in exposed history but loses reverse, with no causal exclusion of earnings/value/price; '
      'credit-burden change loses current-burden control; deposit-minus-loan balance expansion loses low-loan control and reverse. '
      'Double-pressure bank budget executed one real 50-to-25% reduction but only three differing target formation dates, below the native minimum 12; '
      'fixed-50 paid withdrawal coverage and true deployed Base remain stronger. All five trail Base and fail original qualification; '
      'current revised statements and viewed historical window lack original PIT/future confirmation. Linked preaccount pool correction, source-SHA erratum '
      'and intervention addendum preserve original evidence. No formal replacement/new certified Base, production unchanged; next authorized FIRE round needs new task61.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE60 summary/process/conclusion written',flush=True)

if __name__=='__main__':main()
