"""Archive the real EMN acceptance and close the existing task without replay."""
from pathlib import Path
from datetime import datetime, timezone
import json
import shutil
import subprocess

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, file_hash, read_json, write_json
from quant_research.continuity import session
from campaign import task_paths, ROOT, SETUP, CANDIDATES


def readback(store, bundle, label):
    destination = Path('D:/quant-research-cleanup/20260920') / ('round6-emn-' + label + '-' + bundle['sha256'][:16])
    manifest = read_json(store.resolve(bundle['sha256']))
    if not destination.exists():
        store.restore_tree(bundle['sha256'], destination)
    for name, row in manifest['files'].items():
        if file_hash(destination/name) != row['sha256']:
            raise RuntimeError('archive readback differs: ' + name)
    return {'path':str(destination),'manifest_sha256':bundle['sha256'],'verified_files':len(manifest['files']),'status':'passed'}


def preserved_failure():
    old = SETUP/'base-account-v2/accounts/0d1d187fd79a64977121e7e4cfd90639304cb39a1aee008309f777f8bb8ba944'
    repeated = SETUP/'representative/accounts/accounts/36df67a42df152ee60d28695c4090aaa315d018cb3d1eee53e85a8f65908b975'
    rows=[]
    for name in ('accounting','daily_equity'):
        left=pd.read_parquet(old/(name+'.parquet')).set_index('trade_date')
        right=pd.read_parquet(repeated/(name+'.parquet')).set_index('trade_date')
        for column in left.select_dtypes('number').columns:
            gap=(left[column]-right[column]).abs()
            if gap.max()>0:
                rows.append({'table':name,'column':column,'maximum_absolute_difference':float(gap.max()),'different_rows':int(gap.gt(0).sum())})
    write_json(SETUP/'deterministic-order-failure.json',{
        'status':'preserved_failed_exact_representative','original':str(old),'repeated':str(repeated),
        'actual_failure_event':session.reference(SETUP/'representative/evidence/events.jsonl'),
        'diagnostic_comparison_only':True,'differences':rows,
        'cause':'Process-specific set iteration changed valuation/position row order and floating-point accumulation. Both original accounts remain intact.',
        'repair':'Optional board execution model uses sorted valuation codes; legacy mode preserved. Subsequent independent-process representative-v2 passed exact equality for all nine tables.',
        'repair_commit':'c9df020','new_candidate_count':0})
    historical=SETUP/'code-before-order-repair'; historical.mkdir(exist_ok=True)
    for relative in ('src/quant_research/markets/cash_account.py','src/quant_research/markets/trading_units.py','src/quant_research/core/audit.py'):
        content=subprocess.check_output(['git','show','bec1c4e:'+relative],cwd=ROOT)
        destination=historical/relative; destination.parent.mkdir(parents=True,exist_ok=True); destination.write_bytes(content)


def report_summary(body, report):
    details=read_json(report/'economic-summary-corrected.json')
    base=details[0]['primary']['control']
    lines=[
        '# Round6 EMN 实机研究验收', '',
        f"任务：`{body['run_id']}`。研究交付 **5/5 个不同候选，经济复盘 5/5（100%）**；可替代 Base 的策略 **0 个**。未修改每日生产策略。", '',
        '## 本轮修复与 Base 身份', '',
        'Round5 的阻塞是没有可执行且可信的股票 Base。本轮从 NAS 原件恢复 EMN42-B1 的 1250 行冻结目标（25 个形成日、500 只不同股票，每次 50 只），保留其历史研究 Base 身份，没有把匹配控制改名为 Base。先通过真实输入/目标/执行预检和完整七步代表验证，再初始化原本为空的中心持续账本；原有 15 项 E53 关闭结论继续保留。', '',
        '缺失的 213 只非主板股票数据实际在已有中心表中，恢复 106321 行报价（其中 129 行为已有停牌证据支持的不可交易行情填补），复用 v3 发行人权益裁决。新快照独立保存在 `D:/bt_shared_data/quant_research/round6-emn-snapshots-v1/`，旧快照及既有历史结果未改写。', '',
        '只补充现有现金模型所需的证券数量规则：科创板最少 200 股、之后可按 1 股增加；其余本次证券维持 100 股整手。新增规则仅由显式选择的账户启用，数量规则、50 个名额与实际窗口进入账户身份。科创市价单使用保守的单次 50000 股上限。研究区间适用依据见[上交所投资者教育规则](https://edu.sse.com.cn/tib/qa/c/4761956.shtml)及[交易特别规定原件](https://www.sse.com.cn/lawandrules/sselawsrules2025/repeal/rules/c/10785118/files/f6fc4a1d4c1f469183a013c4dc36a535.pdf)。', '',
        '通用四步 readiness 入口在本研究初始化之后才合入，补验时间为 2026-09-19 16:59:36 UTC，四步全部通过且没有新增账户/中央写入。不能把该补验回执时间说成初始化之前；初始化之前执行的是相同实质要求的真实预检及代表七步。', '',
        '## Cohort 与可比范围', '',
        '- 时间：2024-03-26—2026-04-21，共 501 个交易日；25 个形成日，月度持有。该窗口已被旧研究看过，不是新样本外。',
        '- 每个账户独立以 100 万元现金起账，不提款，不将旧净值按比例放大。股票为只做多的残差选股研究，没有真实融券做空。',
        '- 正常场景下一交易日开盘成交；原佣金 10bps、最低 5 元，另含日期适用的印花税、过户费及真实分红税。成本压力为费用整体 2 倍；延迟压力为 T+2。成交受前序 ADV20 的 1% 上限、停牌、涨跌停、最小数量及现金约束。',
        '- 每个候选含候选、匹配控制、反向控制、候选/控制费用压力、候选/控制延迟压力七个原生角色，以及三个真实 Base 情景。合计 38 个独立账户、50 个角色引用；Base/情景/重复均不增加 N。每个账户保留九张原生表及源数据审计。',
        '- 五个候选均为主板 50 股、单股目标 2%，同一行业最多 7 个名额；历史 Base 原目标覆盖所有原板块。因此可比较实际账户表现，但不能把表现差异独立解释为纯信息增益。',
        '- 财务特征只在两个实际年报都披露后下一交易日使用，按最新财年且限制账龄，缺失不填零。输入为历史保留版本，不等同于完整历史修订序列。', '',
        'Base 的 50 个选股名额没有被偷偷削减：500 只目标股票中实际曾持有 480 只，最高同时 48 只；其余订单因最小数量/现金等规则不能强行成交，平均现金占比 18.0936%。正常 Base 共 1601 笔实际成交。旧版连续权重收益不是这次真实现金账户的净值等价证据。', '',
        '## 收益、风险与复盘结论', '',
        '| 策略 | 年化收益 | 相对 Base 年化差 | 年化波动 | 最大回撤 | Sharpe | 结论 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | --- |',
        f"| EMN42-B1 真实研究 Base | {base['annual_return']:.4%} | — | {base['annual_volatility']:.4%} | {base['max_drawdown']:.4%} | {base['sharpe']:.4f} | 保留研究对照 |",
    ]
    for detail in details:
        metric=detail['primary']['candidate']; item=detail['item_id']
        lines.append(f"| [{item} {detail['name']}](candidates/{item}/review-corrected.md) | {metric['annual_return']:.4%} | {100*detail['primary']['annual_return_gap']:.4f} 个百分点 | {metric['annual_volatility']:.4%} | {metric['max_drawdown']:.4%} | {metric['sharpe']:.4f} | 不替代 |")
    lines += ['',
        'Base 累计收益 83.2631%。五个候选的年化收益均低于 Base，最大回撤都更深，费用翻倍及 T+2 后仍跑输 Base。五个候选的实际行业最高权重为 16.15%—18.53%，价格漂移后均超过 15% 的资格限制；前两项另有匹配 beta 差超过 0.1。经营增量利润兑现、前期研发的利润兑现部分胜过匹配/反向控制，也不能因此忽略真实 Base。', '',
        '每份逐候选经济复盘均包含：假设和历史父项、实际收益来源和拖累、年度表现、持仓与现金、真实成本、压力情景、匹配与反向控制、行业/beta/市值/容量、统计证据和保留 Base 决定。五者是不同经济假设的明确变体，不宣称五个新母机制。', '',
        '对真实 Base 使用预先冻结的 20 日区块、2000 次 bootstrap、五候选 Holm 调整后 p 值均为 1。**这是统计显著性未通过；没有执行统计功效计算。** 已知历史窗口、保留财报版本、未执行旧 EMN52 全部家族/前瞻确认协议均限制正式替代资格。本次冻结的 E53 通用经济约束与描述性验证不重新认证旧 EMN52 完整资格，也不放宽其原停止/重开条件。', '',
        '## 保留的失败与测试', '',
        '首次手写请求遗漏更新后的完整账户身份，被执行入口拒绝且未生成账户。第二次完整 Base 和另一进程代表账户因无序集合累加产生约 1e-10 元数量级的浮点及行序差异，严格逐表验证失败。原失败事件、四个实际工程验证账户（失败配对两个、修复配对两个）和修复前代码全部保留；修复只对显式新数量模型按证券代码排序，随后两进程九表精确相等、NAS 归档及回读全部通过。工程 Base 账户不计入五候选。', '',
        '经济复盘初版误把“不显著”称为“功效未通过”；保留原文件并新增 `review-corrected.md` 与对应 JSON，中心绑定已追加更正。未改账户、指标、门槛或决定。', '',
        '针对性测试 `test_round6_emn_units.py` 与 `test_accounting.py` 共 12 项通过，涵盖科创数量边界、真实成交/独立审计、主板兼容和旧模式冻结；真实代表另覆盖跨进程完整表及归档尾链。', '',
        '## 归档与 Round7 建议', '',
        '原始快照、恢复证据、失败及修复前代码、正式 38 个账户、冻结计划、原版和更正复盘、执行代码分别做内容哈希归档。`reports/round6-emn/receipts/archive.json` 记录每个 NAS bundle 和 D 盘异目录逐 SHA 回读；`receipts/closeout.json`、`receipts/final-state.json` 记录最终 MySQL 状态与结案。最终时钟单独归档，缺失分段计时保持未知。', '',
        '建议 Round7 只补有证据的缺口：', '',
        '1. **执行兼容与未来资格分开。** 新的板块数量/确定性模型已完成，后续正式资格仍要冻结完整门槛、财报版本适用边界及确实未暴露的确认来源；不能将此次已暴露样本重新标为样本外。',
        '2. **行业约束落到成交后的持仓。** 目标 14% 不保证漂移后不超过 15%。如果继续研究，可预先设计一次可审计的漂移处理/再平衡方向，作为新经济方案完整回测，不能给旧失败补扣仓位改写结果。',
        '3. **历史覆盖诚实保留。** 本轮精确检索 79 份外部原件，其中 77 份可读；EMN10/11 两份机制原件仍缺失，继续按具体 SHA 寻回。查不到时只允许明确标记变体/未知，不能宣称新颖性。',
        '不需要新建研究框架、另造账本、为了补报告重跑已有效账户，也无需为五个失败候选追加调参。研究数量和复盘流程本轮已经达标，经济替代结果依然为零。', '',
    ]
    (report/'README.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    ledger,body,task_root=task_paths(); store=ledger.store
    report=ROOT/'reports'/body['run_id']; wrapper=ROOT/'reports/round6-emn'; receipts=wrapper/'receipts'; receipts.mkdir(parents=True,exist_ok=True)
    archive_path=receipts/'archive.json'
    if body['status'] != 'active':
        raise RuntimeError('Existing completed task must be read back, not rebuilt by this archive script')
    progress=session.task_progress(ledger)
    if not progress['ready'] or (progress['N'],progress['M'],progress['R']) != (5,5,5):
        raise RuntimeError('EMN delivery is incomplete')
    report_summary(body,report)
    (wrapper/'README.md').write_text('# Round6 EMN 验收入口\n\n正式报告及逐候选复盘见 [本轮研究报告](../'+body['run_id']+'/README.md)。\n\n交付 5/5 个不同候选、经济复盘 5/5（100%），0 个合格替代，无生产变更。\n\n归档及逐 SHA 回读见 [archive.json](receipts/archive.json)；最终结案见 [closeout.json](receipts/closeout.json) 与 [final-state.json](receipts/final-state.json)。原样输入保留在 D 盘共享快照根，worktree 退休由父任务核验后执行。\n',encoding='utf-8')
    if not archive_path.exists():
        preserved_failure()
        tests=subprocess.run([str(Path('D:/git/quant-research/.venv/Scripts/python.exe')),'-m','pytest','tests/test_round6_emn_units.py','tests/test_accounting.py','-q'],cwd=ROOT,capture_output=True)
        write_json(SETUP/'test-receipt.json',{'argv':tests.args,'exit_code':tests.returncode,'stdout':tests.stdout.decode('utf-8'),'stderr':tests.stderr.decode('utf-8'),'observed_at_utc':datetime.now(timezone.utc).isoformat()})
        if tests.returncode: raise RuntimeError('targeted tests failed')
        write_json(SETUP/'official-unit-rule-sources.json',{'period':'2024-03-26..2026-04-21','sources':[
            'https://edu.sse.com.cn/tib/qa/c/4761956.shtml',
            'https://www.sse.com.cn/lawandrules/sselawsrules2025/repeal/rules/c/10785118/files/f6fc4a1d4c1f469183a013c4dc36a535.pdf'],
            'admitted_rule':'STAR minimum 200 shares, thereafter one-share steps; sell entire remaining balance below 200; conservative market-order ceiling 50000; mainboard/ChiNext/ETF 100-share buy lots',
            'retrieval_note':'Official sources read during development; source references retained. No promise of latest rules beyond the research interval.'})
        timer=ResearchTiming(SETUP/'timing.jsonl',run_id='round6-emn',lane=body['lane'])
        if not any(e['event']=='task_finished' for e in timer._task_events()): timer.finish_task()
        code=ROOT/'artifacts/research-sessions/round6-emn-code'; code.mkdir(exist_ok=True)
        for directory in ('src','tools/research/round6-emn'):
            shutil.copytree(ROOT/directory,code/directory,ignore=shutil.ignore_patterns('__pycache__'),dirs_exist_ok=True)
        for name in ('AGENTS.md','.agents/skills/continuous-lane-research/SKILL.md','docs/README.md','docs/research-efficiency-usage.md','docs/research-efficiency-round6-requirements.md','tests/test_round6_emn_units.py','tests/test_accounting.py','pyproject.toml'):
            destination=code/name;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,destination)
        write_json(code/'code-state.json',{'git_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip(),'frozen_provider_sha256':file_hash(Path(__file__).with_name('provider.py')),'note':'New research scripts are frozen by byte hash; archived source includes the exact account dependencies. The final git commit adds these same bytes.'})
        bundles={};verified={}
        for label,root in [('source',Path('D:/bt_shared_data/quant_research/round6-emn-snapshots-v1')),('setup',SETUP),('code',code),('task-precloseout',task_root),('report',report)]:
            bundles[label]=store.freeze_tree(root);verified[label]=readback(store,bundles[label],label)
            print(json.dumps({'archived':label,**verified[label]},ensure_ascii=False),flush=True)
        archived={'run_id':body['run_id'],'status':'archived_and_read_back','bundles':bundles,'readback':verified,'N':5,'M':5,'R':5,'formal_replacements':0,
            'observed_at_utc':datetime.now(timezone.utc).isoformat(),'timing_note':'Task-precloseout timer is an immutable intermediate snapshot; final authoritative clock is separately staged by the standard closeout. Setup before the explicit clock and unspanned time remain unknown.'}
        revision=store.put('operational_review','round6-emn/archive',archived)
        if store.get('operational_review','round6-emn/archive') != (archived,revision): raise RuntimeError('archive MySQL readback differs')
        archived.update(mysql_kind='operational_review',mysql_key='round6-emn/archive',mysql_revision=revision,mysql_readback_passed=True)
        write_json(archive_path,archived)
    archived=read_json(archive_path)
    receipt=session.close_session(ledger,evidence_refs=[session.reference(report/'economic-summary-corrected.json'),session.reference(archive_path),session.reference(SETUP/'four-stage-readiness.json'),session.reference(SETUP/'test-receipt.json')],
        conclusion='EMN54 completed five distinct candidates, all seven native roles plus three true historical Base scenarios each, N=5/M=5/R=5. All five underperformed the restored EMN42 research Base, so zero replacements and no production changes. Full scientific promotion remains unqualified; historical exposure and source limits retained.',
        report_dirs=['reports/round6-emn'],log_paths=[str(SETUP/'timing.jsonl')])
    write_json(receipts/'closeout.json',receipt)
    final,_,_=session.load_session(ledger); p=session.task_progress(ledger); handoff=ledger.handoff(compact=True)
    closeout_ref=final['closeout_ref']
    if file_hash(store.resolve(closeout_ref['sha256'])) != closeout_ref['sha256']: raise RuntimeError('final closeout object mismatch')
    final_state={'task_status':final['status'],'run_id':body['run_id'],'N':p['N'],'M':p['M'],'R':p['R'],'ready':p['ready'],'closeout_ref':closeout_ref,'handoff':handoff,'final_closeout_readback':True,'receipt_publication_revision':receipt['publication_revision']}
    write_json(receipts/'final-state.json',final_state)
    bundle=store.freeze_tree(wrapper);readback_result=readback(store,bundle,'final-receipts')
    publication={'bundle':bundle,'readback':readback_result,'final_state':final_state}
    revision=store.put('operational_review','round6-emn/final-receipts',publication)
    if store.get('operational_review','round6-emn/final-receipts') != (publication,revision):raise RuntimeError('final supplemental readback differs')
    print(json.dumps({'completed':True,'N':p['N'],'M':p['M'],'R':p['R'],'closeout':closeout_ref,'final_receipts_bundle':bundle,'final_receipts_mysql_revision':revision},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
