"""Render five actual economic reviews and untouched qualification from original books."""
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from study import ROOT,RUN,OUT,REPORT,policy,TITLES

def main():
    rows=[];lines=['# FIRE69：五个完整候选与经济复盘','',
      '本轮100万元空仓、2022-01-04至2025-12-31原969会话同cohort；17形成、60会话间隔，原每日Base强制比较。研究目标是寻找可替代当前部署的策略。原长期1872参考继承、旧参考重算0。2历史配置改进、2独立价量探索、1灵活现金增量变体，原计划与收益前更正保留。',
      '', '|候选|普通年化|波动|回撤幅度|提款NAV/元|含已付提款财富/元|净实付覆盖提款|判断|', '|---|---:|---:|---:|---:|---:|---:|---|']
    for i,key in enumerate(policy.KEYS,1):
        item=f'FIRE69-{i:02}';m=read_json(OUT/'analysis'/item/'metrics.json');notes=read_json(REPORT/'candidates'/item/'judgment.json')
        c=next(r for r in m['roles'] if r['role']=='candidate');w=next(r for r in m['roles'] if r['role']=='candidate_withdrawal');b=next(r for r in m['roles'] if r['role']=='base:candidate')
        cash=next(r for r in m['cash_bridges'] if r['role']=='candidate_withdrawal')
        rows.append({'item_id':item,'mechanism':TITLES[key],'candidate':c,'withdrawal':w,'net_paid_coverage':cash['net_paid_coverage'],'base':b,'qualification':m['qualification'],'judgment':notes,'review_ref':reference(REPORT/'candidates'/item/'review.md')})
        lines.append(f"|[{item}](candidates/{item}/review.md)|{100*c['annual_return']:.3f}%|{100*c['annual_volatility']:.3f}%|{-100*c['max_drawdown']:.3f}%|{w['terminal_nav_cny']:,.2f}|{w['total_wealth_cny']:,.2f}|{100*cash['net_paid_coverage']:.3f}%|{notes['decision']}|")
    base=rows[0]['base'];bm=read_json(OUT/'analysis/FIRE69-01/metrics.json');bw=next(r for r in bm['roles'] if r['role']=='base:candidate_withdrawal');bc=next(r for r in bm['cash_bridges'] if r['role']=='base:candidate_withdrawal')
    lines+=['',f"真实每日Base普通净年化{100*base['annual_return']:.3f}%、波动{100*base['annual_volatility']:.3f}%、回撤幅度{-100*base['max_drawdown']:.3f}%；提款NAV {bw['terminal_nav_cny']:,.2f}元、含已付财富{bw['total_wealth_cny']:,.2f}元、净实付覆盖{100*bc['net_paid_coverage']:.3f}%。Base同时是总体经济价值和原正式资格强制比较。股票/债券/黄金、平均现金和每日carry不同，详见原账暴露、费税和贡献。",'',
      '每项候选、三必要强控各五场景，反向普通和真实Base五场景，共26角色路径/项、130角色路径。普通、双费、T+2、提款、双费提款逐项原账核验；105非Base路径采用冻结prepare_check重做inspect_participation，Base角色例外。物理新算/复用数量以[账户清单](receipts/account-inventory.json)实际事件与manifest为准，角色路径不是独立账户或独立样本。', '',
      '03/04前两形成同现金率暖机，2022-07-06起新信号；各角色按自己的实际delay对齐。全cohort与新规则期分母/暖机损益/风险见各复盘与active-window.json和原生account_summary-v2；它们是已有账户切片，不是独立起账或样本外。', '',
      '目标形成干预、真实成交、来源发布与统计功效分开。原门必须按原函数判断；2019扩窗、首发PIT、独立确认/功效均未执行或未获，本旧窗不给正式替代或新认证Base。提款NAV与NAV加已付提款财富分列，净实付仅现金到账减已发生股息税，不含应收、卖出本金或再重复扣费；8万元储备持续检查。', '',
      '原生account_summary资产分类unknown，独立储备余额表未持久化。暴露为研究者按实际两国债/黄金518880/准入股票代码的附加映射；储备只以原breach/forced-sale/日现金与8万元规则核查，缺项保持。04/05强卖日期属实际新规则期，补注另存。02原20股零账户目标因原14槽在其收益前修正为每袖6名，原目标/计划保持；02反向次同分行为的收益后诊断与限制见[反向补注](candidates/FIRE69-02/reverse-tie-addendum.md)。', '',
      '[原冻结计划](plan-v2.md)、[02原槽修正版](plan-v3-slot-fix.md)、[收益前实现说明](prefreeze-implementation-note.md)、[流程偏差](process-deviations.md)、[零账户条目原生关联](runtime-item-association.md)及[最终结案/归档回读](receipts/archive.json)。来源预筛撤回不凑候选，两个浮点诊断失败、来源脚本tuple错误及警告原件保留，不称零错误。计时缺口保持未知，不称已证明效率改善。生产、经济合同和原科学门未改；父窄交付关联补丁仅接续本FIRE runtime，不重跑账户。']
    conclusion='FIRE69五机制完整比较及全部经济复盘完成；总经济价值与原资格均以真实每日Base强制比较，旧曝光/PIT/独立确认缺口保持，无正式替代和新认证Base；机制与最小重开条件逐项见原复盘。'
    write_json(REPORT/'conclusion.json',{'run_id':RUN,'round':69,'N':5,'M':5,'R':5,'formal_replacements':0,'new_certified_base':0,'production_changes':0,'reference_inherited':1872,'reference_recomputed':0,'candidates':rows,'conclusion':conclusion})
    (REPORT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Five economic reviews summarized from actual books',flush=True)

if __name__=='__main__':main()
