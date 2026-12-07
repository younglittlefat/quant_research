"""Non-bank research owns its hypotheses and comparisons; no legacy runtime I/O."""
import hashlib
import json
import numpy as np
import pandas as pd
from quant_research.core.admission import DecisionClock
from quant_research.core.experiment import EvidenceError
from quant_research.markets.weight_account import simulate_weight_target_portfolio,validate_one_shot_ledger,PreparedWeightMarket,ShareExchange,prepare_share_exchange_prices,LockedValuationRight,SegregatedCashRight,prepare_locked_valuation,audit_locked_valuation,locked_target_coverage
from quant_research.markets.weight_integrity import validate_target_weight_contract,validate_target_execution_coverage,validate_share_exchange_marks,validate_noncash_transfers
from .fsta_definitions import DESIGNS,LANE,POLICY,experiments


def wide(frame,field):
    data=frame.copy();data['trade_date']=pd.to_datetime(data.trade_date)
    if data.duplicated(['trade_date','ts_code']).any():
        raise EvidenceError('source','duplicate date/instrument input',field=field)
    return data.pivot(index='trade_date',columns='ts_code',values=field).sort_index().astype(float)


def membership_map(memberships,calendar,codes):
    result=pd.DataFrame('',index=calendar,columns=codes)
    cutoffs = DecisionClock().at(calendar) if 'known_at' in memberships else None
    for r in memberships[memberships.ts_code.isin(codes)].itertuples():
        if r.subindustry not in ['broker','insurer','other_financial','bank']:continue
        start=pd.Timestamp(str(r.in_date));end=pd.to_datetime(str(r.out_date),errors='coerce')
        mask=calendar>=start
        if pd.notna(end):mask &= calendar<=end
        if 'known_at' in memberships:
            if pd.isna(r.known_at):
                raise EvidenceError('timing','missing_known_at',instrument=r.ts_code)
            known = DecisionClock().publications([str(r.known_at)])[0]
            mask &= cutoffs >= known
        previous=result.loc[mask,r.ts_code]
        if ((previous!='')&(previous!=r.subindustry)).any():
            raise EvidenceError('source','ambiguous historical financial subindustry',instrument=r.ts_code,date=str(start))
        result.loc[mask,r.ts_code]=r.subindustry
    return result


def beta(returns,state,window=126):
    return returns.rolling(window,min_periods=63).cov(state).div(state.rolling(window,min_periods=63).var(),axis=0)


def annual_features(financial,dates,codes,calendar,balances=None):
    f=financial.copy()
    clock = DecisionClock()
    announcement_fields = [name for name in ('ann_date','f_ann_date') if name in f]
    for name in ['end_date', *announcement_fields]:
        f[name]=pd.to_datetime(f[name],format='%Y%m%d',errors='coerce')
    f['visible_date']=f[announcement_fields].max(axis=1)
    f=f[f.end_date.dt.month.eq(12)&f.end_date.dt.day.eq(31)&f.visible_date.notna()].copy()
    f['available_at']=clock.next_available_session(f.visible_date,calendar)
    groups={c:g for c,g in f.groupby('ts_code')}
    balance_groups={}
    if balances is not None:
        b=balances.copy()
        for name in ['ann_date','f_ann_date','end_date']:b[name]=pd.to_datetime(b[name],format='%Y%m%d',errors='coerce')
        b['visible_date']=b[['ann_date','f_ann_date']].max(axis=1)
        b=b[b.end_date.dt.month.eq(12)&b.visible_date.notna()].copy()
        b['available_at']=clock.next_available_session(b.visible_date,calendar)
        balance_groups={c:g for c,g in b.groupby('ts_code')}
    rows=[]
    for day in dates:
        for code in codes:
            g=groups.get(code)
            if g is None:continue
            visible=g[g.available_at.le(day)].sort_values(['end_date','visible_date','ann_date']).drop_duplicates('end_date',keep='last')
            if visible.empty:continue
            last=visible.iloc[-1]
            if (day-last.end_date).days>550:continue
            roe=pd.to_numeric(visible.tail(4).roe,errors='coerce')
            capital=float(last.assets_to_eqt)
            capital_date=last.available_at;capital_end=last.end_date
            if balances is not None:
                capital=np.nan;bg=balance_groups.get(code)
                if bg is not None:
                    bv=bg[bg.available_at.le(day)].sort_values(['end_date','visible_date'])
                    if len(bv):
                        br=bv.iloc[-1];a=float(br.total_assets);liab=float(br.total_liab)
                        if (day-br.end_date).days<=550 and np.isfinite(a) and np.isfinite(liab) and a>liab>=0:
                            capital=a/(a-liab);capital_date=br.available_at;capital_end=br.end_date
            rows.append({'formation_date':day,'ts_code':code,
                         'roe_stability':-float(roe.std(ddof=0)) if len(roe)==4 and roe.notna().all() else np.nan,
                         'capital_cushion':-capital if np.isfinite(capital) and capital>0 else np.nan,
                         'available_at':last.available_at,'report_end':last.end_date,
                         'capital_available_at':capital_date,'capital_report_end':capital_end})
    return pd.DataFrame(rows)


def build_features(snapshot,base):
    raw=snapshot.table('raw_daily').copy()
    raw['adjusted_close']=raw.close_price*raw.adj_factor
    raw['adjusted_open']=raw.open_price*raw.adj_factor
    close=wide(raw,'adjusted_close');op=wide(raw,'adjusted_open').reindex_like(close)
    amount=wide(raw,'amount').reindex_like(close)*1000
    returns=close.pct_change(fill_method=None)
    sectors=membership_map(snapshot.table('memberships'),close.index,close.columns)
    group_returns=pd.DataFrame({g:returns.where(sectors.eq(g)).mean(axis=1) for g in ['broker','insurer','other_financial','bank']})
    peers=pd.DataFrame(np.nan,index=close.index,columns=close.columns)
    for g in group_returns:peers=peers.where(~sectors.eq(g),np.broadcast_to(group_returns[g].values[:,None],peers.shape))
    residual=returns-peers
    overnight=np.log(op/close.shift())
    intraday=close/op-1
    state=snapshot.table('state').copy();state.trade_date=pd.to_datetime(state.trade_date)
    activity=state.set_index('trade_date').amount20.astype(float).reindex(close.index).ffill()
    shibor=snapshot.table('shibor').copy();shibor.trade_date=pd.to_datetime(shibor.trade_date)
    rate=shibor.set_index('trade_date').shibor_3m.reindex(close.index).ffill().astype(float)
    signals={
        'broker_activity_elasticity':beta(returns,np.log(activity).diff()).mul(np.log(activity).diff(21),axis=0),
        'insurer_rate_elasticity':beta(returns,rate.diff()).mul(rate.diff(21),axis=0),
        'overnight_premium':-overnight.rolling(20,min_periods=15).mean(),
        'gap_absorption':intraday.where(overnight.lt(0),0.).where(intraday.notna()).rolling(60,min_periods=40).mean(),
        'lottery_jump':-returns.rolling(20,min_periods=15).max(),
        'residual_variance':-residual.rolling(63,min_periods=40).std(),
        'residual_reversal':-residual.rolling(5,min_periods=5).sum(),
        'volume_confirmation':returns.rolling(60,min_periods=40).corr(np.log(amount.where(amount>0)).diff()),
        'price_impact':-(returns.abs()/amount.where(amount>0)).rolling(60,min_periods=40).mean(),
        'correlation_crowding':-returns.rolling(126,min_periods=63).corr(peers),
        'volatility_acceleration':-returns.rolling(20,min_periods=15).std()/returns.rolling(126,min_periods=63).std(),
        'dividend_carry':wide(snapshot.table('daily_basic'),'dv_ttm').reindex_like(close).clip(0,20),
    }
    # One exchange-session lag is applied consistently to daily and macro inputs.
    signals={k:v.replace([np.inf,-np.inf],np.nan).shift(1) for k,v in signals.items()}
    sector_vol=group_returns.rolling(63,min_periods=40).std().shift(1)
    dates=pd.DatetimeIndex(sorted(base.formation_date.unique()))
    annual=annual_features(snapshot.table('financial_indicator'),dates,sorted(base.ts_code.unique()),close.index,snapshot.table('balance_sheet'))
    formed=base[['formation_date','ts_code','subindustry']].copy()
    for key,signal in signals.items():
        formed[key]=[signal.at[d,c] if d in signal.index and c in signal else np.nan for d,c in zip(formed.formation_date,formed.ts_code)]
    formed['sector_risk_budget']=[1/sector_vol.at[d,g] if d in sector_vol.index and np.isfinite(sector_vol.at[d,g]) and sector_vol.at[d,g]>0 else np.nan for d,g in zip(formed.formation_date,formed.subindustry)]
    formed=formed.merge(annual,on=['formation_date','ts_code'],how='left',validate='one_to_one')
    formed['signal_date']=formed.formation_date.map(lambda d:close.index[close.index.searchsorted(d)-1])
    return {'formation_features':formed,'sector_returns':group_returns,'sector_volatility':sector_vol,'raw_returns':returns}


class FSTAResearch:
    account_tables = ('daily_equity', 'holdings', 'trade_ledger', 'frozen_targets', 'formation_receipt')

    @property
    def evaluation_sessions(self):
        return self.calendar

    def source_projection(self,key):
        from .source_projection import fsta_projection
        values,dates=fsta_projection(self,key)
        if getattr(self,"valuation_rights",()):
            values["valuation/raw_quotes"] = self.valuation_quotes
            values["valuation/view"] = self.valuation_prices
            values["valuation/rights"] = pd.DataFrame([e.__dict__ for e in self.valuation_rights])
            values["valuation/cash_rights"] = pd.DataFrame([e.__dict__ for e in self.segregated_cash_rights])
        return values,dates
    computation_dependencies=('lanes/fsta.py','markets/weight_account.py','markets/weight_integrity.py','core/admission.py')
    target_directions={'candidate':1,'control':0,'reverse':-1,'random':2,'financial':3,'bank':4}
    account_jobs=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
                  ('candidate_cost','candidate',2.5,1,False),('control_cost','control',2.5,1,False),
                  ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
                  ('candidate_cost5','candidate',.25,1,False),('control_cost5','control',.25,1,False),
                  ('candidate_cost10','candidate',.5,1,False),('control_cost10','control',.5,1,False),
                  ('random','random',1.,1,False),('financial','financial',1.,1,False),('bank','bank',1.,1,False)]

    @staticmethod
    def designs(lane):return experiments()

    def __init__(self,lane,context):
        if lane!=LANE:raise ValueError('Wrong FSTA lane')
        self.lane=lane;self.context=context;self.is_fire=False;self.initial_cash=context.initial_cash
        if self.initial_cash!=POLICY['initial_cash']:
            raise EvidenceError('comparison','FSTA frozen Base requires declared 100m CNY; pass --initial-cash 100000000')
        self.specs=experiments();self.keys=[d[0] for d in DESIGNS];self.clock=DecisionClock()
        self.research_policy=POLICY
        self.snapshot=context.snapshot('fsta');self.sources={'fsta':self.snapshot.identity}
        self.base=self.snapshot.table('base_targets')[['formation_date','ts_code','subindustry','target_weight']].copy()
        self.base.formation_date=pd.to_datetime(self.base.formation_date)
        self.prices=self.snapshot.table('prices').copy();self.prices.trade_date=pd.to_datetime(self.prices.trade_date)
        self.calendar=pd.DatetimeIndex(sorted(self.prices.trade_date.unique()))
        # The historical file also contains a final partial-month formation
        # without an execution session. It produced no old trade and is not a
        # return-bearing decision in either the primary or delayed comparison.
        self.base=self.base[self.base.formation_date<self.calendar[-2]].reset_index(drop=True)
        self.features=context.get('fsta_features',lambda:build_features(self.snapshot,self.base))
        self.frames={}
        self.prepared_market=context.get(('fsta_market',self.snapshot.identity),lambda:PreparedWeightMarket(self.prices))

    def targets(self,key,direction):
        if (key,direction) in self.frames:return self.frames[key,direction]
        if direction in (3,4):
            t=self.snapshot.table('financial_targets')[['formation_date','ts_code','subindustry','target_weight']].copy()
            t.formation_date=pd.to_datetime(t.formation_date)
            t=t[t.formation_date.isin(self.base.formation_date.unique())].copy()
            if direction==4:
                t=t[t.subindustry.eq('bank')].copy()
                t['target_weight']=1/t.groupby('formation_date').ts_code.transform('count')
            trace=t.copy();trace['source_qualified']=trace.groupby('formation_date').ts_code.transform('count')
        else:
            trace=self.base.merge(self.features['formation_features'],on=['formation_date','ts_code','subindustry'],validate='one_to_one')
            trace['base_weight']=trace.target_weight
            trace['score']=trace[key]
            qualified=trace.score.notna()
            if key=='broker_activity_elasticity':qualified &= trace.subindustry.eq('broker')
            if key=='insurer_rate_elasticity':qualified &= trace.subindustry.eq('insurer')
            trace['qualified']=qualified
            trace['source_qualified']=qualified.groupby(trace.formation_date).transform('sum')
            if direction==0:
                trace['score']=0.;trace['source_qualified']=trace.groupby('formation_date').ts_code.transform('count')
            elif key=='sector_risk_budget':
                factor=trace.score.fillna(1.)
                if direction==-1:factor=1/factor
                if direction==2:
                    mapped={}
                    for day,g in trace.groupby('formation_date'):
                        sectors=sorted(g.subindustry.unique());vals=[float(g[g.subindustry.eq(s)].score.iloc[0]) for s in sectors]
                        seed=int(hashlib.sha256(f'{day}:sector:731'.encode()).hexdigest()[:8],16)
                        shuffled=np.random.default_rng(seed).permutation(vals)
                        mapped.update({(day,s):v for s,v in zip(sectors,shuffled)})
                    factor=pd.Series([mapped[d,g] for d,g in zip(trace.formation_date,trace.subindustry)],index=trace.index).fillna(1.)
                trace['target_weight']=trace.base_weight*factor
                trace['target_weight']/=trace.groupby('formation_date').target_weight.transform('sum')
            else:
                score=trace.score.where(qualified)
                if direction==-1:score=-score
                if direction==2:
                    score=pd.Series([int(hashlib.sha256(f'{key}:{d}:{c}:731'.encode()).hexdigest()[:12],16)/16**12 for d,c in zip(trace.formation_date,trace.ts_code)],index=trace.index).where(qualified)
                trace['rank']=score.groupby([trace.formation_date,trace.subindustry]).rank(pct=True).fillna(.5)
                trace['raw_weight']=trace.base_weight*(.5+trace['rank'])
                budget=trace.groupby(['formation_date','subindustry']).base_weight.transform('sum')
                trace['target_weight']=trace.raw_weight/trace.groupby(['formation_date','subindustry']).raw_weight.transform('sum')*budget
            t=trace[['formation_date','ts_code','subindustry','target_weight']]
        target=t[['formation_date','ts_code','target_weight']].reset_index(drop=True)
        details={'decisions':pd.DatetimeIndex(sorted(target.formation_date.unique())),
                 'receipt':trace.groupby('formation_date',as_index=False).source_qualified.min(),'trace':trace,
                 'implementation':{'signal_start':str(pd.to_datetime(target.formation_date).min().date()),
                                   'required_instruments':[]}}
        result=(target,details);self.frames[key,direction]=result
        return result

    def admit_share_exchange_source(self, source_ref):
        """Opt-in repair input; old snapshots and target formulas stay frozen."""
        from pathlib import Path
        from quant_research.continuity.contracts import require, verify_ref
        from quant_research.adapters.storage import read_json
        path = verify_ref(source_ref, Path.cwd())
        body = read_json(path)
        require(body.get('schema') == 'share_exchange_source_v1', 'wrong share exchange source schema')
        require(body.get('valuation_policy') == 'same_day_new_quote_locked_right_v1' and body.get('evidence_refs'),
                'share exchange valuation policy/evidence not admitted')
        for evidence in body['evidence_refs']: verify_ref(evidence, Path.cwd())
        self.share_exchanges = tuple(ShareExchange(**row, source_sha256=source_ref['sha256']) for row in body['events'])
        require(len(self.share_exchanges) > 0, 'empty exchange source')
        self.prices = prepare_share_exchange_prices(self.prices, self.share_exchanges)
        self.prepared_market = PreparedWeightMarket(self.prices)
        self.sources = {**self.sources, 'share_exchange_source': source_ref['sha256']}

    def admit_locked_valuation_source(self, source_ref, *, definition_id, cohort, approved_policy_ref=None):
        """Parent-frozen research view only; never overwrite original execution prices."""
        from pathlib import Path
        from quant_research.continuity.contracts import require, verify_ref
        from quant_research.adapters.storage import read_json
        from quant_research.runner import frame_identity
        body=read_json(verify_ref(source_ref,Path.cwd()))
        require(body.get('schema')=='fsta_locked_valuation_source_v1' and body.get('ordinary_holder_research_premise') is True,
                'unadmitted locked valuation policy')
        require(body.get('price_basis')=='unadjusted_raw_cny_share' and body.get('cash_policy')=='segregated_pretax_record_units_no_release',
                'wrong unit/cash policy')
        policy_path=verify_ref(body['parent_policy_ref'],Path.cwd())
        legacy_policy_hashes = {
                '82397cae0726a988d78ea62089de9f386e035847ae8335352d12fe33f4d9ba6b',
                'afb28e902ac6485145f30d3d9c8f3145d3930961ce455a32271f8f6dcd19584c',
                '7a9490fa4cfd7257c140f598656a62f652fb18047e774c15369d56c692f1253d',
                '21b00b3b66d014671b5b2d068033135c79d6285e51f0a28e04a3747d3d94a75e',
                '92c5579796bd4898f5616ad6c6bbd09161355195109ae255bf9c5e289b00fee1',
                'da0bb4187df070622e3fd3b78e6a286e40238f347d30e684d95ebd6d14b32651',
                'd7b47b365551b4dfdf267e52675b5b54eb02db4866b113eb1b0143d3d50d5e91',
                '859d52aa9e477f3dbc07cdb0312bc59b57bd19488557f2cf92f180c32708eefd',
                '158f1084fdd1d41298b34bf7cccb90077936a0a96ce4c646639f82ef15722636',
                'c798008631cc89eb0951a0643537463e669ee3fab44c9d72d82e81a4310eb394',
                'd7c3511319b0dacd8f4d792f9d56554ff1cb53d40c4d5e5827284585ca4b59da'}

        policy=read_json(policy_path)
        if approved_policy_ref is None:
            require(body['parent_policy_ref']['sha256'] in legacy_policy_hashes,
                    'parent model policy differs from reviewed C356/C523 scope association')
        else:
            from quant_research.adapters.locked_valuation_admission import validate_extension
            validate_extension(body, policy, approved_policy_ref, legacy_policy_hashes=legacy_policy_hashes)
        require(policy.get('schema')=='c356_fsta_legacy_valuation_engineering_policy_v1' and policy.get('ordinary_holder_research_premise') is True,
                'wrong parent policy')
        require(body.get('scope')==policy['scope'] and definition_id==policy['scope']['definition'] and cohort in policy['scope']['cohorts'],
                'locked valuation source leaves original finite definition/cohort')
        require(body.get('evidence_refs'), 'missing source evidence')
        for evidence in body['evidence_refs']: verify_ref(evidence,Path.cwd())
        raw=pd.read_parquet(verify_ref(body['raw_quotes_ref'],Path.cwd()))
        # The finite seven primary vendor originals bind actual raw units/rows;
        # merely naming a parquet column "raw" is insufficient.
        expected=[]
        for a in policy['anchors']:
            factor_path=verify_ref(a['factor_ref'],Path.cwd())
            factor=read_json(factor_path)
            same=[x for x in factor['rows'] if pd.Timestamp(x['trade_date'])==pd.Timestamp(a['fixed_model_unit_anchor_date'])]
            require(len(same)==1 and float(same[0]['adj_factor'])==float(a['factor']), 'factor primary witness differs')
            primary=verify_ref(a['price_ref'],Path.cwd()).read_text(encoding='utf-8')
            values=json.loads(primary.split('=',1)[1].strip().rstrip(';'))['data']['nq'+a['successor']]['day']
            expected.extend({'trade_date':pd.Timestamp(x[0]),'ts_code':a['successor'],'open':float(x[1]),'close':float(x[2])}
                            for x in values if pd.Timestamp(x[0])<=pd.Timestamp(policy['cutoff']))
        expected=pd.DataFrame(expected).sort_values(['trade_date','ts_code']).reset_index(drop=True)
        observed=raw[['trade_date','ts_code','open','close']].copy()
        observed.trade_date=pd.to_datetime(observed.trade_date)
        observed=observed.sort_values(['trade_date','ts_code']).reset_index(drop=True)
        try: pd.testing.assert_frame_equal(observed,expected,check_dtype=False,check_exact=True)
        except AssertionError as exc: raise EvidenceError('source','raw projection differs from seven primary witnesses') from exc
        require(body.get('execution_panel_identity')==frame_identity(self.prices), 'execution panel differs')
        rights=tuple(LockedValuationRight(**row,source_sha256=source_ref['sha256']) for row in body['rights'])
        cash_rights=tuple(SegregatedCashRight(**row,source_sha256=source_ref['sha256']) for row in body['cash_rights'])
        anchors={x['old_code']:x for x in policy['anchors']}
        require({e.old_symbol for e in rights}==set(policy['scope']['old_codes']), 'valuation scope differs')
        for e in rights:
            a=anchors[e.old_symbol]
            require(e.successor_symbol==a['successor'] and e.anchor_date==a['fixed_model_unit_anchor_date'] and
                    e.fixed_factor==float(a['factor']) and e.anchor_raw_close==a['raw_old_close'] and
                    pd.Timestamp(e.lock_date)==pd.Timestamp(a['original_saved_delist_date']), 'frozen unit/lock differs')
        require([(e.event_id,e.old_symbol,e.published,e.record_date,e.ex_date,e.gross_per_raw_share) for e in cash_rights]==
                [(x['event_id'],'000616.SZ',x['published'],x['record_date'],x['ex_date'],float(x['gross_per_raw_share'])) for x in policy['cash_rights']],
                'frozen cash event differs')
        valuation=prepare_locked_valuation(self.prices,rights,raw,cash_rights)
        self.valuation_rights,self.segregated_cash_rights=rights,cash_rights
        self.valuation_quotes,self.valuation_prices=raw,valuation
        self.account_tables=(*type(self).account_tables,'segregated_cash_rights')
        self.sources={**self.sources,'locked_valuation_source':source_ref['sha256'],'locked_valuation_policy':body['parent_policy_ref']['sha256'],
                      'locked_valuation_raw':body['raw_quotes_ref']['sha256'],'execution_panel':frame_identity(self.prices),
                      'valuation_panel':frame_identity(self.valuation_prices),
                      'locked_valuation_scope':hashlib.sha256(json.dumps({'definition':definition_id,'cohort':cohort},sort_keys=True).encode()).hexdigest()}

    def preflight(self,targets,details):
        validate_target_weight_contract(targets)
        coverage=locked_target_coverage(self.prices,targets,getattr(self,'valuation_prices',self.prices),getattr(self,'valuation_rights',()))
        count=int(details['receipt'].source_qualified.gt(0).sum())
        if count<12 or count/len(details['receipt'])<POLICY['minimum_qualified_fraction']:
            raise EvidenceError('source','insufficient observed formation support',qualified=count,total=len(details['receipt']))
        for day in details['decisions']:
            self.clock.check_execution(day,self.calendar[self.calendar.searchsorted(day,side='right')])
        return {'status':'passed','qualified_formations':count,'target_coverage':{k:v for k,v in coverage.items() if k not in ['audit_rows','missing_rows']},'basis':POLICY['evidence_scope']}

    def audit(self,result,targets,cost=1.):
        daily=result['daily_equity'];holdings=result['holdings'];orders=result['trade_ledger']
        orders_check=validate_one_shot_ledger(orders,cash_values=daily.cash_weight)
        marked=holdings.merge(getattr(self,'valuation_prices',self.prices)[['trade_date','ts_code','close']],on=['trade_date','ts_code'],validate='many_to_one')
        if len(marked)!=len(holdings):raise EvidenceError('valuation','held quote row disappeared')
        mark_error=float((marked.shares*marked.close-marked.market_value).abs().max())
        nav=daily.nav.to_numpy()*self.initial_cash
        cash=daily.cash_weight.to_numpy()*nav
        value=holdings.groupby('trade_date').market_value.sum().reindex(daily.trade_date,fill_value=0).to_numpy()
        rights=getattr(self,"valuation_rights",())
        exchanges=getattr(self,"share_exchanges",())
        days=pd.DatetimeIndex(pd.to_datetime(daily.trade_date))
        end=days.max()
        # A future source descriptor does not make ordinary pre-event units rights.
        # Compatibility is absent-schema only; never invent a zero claim column.
        future_locked=bool(rights) and all(pd.Timestamp(e.lock_date)>end for e in rights)
        future_claims=all(pd.Timestamp(e.record_date)>end and pd.Timestamp(e.ex_date)>end
                          for e in getattr(self,"segregated_cash_rights",()))
        future_exchanges=bool(exchanges) and all(pd.Timestamp(e.effective_date)>end for e in exchanges)
        inactive_locked=bool(rights) and 'segregated_claim_cny' not in daily
        if inactive_locked and not (future_locked and future_claims and
                                    (not exchanges or future_exchanges)):
            raise EvidenceError('accounting','active rights require complete claim schema')
        inactive_exchange=(future_exchanges and
            any(getattr(e,'pre_release_old_adjusted_mark',None) is not None for e in exchanges) and
            not {'position_adjustment','noncash_transfer_cny'} & set(holdings))
        ordinary_legacy=inactive_locked or inactive_exchange
        if ordinary_legacy:
            rights_fields={'position_adjustment','noncash_transfer_cny','valuation_open_source_date',
                           'valuation_close_source_date','valuation_stale_days'}
            if ('segregated_claim_cny' in daily or rights_fields & set(holdings) or
                    any(name in result for name in ('segregated_cash_rights','noncash_transfers',
                            'share_exchange_ledger','rights_ledger','locked_rights'))):
                raise EvidenceError('accounting','partial rights data requires complete original schema')
            if (days.empty or days.hasnans or days.has_duplicates or not days.is_monotonic_increasing or
                    not days.equals(pd.DatetimeIndex(self.calendar)) or
                    not pd.to_datetime(holdings.trade_date).isin(days).all() or
                    not pd.to_datetime(orders.trade_date).isin(days).all()):
                raise EvidenceError('accounting','inactive rights account calendar differs')
            for frame,fields in ((daily,['nav','cash_weight']),
                    (holdings,['shares','market_value']),
                    (orders,['fill_quantity','fill_notional','cost','remaining_quantity','price'])):
                if not np.isfinite(frame[fields].apply(pd.to_numeric,errors='coerce')).all().all():
                    raise EvidenceError('accounting','nonfinite ordinary inactive-event book')
            if not np.isfinite(pd.to_numeric(marked.close,errors='coerce')).all():
                raise EvidenceError('valuation','nonfinite ordinary inactive-event mark')
            quantities=holdings.pivot(index='trade_date',columns='ts_code',values='shares').reindex(days,fill_value=0).fillna(0.)
            for symbol in set(holdings.ts_code) | set(orders.ts_code):
                q=quantities.get(symbol,pd.Series(0.,index=days))
                filled=orders.loc[orders.ts_code.eq(symbol)].groupby('trade_date').fill_quantity.sum().reindex(days,fill_value=0.)
                if not (q-q.shift(1,fill_value=0.)-filled).abs().le(1e-8).all():
                    raise EvidenceError('accounting','ordinary inactive-event quantity bridge differs',symbol=symbol)
        claim=daily.segregated_claim_cny.to_numpy() if rights and not inactive_locked else 0.
        nav_error=float(np.max(np.abs(cash+value+claim-nav)))
        flow=orders.groupby('trade_date')[['fill_notional','cost']].sum().reindex(daily.trade_date,fill_value=0)
        reconstructed=self.initial_cash-(flow.fill_notional+flow.cost).cumsum().to_numpy()
        cash_error=float(np.max(np.abs(cash-reconstructed)))
        fee_error=float((orders.cost-orders.fill_notional.abs()*int(round(20*cost))/10000).abs().max())
        fills=orders[orders.fill_quantity.ne(0)].merge(self.prices,on=['trade_date','ts_code'],validate='many_to_one',suffixes=('','_source'))
        if fills.is_suspended.any() or not np.allclose(fills.price,fills.open,rtol=0,atol=1e-12):
            raise EvidenceError('execution','fill differs from admitted opening quote or suspension state')
        if orders_check['status']!='passed' or max(mark_error,nav_error,cash_error,fee_error)>1e-5:
            raise EvidenceError('accounting','FSTA independent book audit failed',marks=mark_error,nav=nav_error,cash=cash_error,fees=fee_error,orders=orders_check['status'])
        audit={'status':'passed','max_mark_error_cny':mark_error,'max_nav_error_cny':nav_error,'max_cash_error_cny':cash_error,'max_fee_error_cny':fee_error,'orders':orders_check}
        if rights:
            if inactive_locked:
                audit["locked_valuation"]={'status':'not_applicable','basis':'all lock, record/ex and exchange effective dates strictly after complete account window; no rights schema; ordinary quantity, price, cash and NAV bridges checked','rights':len(rights),'cash_events':len(getattr(self,'segregated_cash_rights',())),'window_end':str(end.date())}
            else:
                audit["locked_valuation"]=audit_locked_valuation(result,self.prices,self.valuation_rights,self.valuation_quotes,self.segregated_cash_rights)
        if any(getattr(e,'pre_release_old_adjusted_mark',None) is not None for e in getattr(self,'share_exchanges',())):
            audit['share_exchange_marks']=validate_share_exchange_marks(self.prices,self.share_exchanges)
            # Account manifests retain transfer columns; independently recheck
            # those rows on reuse without relying on an old engine receipt.
            transfer_columns={'position_adjustment','noncash_transfer_cny'}
            present=transfer_columns & set(holdings.columns)
            if present and present!=transfer_columns:
                raise EvidenceError('accounting','incomplete noncash transfer schema')
            if not present:
                # A truly unexposed original account keeps its original schema.
                # Missing adjustment columns cannot conceal positive locked
                # units or a release funded by unconverted old net purchases.
                if any(name in result for name in ('noncash_transfers','share_exchange_ledger','rights_ledger','locked_rights')):
                    raise EvidenceError('accounting','rights data requires complete noncash transfer schema')
                for e in self.share_exchanges:
                    if ordinary_legacy and pd.Timestamp(e.effective_date)>end:
                        continue  # Complete ordinary bridge above; event never activates here.
                    held=holdings.loc[holdings.ts_code.eq(e.old_symbol)]
                    old_orders=orders.loc[orders.ts_code.eq(e.old_symbol)]
                    # All signed fills must be zero, hence every reconstructed
                    # position before/after is zero; offsetting buys and sells
                    # cannot masquerade as an unexposed original book.
                    fields=[k for k in ('fill_quantity','cumulative_fill_quantity','position_before','position_after') if k in old_orders]
                    values=old_orders[fields].apply(pd.to_numeric,errors='coerce')
                    active=old_orders.loc[pd.to_datetime(old_orders.trade_date).ge(e.effective_date)]
                    if (held.shares.isna().any() or held.shares.abs().gt(1e-10).any() or
                            values.isna().any().any() or values.abs().gt(1e-10).any().any() or
                            active.remaining_quantity.abs().gt(1e-10).any()):
                        raise EvidenceError('accounting','missing noncash transfer rows for held rights',event_id=e.event_id)
                audit['noncash_transfers']={'status':'not_applicable','basis':('all exchanges strictly after complete window; ordinary quantity/price/cash/NAV checked; no rights data' if ordinary_legacy else 'all old holdings/fills and before/after transitions independently q0; no rights data; original schema retained'),'events':0}
                return audit
            # Reconstruct each actual old/new position transition. A balanced
            # value pair alone cannot hide a deleted or invented unit bridge.
            if not np.isfinite(holdings[['shares','position_adjustment','noncash_transfer_cny']].apply(pd.to_numeric,errors='coerce')).all().all():
                raise EvidenceError('accounting','nonfinite noncash position schema')
            if len({e.new_symbol for e in self.share_exchanges}) < len(self.share_exchanges):
                from quant_research.core.share_exchange_audit import audit_weight_shared_successor
                audit['noncash_transfers']=audit_weight_shared_successor(result,self.prices,self.share_exchanges)
                return audit
            days=pd.DatetimeIndex(pd.to_datetime(daily.trade_date))
            quantities=holdings.pivot(index='trade_date',columns='ts_code',values='shares').reindex(days,fill_value=0).fillna(0.)
            fills_by_day=orders.groupby(['trade_date','ts_code']).fill_quantity.sum()
            for e in self.share_exchanges:
                previous=quantities.get(e.old_symbol,pd.Series(0.,index=days)).shift(1,fill_value=0.)
                transferred=float(previous.loc[pd.Timestamp(e.release_date)]) if pd.Timestamp(e.release_date) in days else 0.
                for symbol,units in ((e.old_symbol,-transferred),(e.new_symbol,transferred*e.unit_ratio)):
                    h=holdings.loc[holdings.ts_code.eq(symbol)].set_index('trade_date').reindex(days)
                    q=quantities.get(symbol,pd.Series(0.,index=days))
                    filled=fills_by_day.xs(symbol,level='ts_code').reindex(days,fill_value=0.) if symbol in fills_by_day.index.get_level_values('ts_code') else pd.Series(0.,index=days)
                    expected=pd.Series(0.,index=days)
                    if pd.Timestamp(e.release_date) in days:expected.loc[pd.Timestamp(e.release_date)]=units
                    adjustment=h.position_adjustment.fillna(0.)
                    if (not np.isfinite(adjustment).all() or
                            not np.allclose(adjustment,expected,rtol=1e-12,atol=1e-8) or
                            not np.allclose(q-q.shift(1,fill_value=0.)-filled,expected,rtol=1e-12,atol=1e-8)):
                        raise EvidenceError('accounting','noncash position transition differs',event_id=e.event_id,symbol=symbol)
            rows=holdings.loc[holdings.noncash_transfer_cny.ne(0),['trade_date','ts_code','position_adjustment','noncash_transfer_cny']].copy()
            ids={symbol:e.event_id for e in self.share_exchanges for symbol in (e.old_symbol,e.new_symbol)}
            rows['event_id']=rows.ts_code.map(ids);rows['cash_delta']=0.
            audit['noncash_transfers']=validate_noncash_transfers(rows)
            for e in self.share_exchanges:
                event_rows=rows.loc[rows.event_id.eq(e.event_id)]
                for day,group in event_rows.groupby('trade_date'):
                    units=group.set_index('ts_code').position_adjustment
                    if (set(units.index)!={e.old_symbol,e.new_symbol} or
                            not np.isclose(units[e.new_symbol],-units[e.old_symbol]*e.unit_ratio,rtol=1e-12,atol=1e-10)):
                        raise EvidenceError('accounting','noncash quantity bridge differs',event_id=e.event_id,date=str(day))
        return audit

    def replay(self,targets,details,*,cost,delay,withdrawal,account_id):
        if withdrawal:raise EvidenceError('design','FSTA has no household withdrawal contract')
        daily,holdings,trades,integrity=simulate_weight_target_portfolio(self.prices,targets,cost_bps=int(round(20*cost)),
            declared_aum=self.initial_cash,lane_id=self.lane,return_integrity=True,execution_lag=delay,prepared=self.prepared_market,
            share_exchanges=getattr(self,'share_exchanges',()),valuation_rights=getattr(self,'valuation_rights',()),
            valuation_quotes=getattr(self,'valuation_quotes',None),segregated_cash_rights=getattr(self,'segregated_cash_rights',()))
        result={'daily_equity':daily,'holdings':holdings,'trade_ledger':trades,'frozen_targets':targets,'formation_receipt':details['receipt']}
        if getattr(self,"valuation_rights",()):
            result["segregated_cash_rights"]=integrity.pop("segregated_cash_rights")
        audit=self.audit(result,targets,cost);audit['engine_integrity']=integrity
        return result,audit
