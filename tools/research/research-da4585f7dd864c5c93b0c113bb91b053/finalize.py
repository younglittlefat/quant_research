"""Existing central closeout and durable native-account readback for this round."""
import json
import shutil
import sys
from study import *
from quant_research.adapters.storage import file_hash
from review import LABELS

def summarize():
    rows=[read_json(REPORT/'candidates'/r['item_id']/'economic-details.json') for r in CANDIDATES]
    progress=session.task_progress(ledger());assert progress['N']==progress['M']==progress['R']==5 and progress['ready']
    write_json(REPORT/'acceptance-progress.json',progress)
    write_json(REPORT/'metrics-index.json',rows)
    def pct(v):return f'{v*100:.4f}%'
    b=rows[0]['primary']['control']
    lines=['# Round8 FSTA 独立实机研究验收','',
      f'任务 `{RUN}`。完成5个不同机制候选的完整同 cohort 比较，N/M/R=5/5/5、经济复盘100%；正式资格由原FSTA bridge逐项计算，均未获替代或部署资格。研究Base为 `fsta_nonbank_equal_weight_control_v1`，只是研究比较对象，未将其升级为已部署或champion。','',
      'Cohort：2017-01-03—2026-06-09，2288个交易日、113个月度formation、1亿元空仓起账。历史非银PIT成员；形成日前一交易日数据，T+1复权开盘执行，原连续份额/一次性订单模型，无提款。窗口已暴露，旧15项与Round5五项均保留，不构成新独立样本。','',
      '每项保留14原生角色：候选、研究Base等同的控制、反向、随机、金融整体、银行，20bps/T+1主路径、5/10/50bps和20bps/T+2；另显式绑定5个真实Base场景。Base与控制身份完全相同时复用同账户，角色及压力路径不计入候选数。','',
      f"真实Base：年化收益{pct(b['annual_return'])}、年化波动{pct(b['annual_volatility'])}、最大回撤{pct(b['max_drawdown'])}、Sharpe{b['sharpe']:.4f}。以下为候选普通情景，差值均候选减Base；回撤为负数。",'',
      '| 候选与名称 | 年化收益 | 收益差 | 年化波动 | 最大回撤 | 费用/与Base差（元） | 实际复盘结论 |',
      '|---|---:|---:|---:|---:|---:|---|']
    for r in rows:
        p=r['primary'];c=p['candidate'];ac=r['candidate_account'];bc=r['base_account']
        fails='；'.join(LABELS[k] for k,v in r['qualification']['native_gates'].items() if not v)
        lines.append(f"| [{r['item_id']} {r['name']}](candidates/{r['item_id']}/review.md) | {pct(c['annual_return'])} | {100*p['annual_return_gap']:+.4f}pp | {pct(c['annual_volatility'])} | {pct(c['max_drawdown'])} | {ac['total_cost_cny']:,.2f} / {ac['total_cost_cny']-bc['total_cost_cny']:+,.2f} | {r['decision']} 失败经济项：{fails} |")
    lines+=['','## 流程验收','',
      '实际 ledger.preflight 首次拒绝旧Round5公共运行时，随后使用原revise机制更新当前公共版本并continue；原经济mandate SHA d008db144acfcf6a6b975f37fdc094872c0fa8f5f94ab60fffd4f5873324c683 保持，历史用量/失败/曝光/确认均未重置。preflight-after先于第一个候选回测；当前代表七步另外完成，不把两项验证混用。','',
      '五项公式先于目标和候选收益冻结；可行性卡的effective_events明确为真实候选对Base月度目标L1变化>1e-8的干预数，各113次，来源覆盖另列，未将它冒充成交次数、独立样本或统计功效。全部候选属于公开说明的经济变体，差异是测量维度/条件/方向，不以参数、控制或重跑凑数。','',
      '首项完成后立即逐表经济复盘，再继续第二项及其余候选，时序见receipts/first-review-order.json。解释核对了63日局部峰值、126日低于峰值比例、滞后一会话与子行业内归一；直接机制移除父策略是实际Base，历史亲缘项只是定义引用。成本是20bps成交额综合研究成本，原账表没有佣金与税款拆分；未把差值单独写成因果。','',
      '资格实际使用 tools/research/round5-onboarding/fsta_qualification.py::assess_native。原经济门、ADV容量、反向/随机、固定分段与近两年规则保留。原15项多重性家族不自动变成本次五项确认家族，未来独立样本未满足；bootstrap单侧p只作描述。','',
      '所有参与资产按终值−净买入−交易成本逐一分解并与账户总盈亏对平；仅统计本策略实际参与资产，收益较差时不把未持有零元说成最好正贡献。','',
      '长期参考矩阵对此lane不适用，开轮没有额外矩阵要求；旧候选/代表账户不计新研究数量。生产、资金和部署均未变更。','',
      '归档使用既有NAS/MySQL及公共closeout批量证据接口。实际账户包异目录回读见 receipts/account-readback.json；代码/冻结输入/历史原件/预检与报告保全见 receipts/support-archive.json；最终结案连接次数、唯一SHA数与真实耗时见 receipts/closeout.json。计时开始前的接手阅读缺口保持未知。','']
    (REPORT/'README.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({'N':progress['N'],'M':progress['M'],'R':progress['R']}))

def archive():
    l=ledger();s=l.store
    with session.session_scope(l) as timer,timer.stage('archive_readback'):
        campaign=s.freeze_tree(CAMPAIGN)
        dest=Path('D:/bt_shared_data/quant_research/round8-fsta-readback')/('campaign-'+campaign['sha256'][:16])
        if not dest.exists():s.restore_tree(campaign['sha256'],dest)
        members=read_json(s.resolve(campaign['sha256']))['files'];assert all(file_hash(dest/k)==v['sha256'] for k,v in members.items())
        seen={};roles=[]
        for r in CANDIDATES:
            result=read_json(dest/LANE/'items'/r['item_id']/'result.json')
            for role,v in {**result['accounts'],**result['base_accounts']}.items():
                if v['account_id'] not in seen:
                    books,manifest=RunStore(dest/'_accounts').load_account(v['account_id'],v['identity'],required=True)
                    assert len(books['daily_equity'])==2288 and manifest['audit']['status']=='passed'
                    seen[v['account_id']]={'tables':len(books),'sessions':len(books['daily_equity'])}
                roles.append({'candidate':r['item_id'],'role':role,'account_id':v['account_id']})
        write_json(REPORT/'receipts/account-readback.json',{'bundle':campaign,'readback_directory':str(dest),'verified_files':len(members),'unique_accounts':len(seen),'role_paths':len(roles),'accounts':seen,'roles':roles})
        target=ART/'support-payload';assert not target.exists()
        paths=list((ROOT/'tools/research'/RUN).glob('*.py'))+list(REPORT.rglob('*'))
        paths += [p for p in (ART/'history').rglob('*') if p.is_file()]
        paths += [ART/n for n in ['designs.json','feasibility.json','source-audit.json','mandate.json','preflight-before.json','preflight-after.json','runtime-revision.json']]
        paths += [ROOT/'AGENTS.md',ROOT/'.agents/skills/continuous-lane-research/SKILL.md']
        mappings=[]
        for p in paths:
            if not p.is_file():continue
            rel=p.relative_to(ROOT);d=target/rel;d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,d)
            mappings.append({'original_path':str(p),'member':rel.as_posix(),'sha256':file_hash(p)})
        write_json(target/'path-map.json',mappings)
        bundle=s.freeze_tree(target);supportdest=dest.parent/('support-'+bundle['sha256'][:16]);s.restore_tree(bundle['sha256'],supportdest)
        mf=read_json(s.resolve(bundle['sha256']))['files'];assert all(file_hash(supportdest/k)==v['sha256'] for k,v in mf.items())
        write_json(REPORT/'receipts/support-archive.json',{'bundle':bundle,'readback_directory':str(supportdest),'verified_files':len(mf),'storage_measurements':dict(s.measurements)})
        print(json.dumps({'campaign_bundle':campaign,'support_bundle':bundle,'unique_accounts':len(seen),'roles':len(roles)}))

def close():
    l=ledger();l.preflight();refs=[ref(p) for p in REPORT.rglob('*') if p.is_file()]
    refs += [ref(p) for p in (ROOT/'tools/research'/RUN).glob('*.py')]
    refs += [ref(ART/n) for n in ['designs.json','feasibility.json','source-audit.json','preflight-before.json','preflight-after.json','runtime-revision.json']]
    receipt=session.close_session(l,conclusion='Completed five distinct FSTA mechanism-variant candidates on the same1e8CNY/2288-session historical cohort, full native14-role and5actualBase bindings, economic review5/5. Original economic/negative-control/capacity/prospective criteria applied; no eligible replacement, retain researchBase; no production changes.',evidence_refs=refs)
    write_json(REPORT/'receipts/closeout.json',receipt)
    print(json.dumps({k:receipt.get(k) for k in ['run_id','task_status','publication_revision','evidence_archive','storage_measurements']},ensure_ascii=False))

if __name__=='__main__':globals()[sys.argv[1]]()
