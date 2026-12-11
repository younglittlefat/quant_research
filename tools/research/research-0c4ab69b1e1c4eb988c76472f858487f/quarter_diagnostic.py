"""Describe frozen selected source records; no new signals or accounts."""
from collections import Counter
from quant_research.adapters.storage import read_json,write_json
from study import OUT

def main():
    proof=read_json(OUT/'target-preflight.json')['FIRE70-02']['formation_states']
    rows={}
    for role,states in proof.items():
        negative=Counter();records=[];zero=totalnegative=0
        for state in states:
            for src in state['quarter_sources']:
                values=src['quarter_inputs'];end=src['end_date'];formation=state['formation']
                assert all(z['quarter_available']<=formation for z in values)
                zero+=src['quarter_negative_sum']==0;totalnegative+=src['quarter_sum']<0
                for z in values:
                    if z['quarter_fcf']<0:negative[z['end_date'][5:7]]+=1
                records.append({'formation':formation,'ts_code':src['ts_code'],'annual_asset_period':end,'total_assets_cny':src['total_assets'],
                  'latest_quarter':src['quarter_latest'],'latest_input_available':max(z['quarter_available'] for z in values),
                  'quarter_fcf_cny':[z['quarter_fcf'] for z in values],
                  'negative_sum_cny':src['quarter_negative_sum'],'four_quarter_sum_cny':src['quarter_sum']})
        rows[role]={'formed_stock_records':len(records),'zero_negative_quarter_sum_records':zero,'four_quarter_total_negative_records':totalnegative,
          'negative_quarter_counts_by_fiscal_month':dict(negative),'records':records}
    write_json(OUT/'analysis/FIRE70-02/quarter-source-diagnostic.json',{'scope':'Repeated frozen formation records, not independent companies; no new rankings, definitions or returns','roles':rows})
    print({r:{k:v for k,v in z.items() if k!='records'} for r,z in rows.items()},flush=True)

if __name__=='__main__':main()
