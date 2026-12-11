"""Summarize existing books, archive/read back, close once; no economic replay."""
from datetime import datetime,timezone
import argparse,shutil,json
from common import *
from study import CANDIDATES
from quant_research.adapters.storage import file_hash,RunStore
from quant_research.core.evaluation import holm

def summarize():
    l=ledger();rows=[read_json(REPORT/'candidates'/r['item_id']/'economic-details.json') for r in CANDIDATES]
    hp=holm([r['base_inference']['one_sided_p'] for r in rows]);base=rows[0]['primary']['control'];bc=rows[0]['costs']['base']
    for r,p in zip(rows,hp):r['family_holm_p']=float(p)
    progress=session.task_progress(l);write_json(REPORT/'economic-summary.json',rows);write_json(REPORT/'acceptance-progress.json',progress)
    if (progress['N'],progress['M'],progress['R'])!=(5,5,5) or not progress['ready']:raise RuntimeError('Delivery incomplete')
    refs={x['account_id']:x['manifest_ref'] for r in rows for x in r['account_refs'].values()}
    lines=['# Round8 股票多空实机研究验收','',f'任务 `{RUN}`：N/M/R=5/5/5，5个不同候选完整比较，全部已回测候选经济复盘100%；正式替代0，生产不变。','',
      '## Cohort、Base与边界','',
      '2024-03-26—2026-04-21，501交易会话、25形成日；每个账户独立100万元空仓起账。该窗口已暴露，财报为保留版本，不能称新样本外。每项8个原生角色（候选、匹配、反向、直接父公式、两组双费/延迟）及3个真实研究Base情景，共55角色引用、'+str(len(refs))+'个不同账户身份。九张原生账表、资金及来源审计齐全。Base/控制/情景均不计新候选。','',
      '实际研究Base为EMN42-B1原1250行/500只股票目标，不是部署策略。候选是主板50名额、每股目标2%、每行业最多7股的只做多残差选股，未执行真实卖空；Base保留原全板块范围。所有账户同现金模型，下一交易日原始开盘、板块合法数量、停牌/涨跌停、ADV20的1%上限及现金约束；10bps佣金最低5元，另含印花/过户、FIFO分红补税。双费翻倍交易费用、不直接翻倍分红税，延迟为T+2。','',
      '五项为不同经济父机制的固定variant，不宣称五个新母机制。直接父公式在相同可用源掩码、50名额、行业/风险残差规则下重建，不能冒充旧E53十名额账户或历史冠军。来源事件按已可用公司/财年/披露日的年报对去重，数量不等于25形成日、目标差异、成交干预或功效。','',
      '## 普通情景的收益、风险与经济解释','',
      '| 策略 | 年化收益 | 相对Base | 年化波动 | 最大回撤 | 总成本(元) | 相对直接父公式年化差 |','|---|---:|---:|---:|---:|---:|---:|',
      f"| 真实研究Base EMN42-B1 | {base['annual_return']:.4%} | — | {base['annual_volatility']:.4%} | {base['max_drawdown']:.4%} | {bc['total_cost_cny']:,.2f} | — |"]
    for r in rows:
        c=r['primary']['candidate'];rid=r['item_id'];link='review-corrected.md' if rid=='EMN55-01' else 'review.md'
        lines.append(f"| [{rid} {r['name']}](candidates/{rid}/{link}) | {c['annual_return']:.4%} | {100*r['primary']['annual_return_gap']:+.4f}pp | {c['annual_volatility']:.4%} | {c['max_drawdown']:.4%} | {r['costs']['candidate']['total_cost_cny']:,.2f} | {100*r['parent_comparison']['annual_return_gap']:+.4f}pp |")
    lines+=['']
    for r in rows:
        meaning='新定义连直接父公式也未胜过，未看到该改动带来收益增益。' if r['parent_comparison']['annual_return_gap']<=0 else '相对直接父公式出现历史收益改善，但这只是局部证据，仍须胜过真实Base并满足风险。'
        if r['primary']['annual_return_gap']<0 and r['costs']['candidate']['total_cost_cny']<r['costs']['base']['total_cost_cny']:meaning+='虽然交易总成本低于Base，净收益仍落后，不能用费用解释全部差距。'
        lines.append(f"- **{r['item_id']} {r['name']}**：{r['delta']} 相对真实Base年化差 {100*r['primary']['annual_return_gap']:+.4f}pp，匹配控制差 {100*r['matched_control']['annual_return_gap']:+.4f}pp，直接父公式差 {100*r['parent_comparison']['annual_return_gap']:+.4f}pp；实际行业最高 {r['exposure']['max_industry']:.2%}。{meaning} 结论：{r['decision']} 资格缺项：{'；'.join(r['qualification']['failures'])}。")
    lines+=['','对真实Base使用20会话区块、2000次bootstrap，首项即按预冻结五候选族报告Bonferroni，最终另计算Holm（见economic-summary.json）。这是统计显著性检验，统计功效没有计算；未重新认证旧EMN52完整资格。来源版本、样本暴露、匹配及实际风险失败都保留，数量/复盘达标不等于可以替代。','',
      '## 首份复盘与真实流程发现','',
      'EMN55-01的全部11角色完成后立即六项经济复盘及中央登记，N/M/R=1/1/1；另外四项工作负载当时为空。源代码/真实账表核对发现初稿将已扣费用和分红税的持仓归因叫作“毛损益”，首项阶段追加review-corrected.md和更正交付，初稿原件保留。11账户净贡献求和与期末利润相符，最大残差1.63e-9元，账户无需重算。后续模板用正确术语。时序证据见receipts/first-review-order-stable.json及固定首阶段计时快照。','',
      '首份经济复盘登记后，可选观察事件用了不支持的名字而报错；中央复盘已成功，原代码/失败日志保留在artifacts的failures目录，随后沿用已有efficiency_review事件。这是报告尾部故障，没有丢弃账户或重开任务。','',
      '在第一候选执行后补做显式ledger.preflight，发现中央登记仍保留Round6运行时代码，13文件与当前不同；七步代表成功不能代替这项检查。此时序遗漏如实保留，不把后补说成执行前已有。既有经济mandate、统计/费用/输入不更改，采用原版本修订机制更新公共runtime；原冻结campaign和已审计账户保留，后续实际恢复按根任务验证的修复方案执行。最终回执记录修订、resume和main预检结果。','',
      '精确storage search已查询5个相关方向，当前外部检索范围79/79文档可验证；读EMN51、E53、EMN54及accrual命中旧EMN26/34/35/49原文。旧强者应计信号多使用归母利润水平或分析师预期复合，本项是总利润应计年度变化，不能把旧强者收益继承为本项证据。覆盖是有界检索，不证明全历史新颖性。','',
      '## 归档与结案','',
      '有效账户、冻结定义、源事件、失败、旧版及更正复盘、脚本均以NAS哈希存储；receipts/support-archive.json记录异目录逐SHA恢复。现有公共closeout另核验每个账户/复盘/原件，evidence_archive与storage_measurements记录本次批量效果。完成回执见receipts/closeout.json，最终状态见receipts/final-state.json；本worktree预检见receipts/final-preflight.json，main接手与清理后预检由父任务另行执行及登记。临时worktree交父任务在保全回读、合入后清理；本agent不自行删除。','',
      '所有长期规范/公共代码修改由父任务负责；本lane只生成自己的研究产物。无实盘交易、无每日策略或调度变化。未观测的早期设置时间保持未知。','']
    (REPORT/'README.md').write_text('\n'.join(lines),encoding='utf8')

def archive():
    l=ledger();p=REPORT/'receipts/support-archive.json'
    if p.exists():return read_json(p)
    code=OUT/'source-code';shutil.copytree(Path(__file__).parent,code/'tools',ignore=shutil.ignore_patterns('__pycache__'),dirs_exist_ok=True)
    # Exact economic dependencies and account identities already bind every table; preserve current shared Python source too.
    shutil.copytree(ROOT/'src/quant_research',code/'quant_research',ignore=shutil.ignore_patterns('__pycache__'),dirs_exist_ok=True)
    bundle=l.store.freeze_tree(OUT)
    dest=Path('D:/bt_shared_data/quant_research/round8-emn-readback')/bundle['sha256'][:16]
    if not dest.exists():l.store.restore_tree(bundle['sha256'],dest)
    manifest=read_json(l.store.resolve(bundle['sha256']))
    for name,row in manifest['files'].items():
        if file_hash(dest/name)!=row['sha256']:raise RuntimeError('readback differs '+name)
    accounts=RunStore(dest/'campaign/_accounts');checked=set()
    for r in read_json(REPORT/'economic-summary.json'):
        result=read_json(dest/'campaign'/LANE/'items'/r['item_id']/'result.json')
        for ref in {**result['accounts'],**result['base_accounts']}.values():
            if ref['account_id'] in checked:continue
            tables,_=accounts.load_account(ref['account_id'],ref['identity'],required=True);assert len(tables)==9;checked.add(ref['account_id'])
    receipt={'run_id':RUN,'bundle':bundle,'readback_path':str(dest),'verified_files':len(manifest['files']),'verified_native_accounts':len(checked),'readback_passed':True,'storage_measurements':dict(l.store.measurements),'status':'precloseout_task_snapshot; final clock separately archived by closeout'}
    revision=l.store.put('operational_review',RUN+'/support-archive',receipt)
    assert l.store.get('operational_review',RUN+'/support-archive')==(receipt,revision)
    receipt['mysql_revision']=revision;write_json(p,receipt);print(receipt);return receipt

def close():
    l=ledger();b,_,_=session.load_session(l)
    if b['status']=='completed':print(b['closeout_ref']);return
    summarize();archive()
    with session.session_scope(l):
        check=l.preflight();write_json(REPORT/'receipts/final-preflight.json',check)
    r=session.close_session(l,conclusion='Round8 EMN55: five distinct financial variants, 55 role references, all candidate accounts and economic reviews completed; zero qualified replacements and no production changes. First review corrected before later execution; explicit preflight omission and preserved repair receipts disclosed.',
        evidence_refs=[session.reference(REPORT/'economic-summary.json'),session.reference(REPORT/'receipts/support-archive.json'),session.reference(REPORT/'receipts/first-review-order-stable.json'),session.reference(REPORT/'receipts/first-net-attribution-audit.json'),session.reference(REPORT/'receipts/final-preflight.json'),session.reference(Path(__file__))])
    write_json(REPORT/'receipts/closeout.json',r)
    b,_,_=session.load_session(l);p=session.task_progress(l);state={'run_id':RUN,'status':b['status'],'N':p['N'],'M':p['M'],'R':p['R'],'ready':p['ready'],'closeout_ref':b['closeout_ref'],'handoff':l.handoff(compact=True)}
    assert file_hash(l.store.resolve(b['closeout_ref']['sha256']))==b['closeout_ref']['sha256']
    state['closeout_readback_passed']=True;write_json(REPORT/'receipts/final-state.json',state)
    bundle=l.store.freeze_tree(REPORT);dest=Path('D:/bt_shared_data/quant_research/round8-emn-readback')/('report-'+bundle['sha256'][:16]);l.store.restore_tree(bundle['sha256'],dest)
    receipt={'bundle':bundle,'readback_path':str(dest),'final_state':state};rev=l.store.put('operational_review',RUN+'/final-report',receipt)
    assert l.store.get('operational_review',RUN+'/final-report')==(receipt,rev)
    write_json(OUT/'final-report-receipt.json',{**receipt,'mysql_revision':rev});print({'completed':True,'state':state,'final_report_bundle':bundle})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['summarize','archive','close']);a=p.parse_args();globals()[a.action]()
