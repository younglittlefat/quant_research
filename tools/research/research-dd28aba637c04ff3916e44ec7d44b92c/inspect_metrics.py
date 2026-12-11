"""Print compact native economic figures for one completed FIRE63 item."""
import argparse
import json
from quant_research.adapters.storage import read_json
from study import OUT


def main(item):
    m=read_json(OUT/'analysis'/item/'metrics.json')
    roles={r['role']:r for r in m['roles']}
    keep=('candidate','control','parent','reverse','base:candidate',
          'candidate_withdrawal','candidate_withdrawal_cost','control_withdrawal',
          'parent_withdrawal','base:candidate_withdrawal')
    result={'item':item,'roles':{k:{field:roles[k][field] for field in
               ('annual_return','annual_volatility','max_drawdown','total_wealth_cny',
                'terminal_nav_cny','cost_cny','trade_fee_cny','dividend_tax_cny',
                'exposure_mean','cash_mean','filled_orders','reserve_breaches','forced_sales')}
                                for k in keep},
            'cash_bridges':{c['role']:{k:c[k] for k in
               ('cash_paid_cny','tax_paid_cny','net_paid_coverage','withdrawals_cny',
                'bridge_residual_cny')} for c in m['cash_bridges']},
            'comparison_gaps':{k:{scenario:v['annual_return_gap'] for scenario,v in v.items()}
                               for k,v in m['comparisons'].items()},
            'yearly_base_gap':[{k:r[k] for k in ('year','annual_return_gap')}
                                for r in m['yearly']['base:candidate']],
            'attribution_candidate':m['attribution']['candidate'],
            'parent_pnl_difference':m['contribution_differences']['parent'],
            'exposures':m['exposures'],
            'cash_concentration':m['cash_concentration'],
            'qualification':m['qualification']}
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('item');args=parser.parse_args();main(args.item)
