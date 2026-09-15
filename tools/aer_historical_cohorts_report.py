"""Read and independently reconcile the completed fixed historical batch."""
from pathlib import Path
from datetime import datetime,timezone
from collections import defaultdict
import time,json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.core.evaluation import metrics
from closeout import account_pnl

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'artifacts/aer-historical-cohorts-recovery-v1'
OUT=ROOT/'artifacts/aer-historical-cohorts-report-v1'

def main():
    started=time.perf_counter(); completion=read_json(RUN/'run-completion.json')
    assert not completion['errors'] and completion['records']==len(completion['complete_items'])*3*3*2
    assert len(completion['complete_items'])+len(completion['data_blocks'])==17
    protocol=read_json(ROOT/'artifacts/aer-historical-cohorts-recovery-preparation-v1/protocol.json')
    records=read_json(RUN/'accounts.json'); specs={s['item']:s for s in protocol['specs'] if s['item'] in completion['complete_items']}
    OUT.mkdir(exist_ok=True); assert not (OUT/'comparison.json').exists()
    store=RunStore(RUN/'run'); frames={}; quality=[]; accounts={}; attribution={}
    for r in records:
        ref=r['account']; aid=ref['account_id']; accounts[(r['item'],r['cohort'],r['scenario'],r['role'])]=aid
        if aid in frames: continue
        tables,manifest=store.load_account(aid,ref['identity'],required=True)
        assert file_hash(RUN/'run/accounts'/aid/'manifest.json')==ref['manifest_sha256']
        d=tables['daily_equity'].copy().set_index('trade_date')
        assert d.index.is_unique and d.index.is_monotonic_increasing
        pnl=account_pnl(tables); byday=pnl.groupby('trade_date').pnl_contribution_cny.sum().reindex(d.index,fill_value=0.)
        change=d.nav_cny.diff(); change.iloc[0]=d.nav_cny.iloc[0]-50000
        closure=float((byday-change).abs().max()); assert closure<1e-6
        assert np.isclose((1+d.daily_return).prod(),d.nav_cny.iloc[-1]/50000,atol=1e-12)
        assert ref['identity']['initial_cash']==50000 and ref['audit']['status']=='passed'
        frames[aid]=d
        quality.append({'account_id':aid,'sessions':len(d),'pnl_closure_max_cny':closure,'manifest_sha256':ref['manifest_sha256']})
        attribution[aid]={'asset_pnl_cny':pnl.groupby('ts_code').pnl_contribution_cny.sum().to_dict(),
            'fees_cny':float(d.commission_cny.sum()),'filled_orders':int(tables['order_ledger'].filled_shares.ne(0).sum()),
            'mean_cash_weight':float(d.cash_weight.mean()),
            'mean_asset_weight':(tables['holding_ledger'].groupby('ts_code').weight.sum()/len(d)).to_dict()}
    rows=[]; prefix=[]; base_groups=defaultdict(list)
    for item,spec in specs.items():
        for account_cohort in ['full','fresh_2024','fresh_2025']:
            for scenario in ['normal','cost','delay']:
                cand_id=accounts[(item,account_cohort,scenario,'information')]; base_id=accounts[(item,account_cohort,scenario,'deployed')]
                c=frames[cand_id]; b=frames[base_id]; assert c.index.equals(b.index)
                assert c.cost_bps.equals(b.cost_bps)
                windows={account_cohort:(c.index.min(),c.index.max())}
                if account_cohort=='full':
                    end=c.index.max()
                    windows.update({'slice_2024_to_end':(pd.Timestamp('2024-01-01'),end),'slice_2025_to_end':(pd.Timestamp('2025-01-01'),end),
                        'recent_12m':(end-pd.DateOffset(years=1)+pd.Timedelta(days=1),end),
                        'recent_24m':(end-pd.DateOffset(years=2)+pd.Timedelta(days=1),end)})
                    for year in range(2021,2027): windows[f'year_{year}']=(pd.Timestamp(f'{year}-01-01'),pd.Timestamp(f'{year}-12-31'))
                    if 'information:'+scenario in spec['old_development_metrics']:
                        dev=c.loc[:'2023-12-29']; orig=spec['old_development_metrics']['information:'+scenario]
                        actual=metrics(dev.daily_return)
                        delta={k:abs(actual[k]-v) for k,v in orig.items()}
                        assert max(delta.values())<1e-10,(item,delta)
                        prefix.append({'item':item,'scenario':scenario,'maximum_metric_difference':max(delta.values())})
                for label,(start,end) in windows.items():
                    a=c.loc[start:end]; base=b.loc[start:end]; assert len(a)>1 and a.index.equals(base.index)
                    am=metrics(a.daily_return); bm=metrics(base.daily_return)
                    gross=a.loc[:,'nav_cny']; before_c=50000 if a.index[0]==c.index[0] else float(c.nav_cny.loc[:a.index[0]].iloc[-2])
                    before_b=50000 if a.index[0]==b.index[0] else float(b.nav_cny.loc[:a.index[0]].iloc[-2])
                    annual_gap=am['annual_return']-bm['annual_return']; sharpe_gap=am['sharpe']-bm['sharpe']
                    vol_gap=am['annual_volatility']-bm['annual_volatility']; dd_gap=abs(am['max_drawdown'])-abs(bm['max_drawdown'])
                    rows.append({'item':item,'name':spec['name'],'cohort':label,'scenario':scenario,
                        'account_kind':'fresh_cash' if label.startswith('fresh') or label=='full' else 'continuous_slice',
                        'start':str(a.index.min().date()),'end':str(a.index.max().date()),
                        'candidate_account_id':cand_id,'base_account_id':base_id,'candidate_start_nav':before_c,'base_start_nav':before_b,
                        'candidate':am,'base':bm,'annual_gap':annual_gap,'sharpe_gap':sharpe_gap,
                        'volatility_gap':vol_gap,'drawdown_magnitude_gap':dd_gap,
                        'four_numeric_conditions':bool(annual_gap>=.01 and sharpe_gap>=.1 and vol_gap<=1e-12 and dd_gap<=1e-12),
                        'candidate_mean_cash':float(a.cash_weight.mean()),'base_mean_cash':float(base.cash_weight.mean()),
                        'candidate_fees_cny':float(a.commission_cny.sum()),'base_fees_cny':float(base.commission_cny.sum()),
                        'candidate_net_pnl_cny':float(a.nav_cny.iloc[-1]-before_c),'base_net_pnl_cny':float(base.nav_cny.iloc[-1]-before_b)})
                    base_groups[(label,scenario)].append(base.daily_return)
    base_parity=[]
    for (cohort,scenario),series in base_groups.items():
        first=series[0]; maximum=max(float((v-first).abs().max()) for v in series)
        base_parity.append({'cohort':cohort,'scenario':scenario,'maximum_daily_return_difference':maximum,'economic_daily_equal':maximum<1e-12})
    write_json(OUT/'comparison.json',{'generated_at':datetime.now(timezone.utc).isoformat(),'rows':rows,
        'account_quality':quality,'development_prefix_parity':prefix,'base_cross_parent_parity':base_parity,
        'qualification':False,'no_retuning':True,'data_blocks':completion['data_blocks'],'seconds':time.perf_counter()-started})
    write_json(OUT/'attribution.json',attribution)
    flat=[]
    for r in rows:
        flat.append({**{k:v for k,v in r.items() if k not in ['candidate','base']},
                     **{'candidate_'+k:v for k,v in r['candidate'].items()},**{'base_'+k:v for k,v in r['base'].items()}})
    pd.DataFrame(flat).to_csv(OUT/'comparison.csv',index=False,encoding='utf-8-sig')
    lines=['# AER 17 个冻结机制的历史 cohort 比较','',
        '全部候选保留原公式与参数，使用各父试验冻结数据版本。所有账户初始本金为 5 万元。截止日 2026-07-16。',
        'full 是 2021-07-01 起账；fresh_2024/2025 是当年初独立现金起账并继承信号预热状态；其余为连续持仓切片。',
        'normal 为 5 bps、次日成交；cost 为 20 bps、次日成交；delay 为 5 bps、延迟一交易日。未运行成本与延迟叠加情景。',
        '描述性历史结果，不能称为独立样本外或部署资格。原开发期失败、来源时点和未来确认要求保留。',
        f'17 个机制中 {len(specs)} 个完成全部指定账户，{len(completion["data_blocks"])} 个存在真实行情缺口，不能报告完整收益。完成 {len(quality)} 个不同账户，{len(rows)} 行比较；{len(prefix)} 项原开发收益前缀复核通过。',
        '四项数值条件：年化收益差至少 1 个百分点、Sharpe 差至少 0.1，年化波动与最大回撤均不增加；不是正式晋级裁决。','']
    lines += ['数据阻塞：'+r['item']+' — '+r['error'] for r in completion['data_blocks']]
    lines.append('')
    for cohort in ['full','fresh_2024','fresh_2025','recent_12m','recent_24m','slice_2024_to_end','slice_2025_to_end']+[f'year_{y}' for y in range(2021,2027)]:
        data=sorted([r for r in rows if r['cohort']==cohort and r['scenario']=='normal'],key=lambda r:-r['annual_gap'])
        lines += [f'## {cohort}：{data[0]["start"]}—{data[0]["end"]}','',
            '| 策略 | 年化收益 | Base 年化 | 年化差 pp | 波动 | 最大回撤 | Sharpe | 四项数值 | 20bps 年化差 pp | 延迟年化差 pp |',
            '|---|---:|---:|---:|---:|---:|---:|---|---:|---:|']
        for r in data:
            a=r['candidate']; stresses={x['scenario']:x for x in rows if x['item']==r['item'] and x['cohort']==cohort}
            lines.append(f"| {r['item']} {r['name']} | {a['annual_return']:.2%} | {r['base']['annual_return']:.2%} | {100*r['annual_gap']:+.2f} | {a['annual_volatility']:.2%} | {a['max_drawdown']:.2%} | {a['sharpe']:.3f} | {'通过' if r['four_numeric_conditions'] else '未通过'} | {100*stresses['cost']['annual_gap']:+.2f} | {100*stresses['delay']['annual_gap']:+.2f} |")
        lines.append('')
    (OUT/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'accounts':len(quality),'comparisons':len(rows),'seconds':time.perf_counter()-started,
        'normal_four_condition_counts':{c:sum(r['four_numeric_conditions'] for r in rows if r['cohort']==c and r['scenario']=='normal') for c in sorted({r['cohort'] for r in rows})}},ensure_ascii=False),flush=True)

if __name__=='__main__': main()
