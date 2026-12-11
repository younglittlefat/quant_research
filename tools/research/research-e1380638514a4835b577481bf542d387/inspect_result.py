"""Read completed native accounts for human interpretation; never replay."""
import argparse
import json
from pathlib import Path
from types import ModuleType
from quant_research.adapters.storage import RunStore,read_json
from quant_research.continuity.contracts import require,verify_ref
from quant_research.core.evaluation import metrics
from workflow import context,trial_name


def main(workspace,model):
    root,out,report,ledger=context(workspace)
    t=ledger.status()['state']['trials'][trial_name(model)]
    require(t['status']=='completed','not completed')
    p=verify_ref(t['evaluation_ref'],root);r=read_json(p)
    books=read_json(p.parent/'accounts.json')['accounts'];store=RunStore(p.parent)
    code=root/'tools/trend_review.py';a=ModuleType('attribute_readonly');a.__file__=str(code);exec(compile(code.read_bytes(),str(code),'exec'),a.__dict__)
    rows=[];attrs={}
    for role,row in books.items():
        tables=store.load_account(row['account_id'],row['identity'],required=True)[0]
        d=tables['daily_equity'].daily_return
        nav=tables['daily_account'].set_index('trade_date').reported_nav
        gross=tables['positions'].groupby('trade_date').market_value.sum().reindex(nav.index,fill_value=0).div(nav)
        rows.append({'role':role,**metrics(d),'gross':float(gross.mean()),'fees':float(tables['fills'].cost.sum()),'fills':int(tables['fills'].status.eq('filled').sum())})
        if role.endswith(':normal'):attrs[role]=a.attribute(tables)[0]
    print(json.dumps({'trial_id':t['trial_id'],'rows':rows,'comparisons':r['comparisons'],'qualification':r['qualification'],'attrs':attrs},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);p.add_argument('--model',required=True);a=p.parse_args();main(a.workspace,a.model)
