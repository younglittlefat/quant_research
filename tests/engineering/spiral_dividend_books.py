"""Signed cash, tax, holdings, targets and multiple-testing evidence for the dividend spiral."""
from scipy.sparse import csr_matrix, vstack
from spiral_full_reaudit import (DividendBatch, archive_root, compare, daily, diag, lineage_edge, metrics,
                                 np, pd, read, write, sha256)
from spiral_trend_books import dsr

SLUGS = 'a-r1 b-r1 c-r1 d f g h i j k l m m-r3 n n-r3 o p-r3 q r t u v x y z'.split()
PROMOTED = {'d/control_DSD01','p-r3/control_DSP02','t/control_DST05'}
# Frozen controls for stock selection. Named-bank eligibility still reads the bank label.
# These legs do not branch on the new cross-industry split; their exact labels are disclosed separately.
NAMED = set('DSD01 DSD02 DSF01 DSF02 DSF03 DSF05 DSH01 DSH03 DSH04 DSK01 DSK02 DSK05 DSL01 DSL02 DSL03 DSL05'.split())
NAMED.update('DS'+b+f'{i:02d}' for b in 'JO' for i in range(1,6))
BANK_FILTER = {'DSG01','DSG02','DSK03','DSL04'}
SEASONAL = {'DSH01','DSH03','DSH04'}


def weights(batch,role):
    f = batch.formation[batch.formation.role.eq(role)]
    return f.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.).sort_index()


def paired_weights(a,b,index):
    dates = a.index.union(b.index).sort_values()
    a,b = (f.reindex(dates,method='ffill').fillna(0.) for f in (a,b))
    offsets = index.searchsorted(dates,side='right')
    valid = offsets<len(index)
    a,b = a.loc[valid].copy(),b.loc[valid].copy()
    a.index = b.index = index[offsets[valid]]
    return a,b


def wealth(batch,role):
    equity = batch.table(role,'daily_equity').set_index('trade_date')
    p = batch.table(role,'positions')
    orders = batch.table(role,'orders')
    actions = batch.table(role,'corporate_actions')
    a = actions[actions.phase.eq('ex_entitlement')]
    paid = actions[actions.phase.isin(['pay_close','weekend_pay_open'])]
    def price(mask, selected):
        mv = p[mask].groupby('trade_date').market_value.sum().reindex(equity.index,fill_value=0.)
        fills = orders[selected]
        spent = (fills.fill_quantity*fills.raw_open_price).groupby(fills.trade_date).sum()
        return mv.diff().fillna(mv)-spent.reindex(mv.index,fill_value=0.)
    # Frozen A-share universe includes mainland stocks and exchange-listed domestic ETFs.
    etf = p.ts_code.str.startswith(('5','15','16'))
    etf_order = orders.ts_code.str.startswith(('5','15','16'))
    stock_price,etf_price = price(~etf,~etf_order),price(etf,etf_order)
    w = pd.DataFrame(dict(prior_wealth=equity.nav_cny.shift().fillna(1e6),ending_wealth=equity.nav_cny,
                          price_pnl=stock_price+etf_price))
    for col,values in [('fees',orders.groupby('trade_date').fee_cny.sum()+orders.groupby('trade_date').slippage_cny.sum()),
                       ('taxes',orders.groupby('trade_date').dividend_tax_cny.sum()),
                       ('direct_stock_dividend',a[~a.distribution_type.str.startswith('fund')].groupby('trade_date').cash.sum()),
                       ('etf_distribution',a[a.distribution_type.str.startswith('fund')].groupby('trade_date').cash.sum())]:
        w[col] = values.reindex(w.index,fill_value=0.)
    c9 = diag.c9_cashflow_conservation(w)
    c9.update(stock_price_pnl=float(stock_price.sum()),etf_price_pnl=float(etf_price.sum()),
              stock_price_pnl_after_slippage=float(stock_price.sum()-orders.loc[~etf_order,'slippage_cny'].sum()),
              etf_price_pnl_after_slippage=float(etf_price.sum()-orders.loc[etf_order,'slippage_cny'].sum()),
              commissions_and_fees=float(orders.fee_cny.sum()),slippage=float(orders.slippage_cny.sum()),
              gross_cash_paid=float(paid.cash.sum()),etf_ex_date_payout_strategy=role in SEASONAL or role in ('DSV03','DSZ04'),
              etf_cash_with_negative_price_pnl=bool(w.etf_distribution.sum()>0 and etf_price.sum()<0))
    return diag.c2_concentration(pnl_table=p),c9


def adjudications(batch):
    # R1 fixed the Yanzhou payout. R3 corrected three explicitly documented issuer events.
    from quant_research_backtest_service import dividend_search as ds
    events=[('600188.SH','2022-07-14',True)]
    for code,date in [('600938.SH','2022-07-15'),('002352.SZ','2024-11-07'),('601985.SH','2024-12-02')]:
        events.append((code,date,batch.execution['input_zip_sha256']==ds.CORRECTED_LEADER_MARKET[0]))
    held={}
    for role,scenario in batch.accounts:
        if scenario!='normal':
            continue
        pos=batch.table(role,'positions')
        held[role]=set(zip(pos.loc[pos.position_before.gt(0),'trade_date'],pos.loc[pos.position_before.gt(0),'ts_code']))
    affected={code:[role for role,data in held.items() if (pd.Timestamp(date),code) in data] for code,date,_ in events}
    unresolved=[code for code,_,corrected in events if not corrected and affected[code]]
    decisions=[dict(adjudication_id=code,affected_instruments=[code],affected_dates=[date])
               for code,date,_ in events]
    books=[dict(role=role,held_instruments={date:[code] for code,date,_ in events if role in affected[code]},
                rerun_after_adjudication={code:corrected for code,_,corrected in events}) for role in held]
    symmetry=(dict(status='unverified') if unresolved else
              diag.c10_data_adjudication_symmetry(decisions,books))
    return dict(**symmetry,affected_roles=affected,
                uncorrected_held_events=unresolved,roles_checked=len(held),
                scope='ordinary continuous books, four documented ex-date corrections')


def analyze_batch(b,slug,history):
    rows = {}
    candidate_roles = list(b.results)
    compare_role = (b.delivery.get('active_reference') or {}).get('batch_role','base')
    c10=adjudications(b)
    evidence=archive_root()/'quant_research/tests/spiral-full-reaudit-20261208'
    splits=read(evidence/'taxonomy'/(slug+'.json'))
    bank_file=evidence/'bank-label'/(slug+'.json')
    bank_probe=read(bank_file) if bank_file.is_file() else {}
    new_nodes={}
    def fingerprint(w):
        w=w.loc[:,w.ne(0).any()].sort_index(axis=1)
        return sha256(w.to_json(date_unit='ns',double_precision=15).encode()).hexdigest()
    for role in candidate_roles:
        signed,entry = b.results[role]
        direct = 'control_'+role
        before = weights(b,role)
        named = sorted(set(before.columns[before.gt(0).any()]).intersection({'510880.SH'}))
        if role in NAMED:
            from quant_research_signals.dividend_sectors import NAMED_BANKS
            named.extend(sorted(set(before.columns).intersection(NAMED_BANKS)))
        w=before
        ref=weights(b,direct)
        dates=w.index.union(ref.index).sort_values()
        c6=lineage_edge(w.reindex(dates,method='ffill').fillna(0.),ref.reindex(dates,method='ffill').fillna(0.),
                        history.get(fingerprint(ref),{}),direct)
        new_nodes.setdefault(fingerprint(w),dict(role=role,patch_depth=c6['patch_depth']))
        before = before[before.index < pd.Timestamp('2021-07-30')]
        # A defined slot in a backfilled cross-sector ranking consumes that taxonomy
        # even when the realized allocation happens to end with a bank or cash.
        if role in NAMED:
            status = 'named_banks_no_cross_sector_selection'
        elif role in BANK_FILTER:
            status = 'backfilled_bank_membership_filter'
        else:
            status = 'contaminated_sw2021_taxonomy'
        row = dict(batch=slug,role=role,receipt=b.provenance(),item=entry['item_id'],
                   result_ref=entry['result_ref'],freeze_ref=b.execution['freeze_ref'],
                   taxonomy_route=status,hard_lookahead_status='contaminated_sw2021_taxonomy',
                   hard_lookahead_contaminated=True,U3_split_probe=splits[role],U3_bank_label_probe=bank_probe.get(role),
                   U6=dict(method='frozen named carrier / six-bank contract; funded codes',codes=named,
                           hardcoded_identifier=bool(named)),historical_gate=signed.get('research_gate') or signed['result'],
                   prepublication_formation_months=int(before.index.to_period('M').nunique()),opening_clock='legacy_v1',
                   annual_accounts={a['cohort']:{'status':a['status'],'metrics':a.get('metrics')} for a in
                       b.manifest['evaluation']['accounts'] if a['role']==role and a['scenario']=='normal' and a['cohort']!='continuous'})
        rows[role]=row
        score=b.scores[role,'normal']
        if score['status']!='verified':
            row.update(account_status=score['status'],reason=score.get('reason'),
                       flags={f'C{i}':{'status':'unverified'} for i in range(1,11)},
                       comparisons={},qualified=False)
            row['flags'].update(C6=c6,C10=c10)
            continue
        r = daily(b.table(role,'daily_equity'))
        m = score['metrics']
        np.testing.assert_allclose(metrics(r)['total_return'],m['total_return'],atol=1e-11,rtol=0)
        orders = b.table(role,'orders')
        early = orders[orders.formation.lt(pd.Timestamp('2021-07-30')) & orders.fill_quantity.ne(0)]
        row.update(prepublication_fills=len(early),named_split_stock_fills=int(early.ts_code.isin(['600188.SH','601857.SH']).sum()),
                   account_status='verified',metrics=m)
        c2,c9=wealth(b,role)
        flags = dict(C2=c2,C7=diag.c7_prospective_shrinkage([]),C9=c9,C10=c10,C6=c6)
        if b.scores[direct,'normal']['status']=='verified':
            d = daily(b.table(direct,'daily_equity'))
            a,c = paired_weights(weights(b,role),weights(b,direct),r.index)
            c1=diag.c1_trigger_census(r,d,candidate_weights=a,baseline_weights=c)
            c1.pop('events')
            flags.update(C1=c1,C4=diag.c4_placebo_comparison(m,{direct:b.scores[direct,'normal']['metrics']}),
                         C8={**diag.c8_equal_exposure_derisk(d,r,m['funding_exposure'],
                             b.scores[direct,'normal']['metrics']['funding_exposure']), 'comparator':direct})
            diff=a.subtract(c,fill_value=0).abs().gt(1e-12)
            flags['C6'].update(direct_changed_instruments=int(diff.any().sum()),direct_changed_formations=int(diff.any(axis=1).sum()),
                               direct_formation_count=len(diff))
        row['flags']=flags
        row['comparisons']={}
        for base in dict.fromkeys(['base',compare_role]):
            if b.scores[base,'normal']['status']!='verified':
                continue
            checks={}
            for k,s in [('cost_2x','high_cost'),('delay_1d','delayed')]:
                checks[k]={label:b.scores[rr,s].get('metrics',{}) for label,rr in [('candidate',role),('control',base)]}
            row['comparisons'][base]=compare(r,daily(b.table(base,'daily_equity')),flags,checks,b.manifest)
        for peer in dict.fromkeys([direct,compare_role]):
            if b.scores[peer,'normal']['status']!='verified':
                continue
            _,other=wealth(b,peer)
            cash_gap=m['etf_gross']-b.scores[peer,'normal']['metrics']['etf_gross']
            price_gap=c9['etf_price_pnl_after_slippage']-other['etf_price_pnl_after_slippage']
            c9.setdefault('relative_etf',{})[peer]=dict(cash_gap=cash_gap,price_gap_after_slippage=price_gap,
                cash_increase_offset_by_price=cash_gap>.01 and price_gap+cash_gap<=0.)
        row['historical_reference_role']=compare_role
        row['qualified']=False  # The frozen comparisons use research benchmarks; there is no authenticated deployed pair.
    history.update(new_nodes)
    return rows


def clusters_on_calendar(weights_by_key):
    # Same complete-link U16 correlation as the dense implementation. Normalize
    # the sparse flattened vectors with their full length, including zero cells.
    dates = pd.DatetimeIndex(sorted(set().union(*(f.index for f in weights_by_key.values()))))
    codes = sorted(set().union(*(f.columns for f in weights_by_key.values())))
    names = sorted(weights_by_key,key=lambda k:(k in PROMOTED,k))
    vectors = []
    for name in names:
        f=weights_by_key[name].reindex(dates,method='ffill').fillna(0.).reindex(columns=codes,fill_value=0.)
        vectors.append(csr_matrix(f.to_numpy().ravel()))
    matrix = vstack(vectors)
    dot = (matrix@matrix.T).toarray()
    sums = np.asarray(matrix.sum(axis=1)).ravel()
    cov = dot - np.outer(sums,sums)/matrix.shape[1]
    std = np.sqrt(np.maximum(0,np.diag(cov)))
    corr = cov/np.where(np.outer(std,std)>0,np.outer(std,std),1)
    groups={}
    for i,name in enumerate(names):
        group = None if name in PROMOTED else next((k for k,ids in groups.items() if all(
            corr[i,j]>.98 or (vectors[i]!=vectors[j]).nnz==0 for j in ids)),None)
        groups.setdefault(name if group is None else group,[]).append(i)
    return {k:[names[i] for i in members] for k,members in groups.items()}


def run():
    rows,versions,frames,returns,history = {},{}, {},{},{}
    for slug in SLUGS:
        b = DividendBatch(slug)
        for role,scenario in b.accounts:
            if scenario!='normal':
                continue
            key=slug+'/'+role
            frames[key]=weights(b,role)
            if b.scores[role,scenario]['status']=='verified':
                returns[key]=daily(b.table(role,'daily_equity'))
        if slug not in ('m','n'):
            rows.update(analyze_batch(b,slug,history))
        versions[slug]=b.provenance()
        print(slug,len(rows),flush=True)
    groups = clusters_on_calendar(frames)
    representatives=[next((k for k in members if k in returns and returns[k].std()>1e-15),None) for members in groups.values()]
    panel=pd.DataFrame({k:returns[k] for k in representatives if k})
    selected = next(k for k,members in groups.items() if 'z/DSZ04' in members)
    observed = next(k for k in groups[selected] if k in panel)
    c5=diag.c5_multiple_testing(panel,observed,effective_n=len(groups))
    cutoff=c5['expected_max_sharpe']
    c5.update(clusters=groups,representatives=[k for k in representatives if k],promoted=sorted(PROMOTED),
              dsr_target=observed,formal_candidates=len(rows),candidate_dsr=dsr(returns['z/DSZ04'],cutoff))
    for role,row in rows.items():
        key=row['batch']+'/'+role
        row['flags']['C5']={k:c5[k] for k in ('effective_n','pbo','spa_pvalue','expected_max_sharpe')}
        row['flags']['C5'].update(status='observed' if key in returns else 'unverified',
                                  dsr=dsr(returns[key],cutoff) if key in returns else None)
        for peer,result in row['comparisons'].items():
            # Re-evaluate after the full lane-wide search denominator is available.
            from quant_research.core.live_selection import nomination_decision_v2
            a,c=returns[key],returns[row['batch']+'/'+peer]
            summary=diag.summarize_c1_to_c10({**row['flags'],'C3':result['C3']},start='2020-01-02',
                                              end='2026-11-30',sessions=len(a))
            v=nomination_decision_v2(metrics(a),metrics(c),diagnostics_2020=summary)
            v.pop('diagnostic_badges')
            result['nomination_v2']=v
    write(archive_root()/'quant_research/tests/spiral-full-reaudit-20261208/dividend.json',
          dict(rows=rows,C5=c5,versions=versions))


if __name__=='__main__':
    run()

