"""Read already-frozen selections to disclose sample-count and source confounds."""
from common import *
import argparse,pandas as pd
from quant_research.adapters.storage import read_json,write_json
def main(item):
    z=read_json(OUT/'target-preflight.json')[item];rows=[]
    fields=['entropy_pair_count','conditional_entropy','unconditional_entropy','persistence_fraction','industry_partial_beta','industry_univariate_beta','broad_univariate_beta','zero_return_fraction','prior64_balance_total_assets']
    for role,states in z['formation_states'].items():
        for state in states:
            if state['warmup']:continue
            t=pd.DataFrame(state['selected_source']);numeric={}
            for c in fields:
                if c in t:numeric[c]={'min':float(t[c].min()),'mean':float(t[c].mean()),'max':float(t[c].max())}
            rows.append({'role':role,'formation':state['formation'],'pool':state['source_pool'],'selected_count':len(t),'industry_counts':t.industry.value_counts().to_dict(),'source_numeric':numeric})
    write_json(OUT/'analysis'/item/'selected-source-counts.json',{'item':item,'rows':rows,'scope':'Actual frozen selections and exact fields; count differences may bias pluginentropy, are not controlled away. Zero-fraction ties are code/industry choices. No return, target or account regeneration.'})
    print(item,'frozen selected-source diagnostics',len(rows),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)
