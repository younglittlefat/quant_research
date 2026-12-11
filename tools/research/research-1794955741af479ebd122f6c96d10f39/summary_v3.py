"""Produce FIRE57 delivery overview from native, already reviewed account books."""
from quant_research.adapters.storage import read_json,write_json
from study_v3 import OUT,REPORT,RUN

ITEMS=[f'FIRE57-{i:02}' for i in range(1,6)]
PARENT={
 'FIRE57-01':'单独价格动量',
 'FIRE57-02':'宽已实付池ROE变化',
 'FIRE57-03':'同池营业利润增量/旧资产',
 'FIRE57-04':'余额下降窄池销售增量/旧资产',
 'FIRE57-05':'同池CFO增量/旧购建额',
}
def pct(x):return f'{100*x:.3f}%'
def pp(x):return f'{100*x:+.3f}'

def main():
    m=[read_json(OUT/'analysis'/i/'metrics.json') for i in ITEMS]
    inv=read_json(REPORT/'receipts/account-inventory.json')
    all_roles=read_json(REPORT/'receipts/all-role-participation-summary.json')
    assert inv['role_paths']==105 and all_roles['roles']==80 and all_roles['all_passed']
    rows=[]
    for x in m:
        item=x['item_id'];by={r['role']:r for r in x['roles']};c=by['candidate'];w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];q=x['comparisons']
        rows.append({'item_id':item,'mechanism':x['name'],'candidate_annual_return':c['annual_return'],
          'control_annual_return':by['control']['annual_return'],'parent_annual_return':by['parent']['annual_return'],
          'deployed_base_annual_return':by['base:candidate']['annual_return'],
          'candidate_max_drawdown':c['max_drawdown'],'control_max_drawdown':by['control']['max_drawdown'],
          'control_gap':q['control']['normal']['annual_return_gap'],'parent_gap':q['parent']['normal']['annual_return_gap'],
          'base_gap':q['base:candidate']['normal']['annual_return_gap'],
          'withdrawal_terminal_nav_cny':w['terminal_nav_cny'],'withdrawal_total_wealth_cny':w['total_wealth_cny'],
          'double_cost_withdrawal_terminal_nav_cny':wc['terminal_nav_cny'],
          'double_cost_withdrawal_total_wealth_cny':wc['total_wealth_cny'],
          'withdrawal_net_paid_coverage':x['cash_bridges'][0]['net_paid_coverage'],
          'reserve_breach_days':w['reserve_breaches'],'double_cost_reserve_breach_days':wc['reserve_breaches'],
          'forced_sales':w['forced_sales'],'double_cost_forced_sales':wc['forced_sales'],
          'qualification_eligible':x['qualification']['eligible'],
          'economic_review':str(REPORT/'candidates'/item/'review.md')})
    assert len(rows)==5 and not any(z['qualification_eligible'] for z in rows)
    write_json(REPORT/'candidate-summary.json',{'run_id':RUN,'round_number':57,'N':5,'M':5,'R':5,
      'reference_cells_inherited':1872,'reference_recomputed':0,'items':rows})
    lead=['# FIRE57：经营续存、ROE变化与销售现金代理','',
      f'中央任务 `{RUN}`：五个不同候选、五项完整同cohort原生比较、五项逐项经济复盘，N/M/R=5/5/5。1872/1872个长期参考格原样继承并复核，旧参考重算0。正式替代0、新认证Base0，部署每日Base和生产均未变。', '',
      '同cohort：2022-01-04—2025-12-31，969会话，100万元空仓起账，17个每60会话形成日。候选/控制/parent/reverse均50%股票、35%与15%两只国债ETF；真实部署Base每日carry且资产池和权重不同。每项保留普通、双费、T+2、提款和双费提款的原生订单/持仓/现金/NAV。下表收益是账户扣已发生成本的净年化；回撤为幅度。', '',
      '| 候选 | 净年化 | 波动 | 回撤 | 对主控制/pp | parent及差/pp | 对真实Base/pp |',
      '|---|---:|---:|---:|---:|---|---:|']
    for x,z in zip(m,rows):
        c=next(r for r in x['roles'] if r['role']=='candidate')
        lead.append(f"| [{z['item_id']} {z['mechanism']}](candidates/{z['item_id']}/review.md) | {pct(c['annual_return'])} | {pct(c['annual_volatility'])} | {pct(-c['max_drawdown'])} | {pp(z['control_gap'])} | {PARENT[z['item_id']]} {pp(z['parent_gap'])} | {pp(z['base_gap'])} |")
    lead += ['', '直接主控制逐项隔离：01为FIRE56-02付款事件双袖取消旧目标利润率续存门；02为相对低PB且双年ROE可见的完全同池按实付率排序；03为收入增长同池销售增量/旧资产；04为双年同科目可用宽池销售增量/旧资产；05为购建后销售上升同池销售增量/旧资产。parent是诊断参照，不代替真实Base。01/02候选对主控制均失败，03仅+0.204pp且双费提款-0.021pp；04/05经济与提款表现更差。五项均未过原资格函数，旧暴露窗口和首发财报vintage缺证。', '',
      '| 候选 | 提款末NAV/元 | NAV+已付提款财富/元 | 双费提款末NAV/财富/元 | 净实付覆盖普通/双费 | 储备不足日普通/双费 | 强卖普通/双费 |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for x,z in zip(m,rows):
        by={r['role']:r for r in x['roles']};w=by['candidate_withdrawal'];wc=by['candidate_withdrawal_cost'];cb=x['cash_bridges']
        lead.append(f"| {z['item_id']} | {w['terminal_nav_cny']:,.2f} | {w['total_wealth_cny']:,.2f} | {wc['terminal_nav_cny']:,.2f} / {wc['total_wealth_cny']:,.2f} | {pct(cb[0]['net_paid_coverage'])} / {pct(cb[1]['net_paid_coverage'])} | {w['reserve_breaches']}/{wc['reserve_breaches']} | {w['forced_sales']}/{wc['forced_sales']} |")
    lead += ['', '**FIRE57-05普通与双费提款均有22个储备不足日**，尽管未付提款为零；这是原 spending/reserve 门的真实失败。净实付覆盖=(已实际到账现金−已发生股息税)/已付提款，卖出本金和应收不计；实际费税已入NAV，不再重复扣。', '',
      '01的旧收入名单续存“剔除35位置”不是35次财报恶化或成交；[关联来源补注](candidates/FIRE57-01/measurement-supplement.md)拆为当前来源行消失7、两形成之间有新收入信息10、没有新收入信息18，且3个名字仍重入收入袖。01唯一全池fallback可能重纳不合格旧名。03复盘波动文字舍入[勘误](candidates/FIRE57-03/wording-correction.md)为+0.116pp；04合同负债/预收款双年同科目优先规则见[措辞澄清](candidates/FIRE57-04/wording-correction.md)。原已登记经济复盘保留。', '',
      f"{inv['role_paths']}角色路径、{inv['unique_account_identities']}唯一账户身份、{inv['physical_manifests']}物理manifest经原账回读；80个非Base角色的双国债持有、T+1/T+2与股票参与检查通过。静态目标差01为8/17、02—05为17/17，不是独立发布、实际成交或功效；独立功效评价器未运行。", '',
      '[冻结初稿](plan.md)、[v3经济修订](plan-revision-v3.md)、[逐项复盘](candidates/)、[机器摘要](candidate-summary.json)、[流程复盘](process-review.md)、[中央最终进度](receipts/task-progress-final.json)及[归档回执](receipts/archive.json)可核。下一获授权FIRE研究须中央新建task58。']
    (REPORT/'README.md').write_text('\n'.join(lead)+'\n',encoding='utf-8')
    process=['# FIRE57 执行与机制复盘','',
      '前驱FIRE56中央任务已completed，领取FIRE57新task；1872长期参考继承，旧参考未重算。先读前驱五项经济复盘和更正、精确历史检索原文，源数据以真实载体/时点及缺值核查。来源初始17形成日30,931行；完整五会话源网格194日356,351行，经公共目标每60会话取17日且所选行逐值保持。两年ROE来源可用，原indicator与年度表BPS观测均为空，故未验证股数稀释。', '',
      '第一份已冻结计划及v1代码在目标前冻结。第一次目标预检因来源帧已仅17形成日、再按12抽样导致约720会话间隔而失败，零账户零收益；保留原始`target-preflight-failure.json`。关联修正到五会话源网格后，v2的01目标对控制8/17期不同，但02硬性ROE正且同比改善在首日经同业至少四股过滤只余35行，低于原生40行，目标生成失败；保留`target-preflight-failure-v2.json`。这两个失败均不能计入五项完整比较；v2已经观察01目标，不能把v3称为本轮所有目标之前冻结。', '',
      'v3在任何v3目标或所有账户收益前另立经济修订：02取消硬性ROE正/增长准入，在已实付、PB正、双年ROE可见相对低PB池内按ROE百分点变化排序，主控制同池按实付率、parent宽池按ROE变化，reverse倒排。01、03—05公式保持，01同步执行已记录的旧利润率门与新付款/fallback边界。v3设计及其代码SHA先冻结，20个目标/实施预检通过；代表账户七步验证通过，先完成01且立即中央经济复盘，再完成02—05与100%复盘。所有账户是旧暴露窗口的描述性计算，财报现有修订版不能替代首发PIT。', '',
      '01目标名单剔除35位置的原经济复盘后，独立诊断拆为7个当前来源行消失、10个形成间新收入信息、18个无新收入信息；3个被剔除旧名又因新付款或全池fallback重入。补注与原账均保留，不改账户。03复盘+0.117pp波动文字舍入应为+0.116pp，04预收义务回退措辞按双年同科目精确定义；关联勘误保留已登记原件。05提款普通/双费各22储备不足日、各1次强卖，原资格函数spending/reserve失败。', '',
      '五项完整比较均有真实订单、持仓、现金、NAV和成本；五项普通/双费/T+2/提款/双费提款经济复盘全部注册。80个非Base角色参与检查通过，105角色路径回读。参考1872/1872完成且错误、缺格为空；旧参考重算0。正式替代与新增认证Base0，生产、授权本金和长期科学门不变。', '',
      '从任务领取到手工source_design span登记前的准备阶段计时缺口保持未知；后续阶段时钟与原件保留，不推算节省或零错误。v1/v2零账户目标失败、修订与上述勘误均列于原件；回读/归档后才能结案。']
    (REPORT/'process-review.md').write_text('\n'.join(process)+'\n',encoding='utf-8')
    conclusion=('FIRE57 completed five distinct native same-cohort comparisons and five registered economic reviews. '
      'The first two variants and customer-obligation/capex-sales rules fail their direct controls; '
      'incremental-gross has only +0.204pp ordinary control gap and -0.021pp under double-cost withdrawal. '
      'FIRE57-05 breaches the 8% reserve on 22 days in each withdrawal scenario. '
      'All five fail original qualification, including first-publication PIT and independent future confirmation. '
      'The v1/v2 target-preflight zero-account failures, v3 economic revision, first-review retention-source correction, '
      'and linked wording corrections remain in the original record. No formal replacement or new certified Base; '
      'production unchanged. Next authorized FIRE research requires new task58.')
    write_json(REPORT/'conclusion.json',{'conclusion':conclusion})
    print('FIRE57 summary/process/conclusion written',flush=True)

if __name__=='__main__':main()
