from common import *
import ast
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
import copy
for p in Path(__file__).parent.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p))
x=read_json(OUT/'input-formula-probe-v1.json');rows=copy.deepcopy(x['rows'])
def flip(s):return {'min':-s['max'],'max':-s['min'],'unique':s['unique']}
for r in rows:
    if r['key']=='own_state_variance_asymmetry'and not r['warmup']:r['score_stats']['parent']=flip(r['score_stats']['parent'])
    if r['key']=='central_return_kurtosis':
        r['score_stats']['risk']=copy.deepcopy(r['score_stats']['extra'])
        r['score_stats']['extra']=copy.deepcopy(r['score_stats']['control'])if r['warmup']else flip(r['score_stats']['control'])
write_json(OUT/'input-formula-control-summary-v2.json',{'rows':rows,'original_numerical_probe_ref':reference(OUT/'input-formula-probe-v1.json'),'policy_ref':reference(Path(__file__).with_name('policy.py')),'method':'reuseexactv1sourcevalues/unchangedcandidate/masks;03parent signs inverted to+Vpositive;05extra highvariance sign inversion ofcontrol,riskpreviousmaxstandardized extra;warmupallpaidyieldsame;no source replay/accounts/targets/rankings','AST_latest_private_scripts_passed':True,'targets_generated':False,'returns_observed':False})
names=['source-audit-v3.json','source-common-pool-v3.parquet','source-frame-v5.parquet','source-actions-v1.parquet','goodwill-source-audit-v1.json','asset-unit-ratios.json','input-formula-probe-v1.json','input-formula-control-summary-v2.json','source-native-documentation-v1.json','history-exact-originals.json','history-previous-campaign-originals-v2.json']
refs={n:reference(OUT/n)for n in names};refs.update({n:reference(Path(__file__).with_name(n))for n in ['sources.py','policy.py','study.py','common.py']});refs.update({'plan':reference(REPORT/'plan-draft-v2.md'),'source_efficiency':reference(REPORT/'receipts/source-efficiency-review.json'),'representative':reference(REPORT/'receipts/representative.json')})
write_json(REPORT/'receipts/direction-evidence-v2.json',{'refs':refs,'AST_latest_private_scripts_passed':True,'targets_generated':False,'returns_observed':False,'controls':'03candidate=-Vnegative+Vpositive, control=-Vnegative,parent=+Vpositive,extra=-Var onunion;05candidate=-m4/v²,control=-v,parent=-m4,extra=+v,risk=-maxabscentered/sqrtv','role_paths':{'FIRE78-01':26,'FIRE78-02':26,'FIRE78-03':26,'FIRE78-04':26,'FIRE78-05':31,'total':135},'bond_events':'nativeledger4 actualsignalfeature2:9/23 events inonly2025-12-19 formationwindow;12/26 events afterlastformation neverused; policyfixedbond25/15 actualbondreturns,source35/15bondproxyunused','v1_retention':'plan-draft-v1/policy-draft-v1/study-draft-v1 immutable originals;sourceaudit3/pool/probe1 notoverwritten;parentinitialcountcorrection retained byparent;nomask/algorithmchanges'})
print('v2 directionpacket',reference(REPORT/'receipts/direction-evidence-v2.json'),flush=True)
print('latestrefs',{k:v['sha256']for k,v in refs.items()if k in ['plan','sources.py','policy.py','study.py']},flush=True)
