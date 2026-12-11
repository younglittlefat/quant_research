"""Read completed native books, seal both diagnostics and final delivery, never replay."""
import argparse
import json
import shutil
from common import *
from study_v3 import CANDIDATES
from quant_research.core.evaluation import holm
CAMPAIGN=OUT/'campaign_repair1'
READBACK=Path('D:/bt_shared_data/quant_research/emn56-readback')

def account_events(root):
    rows=[]
    for path in root.rglob('events-*.jsonl'):
        for line in path.read_text(encoding='utf8').splitlines():
            r=json.loads(line)
            if r.get('phase')=='account_result':rows.append(r)
    return {'new':sum(r.get('new_accounts',0) for r in rows),'reused':sum(r.get('reused_accounts',0) for r in rows),
            'unique_ids':len({r['account_id'] for r in rows}),'by_origin':{o:sum(r.get('cache_origin')==o for r in rows) for o in sorted({r.get('cache_origin','unknown') for r in rows})},'event_count':len(rows)}

def summarize():
    l=ledger()
    with session.session_scope(l) as timer,timer.stage('final_economic_synthesis'):
        rows=[read_json(REPORT/'candidates'/r['item_id']/'economic-details.json') for r in CANDIDATES]
        for row,p in zip(rows,holm([r['base_inference']['one_sided_p'] for r in rows])):row['family_holm_p']=float(p)
        progress=session.task_progress(l)
        assert (progress['N'],progress['M'],progress['R'])==(5,5,5) and progress['ready']
        refs=[]
        for row in rows:
            result=read_json(CAMPAIGN/LANE/'items'/row['item_id']/'result.json')
            refs.extend({**result['accounts'],**result['base_accounts']}.values())
        counts={'initial_complete_role_references':len(refs),'initial_role_new':sum(not r['reused'] for r in refs),'initial_role_reused':sum(r['reused'] for r in refs),'unique_comparison_ids':len({r['account_id'] for r in refs}),
                'all_campaign_account_events':account_events(CAMPAIGN),'representative_before_fix':account_events(OUT/'representative'),'representative_after_fix':account_events(OUT/'representative-repair1'),
                'scope':'Role first execution/reuse is distinct from native checkpoint verification events. Representative accounts do not count as hypotheses.'}
        freeze(REPORT/'economic-summary.json',rows);freeze(REPORT/'acceptance-progress.json',progress);freeze(REPORT/'receipts/account-counts.json',counts)
        first=read_json(CAMPAIGN/LANE/'items'/CANDIDATES[0]['item_id']/'result.json')['base_accounts']['base:candidate']
        bt,_=RunStore(CAMPAIGN/'_accounts').load_account(first['account_id'],first['identity'],required=True)
        ft=bt['frozen_targets'];hp=bt['positions'][bt['positions'].position_after.gt(0)]
        hc=hp.groupby('trade_date').ts_code.nunique().reindex(bt['daily_equity'].trade_date,fill_value=0)
        base_audit={'target_rows':len(ft),'formations':int(ft.formation_date.nunique()),'target_names_per_formation':sorted(int(v) for v in ft.groupby('formation_date').ts_code.nunique().unique()),'cumulative_distinct_target_stocks':int(ft.ts_code.nunique()),'actual_mean_held_names_all_501_sessions':float(hc.mean()),'actual_max_held_names':int(hc.max()),'actual_min_held_names':int(hc.min())}
        assert base_audit['target_rows']==1250 and base_audit['target_names_per_formation']==[50] and base_audit['cumulative_distinct_target_stocks']==500
        freeze(REPORT/'receipts/base-target-holding-audit.json',base_audit)
        base_metric=rows[0]['primary']['control'];bc=rows[0]['costs']['base']
        lines=['# 股票研究第56轮','',f'任务 `{RUN}` 已完成5个不同经济候选及全部实际回测经济复盘，N/M/R=5/5/5，复盘率100%。正式替代0；真实研究Base继续保留。所有收益结论仅属于冻结 study_v3.py 的实际定义。','',
            '2024-03-26—2026-04-21共501会话，首形成2024-03-25，共25形成。每账户100万元独立空仓，真实研究Base为EMN42-B1原1250目标行（25×50）、全期累计500只不同全板块股票；不是同日持有500只，也不是部署策略。候选及必要控制为主板50名额、2%单股目标、每行业最多7股的只做多残差选股，没有真实卖空。股票池和现金暴露的差异限制因果归因。','',
            '候选、匹配控制、真实Base各有普通、双交易费及T+2情景；反向与直接父/去机制控制仅普通情景。共55角色引用、'+str(counts['unique_comparison_ids'])+'个不同账户身份，九张原生账表逐账户核验。原始开盘T+1、整手、停牌/涨跌停、ADV20 1%、每笔10bps佣金最低5元、印花/过户及FIFO股息补税保留。双费翻倍交易费，不直接倍增股息税。','',
            '| 策略 | 年化收益 | 对Base年化差 | 年化波动 | 最大回撤幅度 | 对必要父年化差 | 实际最高行业 |','|---|---:|---:|---:|---:|---:|---:|',
            f"| EMN42-B1真实Base | {base_metric['annual_return']:.4%} | — | {base_metric['annual_volatility']:.4%} | {abs(base_metric['max_drawdown']):.4%} | — | — |"]
        for r in rows:
            c=r['primary']['candidate'];rid=r['item_id']
            lines.append(f"| [{rid} {r['name']}](candidates/{rid}/review.md) | {c['annual_return']:.4%} | {100*r['primary']['annual_return_gap']:+.4f}pp | {c['annual_volatility']:.4%} | {abs(c['max_drawdown']):.4%} | {100*r['parent_comparison']['annual_return_gap']:+.4f}pp | {r['exposure']['max_industry']:.4%} |")
        lines += ['',f"原Base的目标名额每次50个，全期累计500只；实际持仓以501会话为分母，平均{base_audit['actual_mean_held_names_all_501_sessions']:.2f}只，最少{base_audit['actual_min_held_names']}只、最多{base_audit['actual_max_held_names']}只。目标行数、累计股票数与实际持仓数分别核验，见receipts/base-target-holding-audit.json。"]
        lines+=['','## 经济判断与证据范围','']
        for r in rows:
            risk_note=f" 对父年化波动差{100*r['parent_comparison']['volatility_increment']:+.4f}pp、回撤幅度差{100*r['parent_comparison']['drawdown_increment']:+.4f}pp。"
            if r['parent_comparison']['annual_return_gap']<0 and r['parent_comparison']['volatility_increment']<0 and r['parent_comparison']['drawdown_increment']<0:risk_note+='这是降低风险而牺牲收益的局部取舍，不能概括为毫无配置价值，也不能称收益增益。'
            lines.append(f"- **{r['item_id']}**：{r['reasoning']}{risk_note} 当前判断{r['history_judgment_change']}本实现；匹配/反向年化差分别为{100*r['matched_control']['annual_return_gap']:+.4f}/{100*r['reverse']['annual_return_gap']:+.4f}pp，双费/T+2相对真实Base为{100*r['scenarios']['candidate_cost']['annual_return_gap']:+.4f}/{100*r['scenarios']['candidate_delay']['annual_return_gap']:+.4f}pp。{r['decision']}")
        lines+=['','原2已有改进、2独立探索、1灵活选题保留。五项均是有精确历史依据的 variant；最终相关检索仍有结果截断，79/79已选历史文档完成核验不能证明全历史穷尽，见receipts/final-history-check.json。独立探索指选题来源，不宣称五个新母机制。现金扣投资不能直接视为FCFE；盈利/现金条件和日内承接条件同时改变池与残差，不能视为纯信号增量；路径指标是原价格链，不等于含分红现金或含税总回报；客户融资桥未测供应商融资或真实收款速度。旧精确公式的关闭裁决不自动撤销。','',
            '每项原账均解释持仓、现金、费用、坏年份和净贡献。持仓pnl_contribution_cny已经包含权益、交易费与已实现分红税，全部11角色与期末净利润对账，不再重复扣费。贡献榜只在实际持有资产中比较，净差最不负不称改善。Base平均现金约18.09%，候选与父/匹配的现金、股票池与行业漂移差异均保留；目标每行业14%不等于实际15%门通过。','',
            '全部8个非Base角色已用同一公共prepare_check和inspect_participation对实际冻结目标/收据/账户/延迟核验；原生identity是否内嵌implementation逐角色记录。Base按原七步与原生审计保留例外，没有补造implementation声明。新规则T+1期与全cohort同为501会话，T+2期从次一会话起；中央v2摘要分别保存原账分母，绝不声称新起账或样本外。','',
            '财务输入先按最大公告日后下一交易日可用、财政期年龄0—550天、缺值/非有限与正分母规则掩码，再对所有候选和控制排序。财报为保留版本，旧窗已曝光，不能证明首次发布PIT。03/04来源数已改为实际消耗的去重公司×交易日观测，分别1,228,180/969,220；这些不是独立事件或功效。20会话块/2000次bootstrap、五项Bonferroni与最终Holm仅是显著性，独立功效未计算，未重新认证EMN52全套科学门。',
            '','## 收益前错误、更正与执行顺序','',
            '详见[收益前更正原件](preexecution-corrections.md)。分类unknown被入口拒绝发生在计划前；真实3/25信号被公共账户起点规则拒绝发生在旧计划冻结后、workload前；全部无经济账户。父修复公共日历边界及有证据的零执行源码修正，统一五lane同经济runtime，本lane显式preflight、新七步代表与20方向implementation检查后，在零账户状态关联旧新campaign。旧失败计划、源码与错误摘要未改写。','',
            '私有旧实现行业至少14股造成04一个形成日仅49名额。v3对全部五项统一改为保留至少2股行业，每行业最多min(7,floor(n/2))，仍50名额/2%/每行业<=7。17个能生成完整旧目标的方向全部改变，旧04三个方向保留失败；新股票池和行业残差不能说完全相同组合。原五Experiment、非代码经济政策、Base/资金/cohort/费用/门槛严格保持，原控制方向未换。完整20方向目标检查及8项不同私有测试通过。','',
            '01完成全部11角色后立即完成中央v2复盘并确认其他workload为空，见receipts/first-review-order.json；后续逐项完成再进入下一项。首项净归因与实际机制核对后沿用报告格式，没有报告性重算。历史wrapper SHA误用、容量校验tuple/list序列化不一致两个辅助失败亦保留，均未产生经济账户。','',
            f"初次完整55角色中new/reused={counts['initial_role_new']}/{counts['initial_role_reused']}；不同经济账户身份{counts['unique_comparison_ids']}。实际全部campaign account_result事件为{counts['all_campaign_account_events']}，包括逐项恢复时的verified_checkpoint核验，不能把核验增加的reuse当新回测。修正前代表{counts['representative_before_fix']}，修正后代表{counts['representative_after_fix']}；代表不计N/M/R。",'',
            '## 验证、归档与结束条件','',
            '私有代码控制字符扫描、py_compile及8项不同定向测试通过；重复执行不增加测试数。公共修复77项由父任务执行，本lane未重复计入私有测试。原来源、冻结脚本、旧失败、新方案、所有账户与报告经NAS保存；支持包异目录逐SHA及不同账户原生9表读取见receipts/support-archive.json。','',
            '中央closeout会再核验5/5/5、全部参考要求ready、无lease/pending及全部证据；回执见receipts/closeout.json，最终时钟/中央状态/报告异目录回读见receipts/final-verification.json。计时阶段区分实际记录与未观测缺口；等待公共修复的阶段也包含只读诊断，不把全部阶段时间叫空闲。未记录的初始设置/沟通时间保持未知。','',
            '本轮没有生产信号、实盘交易或调度变更。后续仅在另获新窗口授权并预注册同定义与必要父控制后复验，不能用既有失败窗口继续调参数取得独立资格。临时目录与worktree交父任务保全验收后迁移，本执行者不自行删除。','']
        p=REPORT/'README.md';assert not p.exists();p.write_text('\n'.join(lines),encoding='utf8')
        return rows

def archive():
    l=ledger();p=REPORT/'receipts/support-archive.json'
    if p.exists():return read_json(p)
    with session.session_scope(l) as timer,timer.stage('support_archive_and_native_readback'):
        code=OUT/'source-code';assert not code.exists()
        shutil.copytree(Path(__file__).parent,code/'tools',ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(ROOT/'src/quant_research',code/'quant_research',ignore=shutil.ignore_patterns('__pycache__'))
        bundle=l.store.freeze_tree(OUT);dest=READBACK/('support-'+bundle['sha256'][:16]);assert not dest.exists()
        l.store.restore_tree(bundle['sha256'],dest);manifest=read_json(l.store.resolve(bundle['sha256']))
        for name,row in manifest['files'].items():assert file_hash(dest/name)==row['sha256'],name
        cache=RunStore(dest/'campaign_repair1/_accounts');ids=set();roles=0
        for row in read_json(REPORT/'economic-summary.json'):
            result=read_json(dest/'campaign_repair1'/LANE/'items'/row['item_id']/'result.json')
            for ref in {**result['accounts'],**result['base_accounts']}.values():
                roles+=1
                if ref['account_id'] in ids:continue
                tables,_=cache.load_account(ref['account_id'],ref['identity'],required=True);assert len(tables)==9;ids.add(ref['account_id'])
        reps=[]
        for folder in ['representative','representative-repair1']:
            receipt=read_json(dest/folder/'representative.json')
            for row in receipt['account_refs']:
                root=dest/Path(row['root']).relative_to(OUT)
                tables,_=RunStore(root).load_account(row['account_id'],row['identity'],required=True);assert len(tables)==9
                reps.append({'root':str(root),'account_id':row['account_id'],'tables':len(tables)})
        receipt={'run_id':RUN,'bundle':bundle,'readback_path':str(dest),'verified_files':len(manifest['files']),'verified_native_accounts':len(ids),'role_references':roles,'representative_accounts':reps,'readback_passed':True,'storage_measurements':dict(l.store.measurements),'status':'precloseout_support_snapshot; final clock archived by public closeout'}
        rev=l.store.put('operational_review',RUN+'/support-archive',receipt);assert l.store.get('operational_review',RUN+'/support-archive')==(receipt,rev)
        receipt['mysql_revision']=rev;freeze(p,receipt);print({'support_files':len(manifest['files']),'unique_native_accounts':len(ids),'support_sha256':bundle['sha256']})
        return receipt

def close():
    l=ledger();body,_,_=session.load_session(l)
    if body['status']=='completed':print(body['closeout_ref']);return
    if not (REPORT/'economic-summary.json').exists():summarize()
    archive()
    with session.session_scope(l):freeze(REPORT/'receipts/final-preflight.json',l.preflight())
    refs=[session.reference(REPORT/p) for p in ['economic-summary.json','receipts/account-counts.json','receipts/support-archive.json','receipts/first-review-order.json','receipts/campaign-repair.json','receipts/implementation-target-v3.json','receipts/final-preflight.json','receipts/validation.json','receipts/base-target-holding-audit.json','receipts/final-history-check.json']]
    refs += [session.reference(p) for p in Path(__file__).parent.glob('*.py')]
    receipt=session.close_session(l,conclusion='EMN56: five fixed v3 economic candidates complete, N/M/R=5/5/5, all 55 role references reviewed. Preserve real EMN42-B1; no qualified replacement or deployment. Zero-account failures, all-pool capacity correction, source-unit correction, true preceding-session signal and public/private frozen repairs explicitly disclosed. Eight non-Base roles per candidate validated with original public implementation checks.',evidence_refs=refs)
    freeze(REPORT/'receipts/closeout.json',receipt)
    body,_,_=session.load_session(l);progress=session.task_progress(l);handoff=l.handoff(compact=True);state=l.status()['state']
    assert body['status']=='completed' and progress['ready'] and (progress['N'],progress['M'],progress['R'])==(5,5,5)
    assert not state['lease'] and not any(t['status'] in ('planned','running','retryable') for t in state['trials'].values())
    close_path=l.store.resolve(body['closeout_ref']['sha256']);assert file_hash(close_path)==body['closeout_ref']['sha256']
    final=read_json(close_path);clock=final['final_clock'];assert file_hash(l.store.resolve(clock['sha256']))==clock['sha256']
    report_bundle=l.store.freeze_tree(REPORT);dest=READBACK/('report-'+report_bundle['sha256'][:16]);assert not dest.exists();l.store.restore_tree(report_bundle['sha256'],dest)
    manifest=read_json(l.store.resolve(report_bundle['sha256']))
    for name,row in manifest['files'].items():assert file_hash(dest/name)==row['sha256'],name
    verified={'run_id':RUN,'round_number':56,'status':body['status'],'N':progress['N'],'M':progress['M'],'R':progress['R'],'ready':progress['ready'],'reference_matrix_ready':progress['reference_matrix_ready'],'reference_matrix':progress['reference_matrix'],'lease':state['lease'],'pending':[],'handoff':handoff,'closeout_ref':body['closeout_ref'],'final_clock':clock,'final_timing':final['final_timing'],'closeout_readback_passed':True,'final_clock_readback_passed':True,'report_bundle':report_bundle,'report_readback_path':str(dest),'verified_report_files':len(manifest['files']),'report_readback_passed':True}
    rev=l.store.put('operational_review',RUN+'/final-verification',verified);assert l.store.get('operational_review',RUN+'/final-verification')==(verified,rev)
    verified['mysql_revision']=rev;path=REPORT/'receipts/final-verification.json';freeze(path,verified)
    obj=l.store.stage_object(path);l.store.register_objects([obj]);assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
    freeze(OUT/'final-verification-object.json',obj)
    print({'completed':True,'closeout_ref':body['closeout_ref'],'final_receipt_ref':session.reference(path),'final_timing':final['final_timing'],'report_bundle':report_bundle})

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['summarize','archive','close']);globals()[parser.parse_args().action]()