"""AER227 causal target generator. Uses close-observed prices only."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

EQ="159915.SZ"; DIV="510880.SH"; ALT="511010.SH"; BOND="511260.SH"
GOLD="518880.SH"; COM="159980.SZ"; BANK="512800.SH"; BROKER="512880.SH"
HK="159920.SZ"; CN="159919.SZ"; METAL="512400.SH"
CODES=(EQ,DIV,ALT,BOND,GOLD,COM,BANK,BROKER,HK,CN,METAL)
REQUIRED={
 "stress_dividend_substitution":{"information":{EQ:"new_trade",DIV:"new_trade",BOND:"new_trade"},"matched":{EQ:"new_trade",BOND:"new_trade"}},
 "commodity_gold_share":{"information":{GOLD:"new_trade",COM:"new_trade",BOND:"new_trade"},"matched":{GOLD:"new_trade",BOND:"new_trade"}},
 "bank_broker_leadership":{"information":{BANK:"new_trade",BROKER:"new_trade"},"matched":{BANK:"holding"}},
 "hk_cn_leadership":{"information":{HK:"new_trade",CN:"new_trade"},"matched":{CN:"holding"}},
 "commodity_metal_transmission":{"information":{METAL:"new_trade",BOND:"new_trade"},"matched":{METAL:"new_trade",BOND:"new_trade"}},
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
  if kind=="stress_dividend_substitution":
   equity=compound(r,EQ);bond=compound(r,BOND);alt=compound(r,ALT)
   parent_code=EQ if equity>bond and alt<=bond else BOND
   selected=DIV if equity>bond and alt>bond else parent_code
   weights,parent={selected:1.},{parent_code:1.}
   row.update(equity_return20=equity,bond_return20=bond,alt_return20=alt,selected=selected,parent=parent_code)
  elif kind=="commodity_gold_share":
   gold=compound(r,GOLD);bond=compound(r,BOND)
   active=gold>bond and gold>0
   weights={GOLD:.5,COM:.5} if active else {BOND:1.}
   parent={GOLD:1.} if active else {BOND:1.}
   row.update(gold_return20=gold,bond_return20=bond,active=bool(active))
  elif kind=="bank_broker_leadership":
   bank=compound(r,BANK);broker=compound(r,BROKER)
   selected=BROKER if broker>bank and broker>0 else BANK
   weights,parent={selected:1.},{BANK:1.}
   row.update(bank_return20=bank,broker_return20=broker,selected=selected)
  elif kind=="hk_cn_leadership":
   hk=compound(r,HK);cn=compound(r,CN)
   selected=HK if hk>cn and hk>0 else CN
   weights,parent={selected:1.},{CN:1.}
   row.update(hk_return20=hk,cn_return20=cn,selected=selected)
  elif kind=="commodity_metal_transmission":
   commodity=compound(r,COM);metal=compound(r,METAL);bond=compound(r,BOND)
   selected=METAL if commodity>bond and commodity>0 else BOND
   parent_code=METAL if metal>bond and metal>0 else BOND
   weights,parent={selected:1.},{parent_code:1.}
   row.update(commodity_return20=commodity,metal_return20=metal,bond_return20=bond,selected=selected,parent=parent_code)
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