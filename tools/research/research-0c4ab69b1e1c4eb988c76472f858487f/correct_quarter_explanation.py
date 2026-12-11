"""Link parent denominator clarification; original files/accounts stay untouched."""
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from study import REPORT,OUT
from review import PARENT_ROLES

folder=REPORT/'candidates/FIRE70-02';old=folder/'judgment.json';n=read_json(old)
n['controls']=n['controls'].replace('同原始准入、同四连续季共同池、同年度资产分母及同残差系统比较总额、弱年度和最弱季',
 '同原始准入、同四连续季共同池及同残差系统。candidate/control/extra三季度特征共用最新已知年度资产；弱两年FCF父保持min(FCF_t/assets_t,FCF_t−1/assets_t−1)，各年自己的资产分母，是直接历史强控而非精确同分母消融')
n['risk']+=' 普通与双费的1次强卖均在2022-08-01、当日提款3333.3333元；收盘现金89686.96/91110.47元是强卖后的余额，breach=false、unmet=0不否认资金压力（父只读原账核实，未重算）。'
write_json(folder/'judgment-corrected.json',n)
m=read_json(folder/'metrics-summary.json');m['diagnostic_parent_role']=PARENT_ROLES['quarter_cash_deficit'];write_json(folder/'metrics-summary-corrected.json',m)
write_json(folder/'explanation-correction.json',{'kind':'explanation_only_correction','original_report':reference(folder/'review.md'),'original_judgment':reference(old),
 'original_metrics_summary':reference(folder/'metrics-summary.json'),'corrected_judgment':reference(folder/'judgment-corrected.json'),
 'corrected_metrics_summary':reference(folder/'metrics-summary-corrected.json'),
 'changes':['Three quarterly roles share latest known annual denominator; weak-two-year parent retains each annual denominator, not exact denominator ablation','Add parent-confirmed actual forced-sale date and post-sale closing cash'],
 'accounts_replayed':0,'frozen_original_paths_unchanged':True})
print('02 denominator explanation correction linked, originals/accounts untouched',flush=True)
