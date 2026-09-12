"""Integer option cash leg for the explicitly funded historical ETF overlay.

Signal selection remains in the recovered native function. This book debits
actual premiums and fees from the ETF book's remaining cash. It is a research
account component, not an exchange simulator or execution admission.
"""
import math

import numpy as np
import pandas as pd


class OptionAccountBlocked(ValueError):
    pass


class OptionCashBook:
    def __init__(self,shared_cash_book,quotes,*,cost=1.):
        assert cost in [1.,2.]
        self.cash_book=shared_cash_book;self.cost=cost;self.positions={};self.last_value=0.
        self.quotes=quotes.copy();self.quotes.trade_date=pd.to_datetime(self.quotes.trade_date)
        self.quotes=self.quotes.set_index(['trade_date','ts_code'])
        assert not self.quotes.index.duplicated().any()
        self.fills=[];self.position_rows=[];self.attempts=[];self.term_changes=[];self.margin_events=[]
        self.previous_terms={}
        self.calendar=pd.DatetimeIndex(self.quotes.index.get_level_values(0).unique()).sort_values()

    def row(self,date,code):
        try:row=self.quotes.loc[(pd.Timestamp(date),code)]
        except KeyError:raise OptionAccountBlocked(f'missing_option_row:{date}:{code}') from None
        if not bool(row.source_admitted):raise OptionAccountBlocked(f'unadmitted_option_row:{date}:{code}')
        if not (np.isfinite(row.per_unit) and row.per_unit>0 and np.isfinite(row.exercise_price) and row.exercise_price>0):
            raise OptionAccountBlocked(f'invalid_option_terms:{date}:{code}')
        return row

    def mark(self,date,*,persist=False):
        value=0.
        for code,quantity in self.positions.items():
            row=self.row(date,code)
            if persist and pd.Timestamp(date)>=pd.Timestamp(row.maturity_date):
                raise OptionAccountBlocked(f'expiry_delivery_not_reached_by_cash_roll:{date}:{code}')
            if persist and quantity<0 and pd.Timestamp(row.maturity_date)<=self.calendar[-1]:
                remaining=((self.calendar>pd.Timestamp(date))&(self.calendar<=pd.Timestamp(row.maturity_date))).sum()
                if remaining<=2:raise OptionAccountBlocked(f'combination_auto_release_not_covered:{date}:{code}')
            price=row.close if np.isfinite(row.close) and row.close>0 else row.settle
            if not np.isfinite(price) or price<=0:raise OptionAccountBlocked(f'missing_option_mark:{date}:{code}')
            market_value=quantity*row.per_unit*price;value+=market_value
            if persist:
                terms=(float(row.per_unit),float(row.exercise_price))
                previous=self.previous_terms.get(code)
                if previous is not None and previous!=terms:
                    self.term_changes.append(dict(trade_date=str(pd.Timestamp(date).date()),ts_code=code,
                        quantity=quantity,old_multiplier=previous[0],multiplier=terms[0],
                        old_exercise_price=previous[1],exercise_price=terms[1]))
                self.previous_terms[code]=terms
                self.position_rows.append(dict(trade_date=str(pd.Timestamp(date).date()),ts_code=code,quantity=quantity,
                    multiplier=float(row.per_unit),exercise_price=float(row.exercise_price),call_put=row.call_put,
                    maturity_date=str(pd.Timestamp(row.maturity_date).date()),valuation_price=float(price),
                    valuation_field='close' if np.isfinite(row.close) and row.close>0 else 'settle',market_value=float(market_value)))
        if persist:self.last_value=float(value)
        return float(value)

    def _fee(self,quantity,price,multiplier):
        return abs(quantity)*(5.+price*multiplier*.005*self.cost)

    def _fill(self,date,formation,code,quantity,row,action,tranche):
        price=float(row.close);multiplier=float(row.per_unit)
        notional=quantity*price*multiplier;fee=self._fee(quantity,price,multiplier)
        before=self.cash_book.cash;self.cash_book.cash-=notional+fee
        self.positions[code]=self.positions.get(code,0)+quantity
        if self.positions[code]==0:self.positions.pop(code);self.previous_terms.pop(code,None)
        self.fills.append(dict(trade_date=str(pd.Timestamp(date).date()),formation_date=str(pd.Timestamp(formation).date()),
            ts_code=code,action=action,tranche=tranche,quantity=int(quantity),execution_price=price,multiplier=multiplier,
            signed_premium=notional,fee=fee,contract_fee=abs(quantity)*5.,slippage_cost=abs(notional)*.005*self.cost,
            cash_before=before,cash_after=self.cash_book.cash))

    def roll(self,date,formation,legs,item_id,nav_before_trade,underlying_close):
        """Close the old structure, then size native tranches from remaining cash.

        A tranche uses one common integer quantity. Each short leg requires the
        admitted intraday margin before constructing a zero-margin combination.
        Missing execution quotes defer the whole roll. No stale-price close.
        """
        assert pd.Timestamp(formation)<pd.Timestamp(date) and nav_before_trade>0
        day=str(pd.Timestamp(date).date());codes=list(dict.fromkeys([*self.positions,*[leg.ts_code for leg in legs]]))
        rows={}
        for code in codes:
            try:row=self.row(date,code)
            except OptionAccountBlocked:
                self.attempts.append(dict(trade_date=day,formation_date=str(formation),tranche='roll',requested_quantity=None,
                    filled_quantity=0,reason='missing_execution_source',ts_code=code));return False
            if not (np.isfinite(row.close) and row.close>0 and np.isfinite(row.vol) and row.vol>0):
                self.attempts.append(dict(trade_date=day,formation_date=str(formation),tranche='roll',requested_quantity=None,
                    filled_quantity=0,reason='no_positive_close_volume',ts_code=code));return False
            if abs(self.positions.get(code,0))>row.vol:
                self.attempts.append(dict(trade_date=day,formation_date=str(formation),tranche='roll',requested_quantity=None,
                    filled_quantity=0,reason='held_structure_exceeds_daily_volume',ts_code=code));return False
            rows[code]=row
        # The old debit structure is closed as a whole before opening a new one.
        closing=[(code,-quantity,rows[code]) for code,quantity in self.positions.items()]
        release_margin=0.
        for code,quantity,row in closing:
            if quantity>0:
                if not np.isfinite(row.opening_margin) or row.opening_margin<=0:
                    raise OptionAccountBlocked(f'missing_combination_release_margin:{day}:{code}')
                release_margin+=quantity*float(row.opening_margin)
        if release_margin>self.cash_book.cash+1e-8:
            self.attempts.append(dict(trade_date=day,formation_date=str(formation),tranche='roll',requested_quantity=None,
                filled_quantity=0,reason='remaining_cash_cannot_release_combination',required_margin=release_margin,
                cash_before=self.cash_book.cash));return False
        cash_after_close=self.cash_book.cash-sum(q*r.close*r.per_unit+self._fee(q,r.close,r.per_unit) for _,q,r in closing)
        if cash_after_close < -1e-8:raise OptionAccountBlocked(f'unfunded_option_close_fee:{day}')
        if release_margin:self.margin_events.append(dict(trade_date=day,operation='release_old_combination',
            temporarily_required_margin=release_margin,cash_before=self.cash_book.cash,margin_after_close=0.,fill_index=len(self.fills)))
        for code,quantity,row in sorted(closing,key=lambda x:x[1]>0):
            self._fill(date,formation,code,quantity,row,'close','prior')
        assert self.cash_book.cash>=-1e-8
        tranches=sorted({leg.tranche for leg in legs})
        for tranche in tranches:
            paired=[(leg,rows[leg.ts_code]) for leg in legs if leg.tranche==tranche]
            debit=sum(leg.side*row.close*row.per_unit for leg,row in paired)
            budget=nav_before_trade*.01/(2 if len(tranches)==2 else 1)
            requested=max(0,math.floor(budget/debit)) if debit>0 else 0
            reason='filled'
            if item_id=='I11-B04':
                requested=max(0,math.floor(.20*nav_before_trade/(underlying_close*paired[0][1].per_unit)))
                if debit>0:requested=min(requested,math.floor(budget/debit))
                # The frozen parent does not hold the 510300 call underlying.
                if self.cash_book.units.get('510300.SH',0)==0:
                    quantity=0;reason='no_call_underlying_for_original_no_naked_short_policy'
                else:raise OptionAccountBlocked('covered_call_locking_requires_separate_admission')
            else:
                long=[(l,r) for l,r in paired if l.side==1];short=[(l,r) for l,r in paired if l.side==-1]
                valid=(len(paired)==1 and len(long)==1) or (len(paired)==2 and len(long)==len(short)==1
                    and long[0][1].call_put==short[0][1].call_put=='P'
                    and pd.Timestamp(long[0][1].maturity_date)==pd.Timestamp(short[0][1].maturity_date)
                    and long[0][1].per_unit==short[0][1].per_unit
                    and long[0][1].exercise_price>short[0][1].exercise_price)
                if not valid:quantity=0;reason='not_same_unit_protected_debit_structure'
                elif debit<=0:quantity=0;reason='nonpositive_native_debit'
                else:
                    unit_cost=debit+sum(self._fee(1,row.close,row.per_unit) for _,row in paired)
                    short_margin=0.
                    for _,row in short:
                        if not np.isfinite(row.opening_margin) or row.opening_margin<=0:
                            raise OptionAccountBlocked(f'missing_opening_margin:{day}:{tranche}')
                        short_margin+=float(row.opening_margin)
                    long_cash=sum(row.close*row.per_unit+self._fee(1,row.close,row.per_unit) for _,row in long)
                    entry_cash=max(unit_cost,long_cash+short_margin+sum(self._fee(1,r.close,r.per_unit) for _,r in short))
                    quantity=min(requested,max(0,math.floor((self.cash_book.cash+1e-9)/entry_cash)))
                    if quantity<requested:reason='remaining_cash_limited'
                    elif quantity==0:reason='integer_premium_budget_zero'
            volume_cap=math.floor(min(float(row.vol) for _,row in paired))
            if quantity>volume_cap:quantity=volume_cap;reason='daily_contract_volume_limited'
            self.attempts.append(dict(trade_date=day,formation_date=str(pd.Timestamp(formation).date()),tranche=tranche,
                requested_quantity=requested,filled_quantity=quantity,reason=reason,cash_before=self.cash_book.cash,
                nav_before_trade=nav_before_trade,premium_budget=budget,unit_debit=debit))
            if quantity:
                if short_margin:self.margin_events.append(dict(trade_date=day,operation='construct_new_combination',
                    tranche=tranche,temporarily_required_margin=quantity*short_margin,
                    required_entry_cash=quantity*entry_cash,cash_before=self.cash_book.cash,margin_after_construct=0.,fill_index=len(self.fills)))
                for leg,row in sorted(paired,key=lambda pair:-pair[0].side):
                    self._fill(date,formation,leg.ts_code,leg.side*quantity,row,'open',tranche)
                assert self.cash_book.cash>=-1e-8
        return True
