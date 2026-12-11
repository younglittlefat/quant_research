"""AER228 frozen economic target generator; reads only observed T-close prefixes."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

COM="159980.SZ"; METAL="512400.SH"; BOND="511260.SH"
BANK="512800.SH"; BROKER="512880.SH"; CN="159919.SZ"
STEEL="515210.SH"; ALT="511010.SH"; GOLD="518880.SH"
CODES=(COM,METAL,BOND,BANK,BROKER,CN,STEEL,ALT,GOLD)
REQUIRED={
 "commodity_direct_exposure":{"information":{COM:"new_trade",BOND:"new_trade"},"matched":{METAL:"new_trade",BOND:"new_trade"}},
 "broker_market_risk_appetite":{"information":{BANK:"new_trade",BROKER:"new_trade"},"matched":{BANK:"new_trade",BROKER:"new_trade"}},
 "steel_input_margin":{"information":{STEEL:"new_trade",BOND:"new_trade"},"matched":{STEEL:"new_trade",BOND:"new_trade"}},
 "equity_stress_duration":{"information":{ALT:"new_trade",BOND:"new_trade"},"matched":{BOND:"holding"}},
 "gold_bond_covariance":{"information":{GOLD:"new_trade",BOND:"new_trade"},"matched":{BOND:"holding"}},
}
def compound(frame,code,n=20):
 return float((1+frame[code].tail(n)).prod()-1)
def generate(base,returns,observed,kind):
 outputs={role:base*0. for role in ("information","matched")}
 rows=[]
 for date in base.index:
  b=base.loc[date].to_numpy(float); gross=float(b.sum())
  risk=returns.loc[:date].tail(63).reindex(columns=base.columns)
  needed=set(CODES)|set(base.columns[b>0])
  seen=observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False)
  ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
  row={"formation_date":date,"risk_ready":bool(ready),"base_fallback":not ready,"base_gross":gross}
  if not ready:
   for role in outputs: outputs[role].loc[date]=b
   rows.append(row);continue
  r=risk.loc[:,list(CODES)]
  if kind=="commodity_direct_exposure":
   commodity=compound(r,COM);bond=compound(r,BOND)
   active=commodity>bond and commodity>0
   weights={COM:1.} if active else {BOND:1.}
   parent={METAL:1.} if active else {BOND:1.}
   row.update(commodity_return20=commodity,bond_return20=bond,active=bool(active),selected=COM if active else BOND,parent=METAL if active else BOND)
  elif kind=="broker_market_risk_appetite":
   market=compound(r,CN);bank=compound(r,BANK);broker=compound(r,BROKER)
   selected=BROKER if market>0 else BANK
   parent_code=BROKER if broker>bank and broker>0 else BANK
   weights,parent={selected:1.},{parent_code:1.}
   row.update(market_return20=market,bank_return20=bank,broker_return20=broker,selected=selected,parent=parent_code)
  elif kind=="steel_input_margin":
   commodity=compound(r,COM);steel=compound(r,STEEL);bond=compound(r,BOND)
   selected=BOND if commodity>bond else STEEL
   parent_code=STEEL if steel>bond and steel>0 else BOND
   weights,parent={selected:1.},{parent_code:1.}
   row.update(commodity_return20=commodity,steel_return20=steel,bond_return20=bond,selected=selected,parent=parent_code)
  elif kind=="equity_stress_duration":
   market=compound(r,CN)
   selected=BOND if market<0 else ALT
   weights,parent={selected:1.},{BOND:1.}
   row.update(market_return20=market,selected=selected,parent=BOND)
  elif kind=="gold_bond_covariance":
   covariance=float(r[[GOLD,BOND]].cov().loc[GOLD,BOND])
   weights={GOLD:.5,BOND:.5} if covariance<0 else {BOND:1.}
   parent={BOND:1.}
   row.update(gold_bond_covariance63=covariance,diversifying=bool(covariance<0),selected='gold_bond_half' if covariance<0 else BOND,parent=BOND)
  else: raise ValueError(kind)
  cov=risk.cov().to_numpy();ceiling=max(0.,float(b@cov@b))
  row["base_variance"]=ceiling
  for role,raw in {"information":weights,"matched":parent}.items():
   w=np.zeros(len(b))
   for code,value in raw.items():w[base.columns.get_loc(code)]=gross*float(value)
   variance=max(0.,float(w@cov@w))
   factor=min(1.,np.sqrt(ceiling/variance)) if variance>1e-28 else 0.
   target=w*factor
   require(np.isfinite(target).all() and target.min()>=0 and target.sum()<=gross+1e-10,"invalid allocation")
   require(float(target@cov@target)<=ceiling+1e-12,"Base covariance ceiling violated")
   outputs[role].loc[date]=target
   row.update({role+"_scale":float(factor),role+"_variance":float(target@cov@target),role+"_gross":float(target.sum()),role+"_raw":str(raw)})
  rows.append(row)
 return outputs,pd.DataFrame(rows)
def prepare(request):
 prepared=aer_actual.prepare(request);config=request["config"]
 def panel(key):
  frame=pd.read_parquet(verify_ref(config[key],request["workspace"]))
  frame.trade_date=pd.to_datetime(frame.trade_date)
  return frame.set_index("trade_date")
 targets,receipt=generate(prepared["targets"],panel("risk_returns_ref"),panel("observed_ref"),config["kind"])
 receipt["role"]=config["role"];receipt["kind"]=config["kind"]
 receipt["information_clock"]="T close observed prefix; first vintage and exact opening depth uncertified"
 start=pd.Timestamp(receipt.loc[receipt.risk_ready,"formation_date"].iloc[0]).date().isoformat()
 participation=REQUIRED[config["kind"]][config["role"]]
 prepared.update(targets=targets[config["role"]],details={"decisions":prepared["sessions"],"receipt":receipt,
  "implementation":{"version":2,"signal_start":start,"required_instruments":list(participation),"participation":participation}})
 return prepared