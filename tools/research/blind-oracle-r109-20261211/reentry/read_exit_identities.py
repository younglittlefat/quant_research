"""Post-result identity readback only; actual holdings never feed formation state."""
import json
import pandas as pd

from review_v1 import sources, books_for, read_source, FrozenReadback
from v1_accounts import (ServiceClient,daily_release,store_for,checked,load,REPORT,V1,
                         ACTIVE,archive,encoded)


def main():
    with ServiceClient(daily_release()) as client:
        store=store_for(client.settings)
        matrix=json.loads(checked(store,load(REPORT/'v1-complete-matrix-ref.json')))
        reader=FrozenReadback(lambda ref:ref['path']); cache={}
        src=sources(matrix,'D3')['normal']
        read_source(client,store,reader,src,dict(start='2018-01-02',end='2024-12-31',sessions=1699),cache)
        hold=books_for(reader,cache,src)['holding_ledger']; evidence={}
        for cid in ACTIVE:
            rows=load(V1/cid/'review.json')['restart_diagnostics']['normal']['episodes']
            identities=[]
            lines=[f'# {cid} 普通情景逐次恢复','',
                '身份来自事前形成状态；实际持仓/成交仅在事后核验，不回流信号。','',
                '|退出形成|旧领涨|D3实际退出前持仓|D3买回|候选买回|实买ETF|恢复类别|现金期D3净损益元|二次下跌|',
                '|---|---|---|---|---|---|---|---:|---|']
            for e in rows:
                actual=sorted(hold.loc[hold.trade_date.eq(pd.Timestamp(e['exit_formation'])) & hold.market_value_cny.gt(0),'ts_code'].unique().tolist())
                identities.append(dict(exit_formation=e['exit_formation'],declared=e['last_pre_exit_leader'],
                                       actual_at_exit_close=actual,matched=actual==[e['last_pre_exit_leader']]))
                lines.append('|'+'|'.join([e['exit_formation'],e['last_pre_exit_leader'],','.join(actual),
                    str(e['parent_first_buy']),str(e['candidate_first_buy']),str(e['candidate_actual_first_buy_symbol']),
                    str(e['candidate_restart_branch']),f"{e['parent_net_pnl_while_candidate_cash_cny']:.2f}",str(e['false_restart'])])+'|')
            (REPORT/'candidates'/cid/'episodes.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
            evidence[cid]=identities
        result=dict(schema='qr-r109-c2-exit-identity-readback-v1',
            all_pre_exit_identities_match=all(x['matched'] for rows in evidence.values() for x in rows),
            candidates=evidence,source=src,signal_dependency=False)
        ref=archive(store,V1/'exit-identity-readback.json',result)
        (REPORT/'exit-identity-readback-ref.json').write_bytes(encoded(ref))
        print(json.dumps({'ref':ref,'all_match':result['all_pre_exit_identities_match']}))


if __name__=='__main__':
    main()
