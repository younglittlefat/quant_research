"""Root read-only acceptance of completed R106 accounts; never submits a backtest."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.evaluator import verified_table
from quant_research_blind_oracle.ledger import Ledger
from quant_research_signal_runtime.dynamic_etf_round import account_results


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False,
        default=lambda x: x.item() if isinstance(x, np.generic) else str(x), allow_nan=False)+'\n', encoding='utf-8')


def archive(store, path):
    obj = store.stage_object(path)
    store.register_objects([obj])
    store.resolve_many([obj['sha256']], expected_sizes={obj['sha256']: obj['byte_size']})
    return dict(sha256=obj['sha256'], bytes=obj['byte_size'])


def render_review(result):
    """Render already verified account summaries; never recompute an account."""
    cid = result['campaign_id']
    if cid == 'r106d-aer17-trend-cash':
        return render_aer_review(result)
    output = Path('reports/blind-oracle-r106-20261211') / cid
    rows = sorted((r for r in result['trials'] if r['vault'] == 'V1'),
                  key=lambda r: r['accounts']['candidate:normal']['annual_return'], reverse=True)
    replays = {r['definition']: r for r in result['trials'] if r['vault'] == 'V2'}
    pct = lambda x: f'{100*x:.2f}%'
    def account(row, role='candidate', scenario='normal'):
        if role == 'base':
            role, = {name.split(':')[0] for name in row['accounts']
                     if name.split(':')[0] == 'base' or name.startswith('base-')}
        return row['accounts'][role+':'+scenario]
    best = account(rows[0])
    lines = [f'# {cid}：Root 阴性实账复盘', '',
        '18 个 V1 定义与 6 个精确 V2 重放均完成；V2 为 0/6 通过，无入围，不执行 V3。'
        '中央 open 状态保留为无入围档案，不强行解盲或追加预算。', '',
        f"Root 核验 {result['verified_runs']} 个原成功运行、{result['verified_accounts']} 条账户角色行、"
        f"{result['verified_tables']} 张账表引用，用时 {result['wall_seconds']:.2f}s。"
        '角色行包含复用 Base，不代表新计算数或独立策略数。', '',
        'V1/V2 为 2018–2024 已曝光历史窗口、互不相交的资产半池。账户从100,000元空仓起步；'
        '下表为实际扣费净CAGR（252交易日年化），不是相对Base的年化差。'
        '日期年化另保留于JSON。只读既有Rust engineering回执，未提交新账户。', '',
        '[原始审计引用](audit-ref.json) · [完整账户复核NAS引用](account-review-ref.json) · '
        f'[逐次提案原文](../{cid}-proposer-log.md)', '',
        f"最佳V1净年化 {pct(best['annual_return'])}、最大回撤 {pct(best['max_drawdown'])}，"
        f"双成本 {pct(account(rows[0], scenario='cost')['annual_return'])}、"
        f"延迟 {pct(account(rows[0], scenario='delay')['annual_return'])}；未达25%目标。", '',
        '| V1 trial | 净CAGR | Base CAGR | 最大回撤 | 双成本 CAGR | 延迟 CAGR | 邻居 CAGR | 实仓 / 现金 | V2 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---|']
    for row in rows:
        a = account(row)
        replay = replays.get(row['definition'])
        status = '未提交' if replay is None else 'fail / '+pct(account(replay)['annual_return'])
        values = [row['trial_id'][:8], pct(a['annual_return']), pct(account(row, 'base')['annual_return']),
                  pct(a['max_drawdown']), pct(account(row, scenario='cost')['annual_return']),
                  pct(account(row, scenario='delay')['annual_return']), pct(account(row, 'neighbor')['annual_return']),
                  f"{pct(a['exposure'])} / {pct(a['cash_fraction'])}", status]
        lines.append('| '+' | '.join(values)+' |')
    lines += ['', '## 全部候选经济复盘', '',
        '逐标的和逐年金额为账本P&L归因，不是独立重算账户。费用为服务账本cost口径，'
        '滑点另展示且可能已体现在成交价中，不能重复扣除。C2标记用于解释集中度。', '']
    for row in rows:
        a = account(row)
        cost, delay = (account(row, scenario=s)['annual_return'] for s in ('cost', 'delay'))
        replay = replays.get(row['definition'])
        assets = sorted(a['asset_pnl'].items(), key=lambda v: v[1])
        years = sorted(a['year_pnl'].items(), key=lambda v: v[1])
        fmt = lambda values: '；'.join(f'{key} {value:+,.2f}元' for key, value in values)
        stress = '双成本及延迟均保持正年化' if min(cost, delay) > 0 else '至少一项摩擦压力年化非正'
        v2 = '未使用V2预算复测，不能宣称通过。' if replay is None else (
            f"精确V2 {replay['trial_id']}：净年化{pct(account(replay)['annual_return'])}、"
            f"Sharpe {account(replay)['sharpe']:.4f}，threshold fail。")
        lines += [f"### {row['trial_id']}", '', row['spec']['hypothesis'], '',
            f"构建：`{json.dumps(row['spec']['construction'], ensure_ascii=False, sort_keys=True)}`。", '',
            f"净年化{pct(a['annual_return'])}，相对固定Base差{100*(a['annual_return']-account(row,'base')['annual_return']):+.2f}pp，"
            f"回撤{pct(a['max_drawdown'])}；实仓{pct(a['exposure'])}，现金{pct(a['cash_fraction'])}。"
            f"{stress}（双成本{pct(cost)}，延迟{pct(delay)}）。{v2}", '',
            f"成交{a['fills']}笔；账本费用{a['fees']:,.2f}元，滑点{a['slippage']:,.2f}元；"
            f"C2={a['C2']['status']}，C9={a['C9']['status']}。",
            f"标的贡献最高：{fmt(list(reversed(assets[-3:])))}；最低：{fmt(assets[:3])}。",
            f"年度贡献最高：{fmt(years[-1:])}；最低：{fmt(years[:1])}。", '',
            '实际公式：', '```python', row['spec']['signal_code'], '```', '']
    lines += ['## 六个V2真实账户', '',
        '| trial | 净CAGR | 回撤 | Sharpe | 实仓 | 双成本 | 延迟 |', '|---|---:|---:|---:|---:|---:|---:|']
    for row in replays.values():
        a = account(row)
        lines.append('| '+' | '.join([row['trial_id'], pct(a['annual_return']), pct(a['max_drawdown']),
            f"{a['sharpe']:.4f}", pct(a['exposure']), pct(account(row,scenario='cost')['annual_return']),
            pct(account(row,scenario='delay')['annual_return'])])+' |')
    base = account(rows[0], 'base')
    assert all(account(row, 'base') == base for row in rows)
    lines += ['', '## 范围与限制', '',
        f"批内V1 Base摘要完全一致；净年化{pct(base['annual_return'])}，实仓{pct(base['exposure'])}、"
        f"现金{pct(base['cash_fraction'])}。这是固定流动性账户，不能当作充分投资的指数。",
        '各批C5=558是本批534起点加24次查询，不是全lane累计总数。参数/门控变体不等于独立机制。',
        '`vol_ratio_5_20`是收益波动率比的横截面排名，`amount_ratio_5_20`是成交额比的横截面排名；'
        '均在[0,1]，不是原始比值，0.5也不能证明原时间序列比值等于1。',
        'C路未准入按PIT分类剔除货币/纯债ETF的池，仍用原全市场池。C路部分量能解释与实际字段不符；'
        'B路原日志保留两项早期解释及纠正。阴性只约束实际测试公式，不证明所有趋势或量能机制无效。',
        '门控开关可能不改变实际目标或汇总表现，不据此计作独立成功。全部历史保持已曝光，'
        '没有前瞻确认或实盘替代资格。', '']
    path = output/'README.md'
    write_text = '\n'.join(lines)
    path.write_text(write_text, encoding='utf-8')
    assert '\ufffd' not in write_text and '???' not in write_text
    store = store_for(json.loads((daily_release()/'installation.json').read_bytes()))
    refs = output/'review-archive-ref.json'
    previous = json.loads(refs.read_bytes()) if refs.exists() else None
    objects = [dict(file=path.name, **archive(store, path))]
    log = output.parent/f'{cid}-proposer-log.md'
    objects.append(dict(file=log.name, **archive(store, log)))
    write(refs, dict(current=objects, previous=previous,
        note='Human report regenerated as UTF-8 from unchanged account-review.json; prior A/C prose was damaged by shell encoding.'))


def render_aer_review(result):
    cid = result['campaign_id']
    output = Path('reports/blind-oracle-r106-20261211')/cid
    pct = lambda x: f'{100*x:.2f}%'
    get = lambda t, scenario='normal', role='candidate': t['accounts'][role+':'+scenario]
    rows = sorted((t for t in result['trials'] if t['vault']=='V1'), key=lambda t:-get(t)['annual_return'])
    replays = {t['definition']:t for t in result['trials'] if t['vault']=='V2'}
    lines = [f'# {cid}：Root 实账验收', '',
        '**本轮未达到净年化严格超过25%的目标。** 18个V1候选最佳净年化18.94%；'
        '6个精确V2重放均通过，3个正式入围者的6个V3检验均完成。', '',
        f"Root逐一verify/readback：{result['verified_runs']}运行、{result['verified_accounts']}账户角色行、"
        f"{result['verified_tables']}张账表引用（含复用Base），只读验收{result['wall_seconds']:.2f}s。"
        '复用现有ETF账本核对现金、应收、持仓估值、费用及P&L；所有窗口独立50,000元空仓起账。', '',
        '[原审计引用](audit-ref.json) · [全账户复核NAS引用](account-review-ref.json) · '
        '[最终窗口概要](summary.json) · [逐次原提案](../r106d-aer17-trend-cash-proposer-log.md)', '',
        '## 冻结锁定与窗口限制', '',
        '中央排序按超额CAGR带下沿、超额Sharpe、定义摘要、trial ID决胜。正式锁定顺序为'
        '`5829d20a / feca49e4 / 912e52fb`；Agent按延迟反馈给出的建议次序不是冻结排序。'
        '`d017c4dd`虽为真实V1收益最高者，未入围，未追加V3。', '',
        'AER17为固定命名池，asset_split=false；V2与V1使用同一池/窗口，'
        '是带噪门槛重放，不是独立半池验证。V1、早期、近期全部保持contaminated_retest。'
        'V3窗口各自空仓起账，禁止将三段净值连乘冒充跨12年连续账户。', '',
        '| 正式入围 | 窗口 | 净CAGR | Base CAGR | 最大回撤 | 实仓 | Holm p |',
        '|---|---|---:|---:|---:|---:|---:|']
    for tid in result['finalists']:
        family = [t for t in result['trials'] if t['trial_id']==tid or t['finalist']==tid]
        for t in sorted(family,key=lambda t:t['vault']):
            a,b=get(t),get(t,role='base')
            lines.append('| '+' | '.join([tid[:8],t['vault'],pct(a['annual_return']),pct(b['annual_return']),
                pct(a['max_drawdown']),pct(a['exposure']),'-' if t['p_holm'] is None else f"{t['p_holm']:.6g}"])+' |')
    lines += ['', 'V1为2018-01-02至2024-12-31；Early为2015-01-05至2017-12-29；Recent为2025-01-02至2026-12-07。'
        '早期净年化48%–54%并不满足冻结V1目标。近期三项Holm p均为1；'
        '`5829d20a`近期也未跑赢同窗Base。V3原合同仅计算普通账户，未观察V3双成本/延迟，不能借用V1压力值补格。', '',
        '## 全部18个V1候选', '',
        'CAGR按252交易日年化。手续费总额已包含最低佣金和滑点，不再次扣除。', '',
        '| V1 | 净CAGR | 最大回撤 | 双成本 | 延迟 | 邻居 | 实仓 / 现金 | V2 |',
        '|---|---:|---:|---:|---:|---:|---:|---|']
    for t in rows:
        a=get(t)
        replay=replays.get(t['definition'])
        lines.append('| '+' | '.join([t['trial_id'][:8],pct(a['annual_return']),pct(a['max_drawdown']),
            pct(get(t,'cost')['annual_return']),pct(get(t,'delay')['annual_return']),
            pct(get(t,role='neighbor')['annual_return']),f"{pct(a['exposure'])} / {pct(a['cash_fraction'])}",
            '未提交' if replay is None else 'pass / '+pct(get(replay)['annual_return'])])+' |')
    for t in rows:
        a=get(t)
        assets=sorted(a['asset_pnl'].items(),key=lambda x:x[1])
        years=sorted(a['year_pnl'].items(),key=lambda x:x[1])
        fmt=lambda values:'；'.join(f'{name} {value:+,.2f}元' for name,value in values)
        lines += ['', f"### {t['trial_id']}", '', t['spec']['hypothesis'], '',
            f"构建：`{json.dumps(t['spec']['construction'],ensure_ascii=False,sort_keys=True)}`。", '',
            f"普通净年化{pct(a['annual_return'])}，回撤{pct(a['max_drawdown'])}；"
            f"双成本{pct(get(t,'cost')['annual_return'])}、延迟{pct(get(t,'delay')['annual_return'])}。"
            f"实仓{pct(a['exposure'])}、现金{pct(a['cash_fraction'])}；"
            f"成交{a['fills']}笔，费用含滑点{a['fees']:,.2f}元，C2={a['C2']['status']}，C9={a['C9']['status']}。",
            f"标的贡献最高：{fmt(list(reversed(assets[-3:])))}；最低：{fmt(assets[:3])}。",
            f"年度贡献最高：{fmt(years[-1:])}；最低：{fmt(years[:1])}。", '',
            '```python',t['spec']['signal_code'],'```']
    lines += ['', '## 经济解释和结论边界', '',
        '同一衰减退出公式，positive_score版本`912e52fb`净年化18.84%，off对照`5745634a`为16.95%；'
        '该匹配比较表明本次门控有增益，但仍不足25%。波动目标由0.5提高到1的`feca49e4`仅比它高约0.007pp，'
        '平均实仓约92.5%对92.3%；两者为参数变体，不能算两个独立机制。', '',
        '简单有符号分数`d017c4dd`为18.94%；相同构建改5日步长的`575f95e1`降至-0.84%。'
        '该结果支持保留较低交易频率作对照，不支持盲目提高换手。带宽度门槛的正式入围者为17.29%，'
        '附加规则在本轮未带来稳定收益提升。', '',
        '近期衰减退出两变体的最大正贡献均为510880.SH约12,990元，超过其各自约11,914/11,929元净增值，'
        '其他标的合计抵消部分收益。早期盈利分散在513500.SH、512010.SH、159915.SZ等载体；'
        '不能只用早期高收益宣传普适能力。完整逐标的/年度金额及C2保留NAS。', '',
        '本批C5从565经24次查询到589，再加6次V3至595（沿原查询下界，不是独立机制数）。'
        '初始两波共10项INVALID_SUBMISSION未获trial ID、未消耗槽位，原拒绝载荷保留日志；'
        '后续同时纠正函数格式与prediction枚举，不能将拒绝原因只归咎于其中一个字段。', '',
        '固定AER17池不声称可重建全市场历史分类，源到达/修订时点及真实开盘深度仍有既有缺口。'
        '本批未做2020连续实盘点名比较，不具备替代资格。R106四路探索全部完成，目标未达成。', '']
    path=output/'README.md'
    path.write_text('\n'.join(lines),encoding='utf-8')
    store=store_for(json.loads((daily_release()/'installation.json').read_bytes()))
    write(output/'review-archive-ref.json',dict(file=path.name,**archive(store,path)))


def main(cid):
    assert cid in ('r106a-main-steady-cash', 'r106b-main-compression-cash', 'r106c-etf1878-momentum-cash', 'r106d-aer17-trend-cash')
    aer = cid == 'r106d-aer17-trend-cash'
    started = perf_counter()
    store = store_for(json.loads((daily_release()/'installation.json').read_bytes()))
    audit = Ledger(store).audit(cid)
    trials = audit['trials']
    assert audit['campaign']['counts'] == dict(V1=18, V2=6, V3=6 if aer else 0)
    if aer:
        assert audit['campaign']['phase'] == 'unsealed'
        assert len(audit['campaign']['finalists']) == 3
    assert all(t['status'] == 'done' for t in trials)
    v1 = [t for t in trials if t['vault'] == 'V1']
    v2 = [t for t in trials if t['vault'] == 'V2']
    assert len(v1) == len({t['definition'] for t in v1}) == 18
    assert len(v2) == len({t['definition'] for t in v2}) == 6
    assert {t['definition'] for t in v2} <= {t['definition'] for t in v1}
    assert all(t['feedback'] == {'threshold': 'pass' if aer else 'fail'} for t in v2)
    scratch = Path('D:/quant-engineering/blind-oracle/r106-audit')/cid
    output = Path('reports/blind-oracle-r106-20261211')/cid
    raw = scratch/'audit-export.json'
    write(raw, audit)
    audit_ref = archive(store, raw)
    write(output/'audit-ref.json', dict(campaign_id=cid, **audit_ref,
        counts=audit['campaign']['counts'], distinct_v1=18, distinct_v2=6,
        matching_replays=True, v2_passes=6 if aer else 0))
    rows = []
    with ServiceClient() as client:
        for t in sorted(trials, key=lambda t: (t['vault'], t['id'])):
            run, digest = t['receipt'].split('/')
            job = client.status(run)
            receipt = client.verify(run, job['trial_id'], job['definition_sha256'], tables=True)
            assert receipt['artifact']['sha256'] == digest and receipt['formation_authenticated'] is True
            assert receipt['scope'] == 'engineering'
            assert receipt['verified_accounts'] == len(receipt['accounts'])
            if aer:
                from ops.blind_oracle.r105d_nomination_review import LEDGERS, read_book
                from quant_research.core.lookahead_diagnostics import c2_concentration
                starts = {'V1':'2018-01-02','V2':'2018-01-02','V3-Early':'2015-01-05','V3-Recent':'2025-01-02'}
                accounts = {}
                for account in receipt['accounts']:
                    book = {name: verified_table(account, name) for name in LEDGERS}
                    daily, gross, pnl, summary = read_book(book, start=starts[t['vault']])
                    summary.update(exposure=float(gross.mean()), last_nav=summary['final_nav_cny'], fees=summary['fees_cny'],
                        fills=summary['filled_orders'], cash_fraction=float((daily.cash_cny/daily.nav_cny).mean()),
                        receivable_fraction=float((daily.receivable_cny/daily.nav_cny).mean()),
                        calendar_cagr=float((daily.nav_cny.iloc[-1]/50000.)**(365.25/(daily.index[-1]-daily.index[0]).days)-1),
                        asset_pnl=pnl.groupby('ts_code').pnl_contribution_cny.sum().to_dict(),
                        year_pnl=pnl.groupby(pnl.trade_date.dt.year).pnl_contribution_cny.sum().to_dict(),
                        C2=c2_concentration(pnl_table=pnl))
                    accounts[account['role']+':'+account['scenario']] = summary
            else:
                books = account_results(receipt, table_reader=verified_table)
                accounts = {role+':'+scenario: summary for (role, scenario), (summary, daily) in books.items()}
                for account in receipt['accounts']:
                    summary = accounts[account['role']+':'+account['scenario']]
                    names = {x['name'] for x in account['tables']}
                    book = verified_table(account, 'accounting' if 'accounting.parquet' in names else 'daily_account')
                    summary['cash_fraction'] = float((book.cash_after/book.reported_nav).mean())
                    summary['receivable_fraction'] = float((book.receivables/book.reported_nav).mean())
            rows.append(dict(trial_id=t['id'], definition=t['definition'], vault=t['vault'],
                spec=t['spec'], finalist=t.get('finalist'), view=t.get('view'),
                p_holm=audit['campaign'].get('holm',{}).get(t['id']), run_id=run, artifact=receipt['artifact'],
                build_sha256=receipt['build_sha256'], definition_sha256=job['definition_sha256'],
                verified_accounts=receipt['verified_accounts'], verified_tables=sum(len(a['tables']) for a in receipt['accounts']),
                accounts=accounts))
            print(cid, t['vault'], t['id'][:8], 'verified', flush=True)
    result = dict(campaign_id=cid, audit_ref=audit_ref, source_code='24668990f',
        scope='engineering verified existing books; no new computation or prospective confirmation',
        verified_runs=len(rows), verified_accounts=sum(r['verified_accounts'] for r in rows),
        verified_tables=sum(r['verified_tables'] for r in rows),
        wall_seconds=perf_counter()-started, finalists=audit['campaign'].get('finalists',[]), trials=rows)
    path = scratch/'account-review.json'
    write(path, result)
    write(output/'account-review-ref.json', archive(store, path))
    show = sorted([r for r in rows if r['vault']=='V1'], key=lambda r:r['accounts']['candidate:normal']['annual_return'], reverse=True)
    print(json.dumps(dict(campaign_id=cid, runs=len(rows), accounts=result['verified_accounts'], tables=result['verified_tables'],
        top=[dict(trial=x['trial_id'], cagr=x['accounts']['candidate:normal']['annual_return'],
            drawdown=x['accounts']['candidate:normal']['max_drawdown'], exposure=x['accounts']['candidate:normal']['exposure']) for x in show[:3]],
        v2_cagr=[r['accounts']['candidate:normal']['annual_return'] for r in rows if r['vault']=='V2']), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campaign')
    parser.add_argument('--report-only', action='store_true', help='Read the already verified summary from NAS')
    args = parser.parse_args()
    if args.report_only:
        ref = json.loads((Path('reports/blind-oracle-r106-20261211')/args.campaign/'account-review-ref.json').read_bytes())
        store = store_for(json.loads((daily_release()/'installation.json').read_bytes()))
        path = store.resolve_many([ref['sha256']], expected_sizes={ref['sha256']: ref['bytes']})[ref['sha256']]
        render_review(json.loads(Path(path).read_bytes()))
    else:
        main(args.campaign)
