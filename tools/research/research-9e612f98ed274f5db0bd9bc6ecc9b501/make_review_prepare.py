"""Adapt only the inspected original book-aggregation function, no conclusions."""
from common import *
import ast
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
prior=ROOT/'tools/research/research-8f71cf0e948e4323b0b41952c98a1ba6/review.py';source=prior.read_text(encoding='utf-8');tree=ast.parse(source)
fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='prepare');body=ast.get_source_segment(source,fn)
body=body.replace("'gross_control':by.get('gross'),",'').replace("'fire51_qualification'","'fire78_qualification'")
header='''"""FIRE78 actual native book metrics; no strategy execution or economic conclusions."""
import argparse,importlib.util,json
from importlib.machinery import SourceFileLoader
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics,paired_metrics
from study import ROOT,RUN,OUT,REPORT,TITLES,CLASS,ledger,policy,normal_roles
from paths import result_path,account_cache
KEY_BY_ITEM={f'FIRE78-{i:02}':k for i,k in enumerate(policy.KEYS,1)}
PARENT_ROLES=dict(zip(policy.KEYS,['同股票greedy但债参考为0','先前恰上限条件发生比例','正收益前状态的后一期正总体方差+Vpositive','同CFO/准确上年资产','同中心四阶未标准化低原值-m4']))
def pct(v):return f'{100*v:.3f}%'
'''
dest=Path(__file__).with_name('review_prepare.py');dest.write_text(header+'\n'+body+"\n\nif __name__=='__main__':\n p=argparse.ArgumentParser();p.add_argument('item');prepare(p.parse_args().item)\n",encoding='utf-8');ast.parse(dest.read_text(encoding='utf-8'))
write_json(OUT/'review-prepare-adaptation.json',{'source_ref':reference(prior),'new_ref':reference(dest),'only_reused':'actual sourcefunctionprepare orderfee/tax cashbridge contribution exposure/yearly metrics/qualificationfunction identity; noFIRE77conclusions; newtitles/roles/IDs fromcurrentstudy;frozenaccount-only','accounts_read':False,'AST_passed':True})
print('actualbookaggregation adapted',flush=True)
