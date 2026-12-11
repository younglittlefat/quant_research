"""Verify exposed same-cohort simple-carrier historical strong references."""
from pathlib import Path
import re
import shutil
import sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import file_hash,read_json,write_json
from quant_research.continuity import session
history=ART/'history-originals'
old_red=ROOT/'reports/research-159ec417706143a3af219664fa9a9c41/candidates/AER233-01/review.md'
red_copy=history/'AER233/reports__research-159ec417706143a3af219664fa9a9c41__candidates__AER233-01__review.md'
assert old_red.is_file()
if not red_copy.exists():
    shutil.copyfile(old_red,red_copy)
assert file_hash(old_red)==file_hash(red_copy)
old_bond=history/'AER230/reports__research-0df4abb9548a4e4192b90a07c4f0f467__candidates__AER230-03__review.md'
assert old_bond.is_file()
window='正式同cohort：2021-07-01—2023-12-29，609个交易日，5万元空仓起账'
def roles(path):
    content=path.read_text(encoding='utf-8')
    assert window in content and '普通5bps/T+1，成本20bps/T+1，延迟5bps/T+2' in content
    out={}
    for scenario in ('normal','cost','delay'):
        line=next(x for x in content.splitlines() if x.startswith('|'+scenario+'/matched|'))
        cells=line.strip('|').split('|')
        out[scenario]=float(cells[1].replace('%',''))/100
        base=next(x for x in content.splitlines() if x.startswith('|'+scenario+'/deployed|'))
        base_return=float(base.strip('|').split('|')[1].replace('%',''))/100
        assert abs(base_return-{'normal':.00624,'cost':-.05155,'delay':.01518}[scenario])<1e-10
    return out
red=roles(red_copy);bond=roles(old_bond)
assert [round(x*100,3) for x in red.values()]==[.982,-.901,-1.379]
assert [round(x*100,3) for x in bond.values()]==[2.912,2.437,3.248]
refs={'fixed_dividend_historical':session.reference(red_copy),'fixed_ten_year_historical':session.reference(old_bond)}
native=read_json(ART/'candidates/AER235-04/evaluation/development-review.json')
native_red={s:native['roles']['matched:'+s]['metrics']['annual_return'] for s in ('normal','cost','delay')}
for scenario in ('normal','cost','delay'):
    assert abs(native_red[scenario]-red[scenario])<.000005
refs['fixed_dividend_current_native']=session.reference(ART/'candidates/AER235-04/evaluation/development-review.json')
comparisons=[]
for item,control,values in [('AER235-01','fixed_dividend',native_red),
                            ('AER235-02-R2','fixed_ten_year',bond),
                            ('AER235-05','fixed_dividend',native_red)]:
    review=read_json(ART/'candidates'/item/'evaluation/development-review.json')
    candidate={s:review['roles']['information:'+s]['metrics']['annual_return'] for s in ('normal','cost','delay')}
    gaps={s:100*(candidate[s]-values[s]) for s in candidate}
    comparisons.append({'item_id':item,'strong_reference':control,'candidate':candidate,
                        'strong_reference_return':values,'gap_pp':gaps,
                        'reference_basis':'current_AER235_04_native_matched' if control=='fixed_dividend' else 'historical_AER230_03_matched',
                        'candidate_review_ref':session.reference(ART/'candidates'/item/'evaluation/development-review.json')})
write_json(ART/'historical-strong-references.json',{'source_refs':refs,'same_cohort_capital_execution_from_original_reviews':True,
    'actual_base_annual_returns_match':True,'fixed_red_reproduced_by_current_AER235_04_native_matched':True,
    'comparisons':comparisons,
    'scope':'Historical cross-round references are descriptive, not preregistered fourth roles for AER235-01/02/05. AER235-04 independently has current native fixed-dividend matched.'})
lines=['# AER235：固定载体历史强参照核对','',
 '两份原报告均明示2021-07-01至2023-12-29的609日、5万元空仓、100股整手、最低5元佣金及普通5bps/T+1、20bps/T+1、5bps/T+2；其真实Base三情景年化与本轮完全一致。AER233-01固定红利的三项数值也与本轮AER235-04原生固定红利matched在三位小数内一致。红利栏采用本轮04原生matched未四舍五入值，旧原文核同三位小数；十年债栏采用历史原文三位小数值。下表是已暴露窗口的跨轮或跨候选描述性强参照，不能冒充AER235-01/02/05冻结的额外原生资格控制。','',
 '|本轮候选|简单参照|候选年化 普通/20bps/T+2|参照年化 普通/20bps/T+2|候选减参照 pp|','|---|---|---|---|---|']
for row in comparisons:
    c=row['candidate'];v=row['strong_reference_return'];g=row['gap_pp']
    fmt=lambda vals,scale:' / '.join(f'{vals[s]*scale:+.3f}' for s in ('normal','cost','delay'))
    label='固定全红利510880' if row['strong_reference']=='fixed_dividend' else '固定全十年国债511260'
    lines.append(f"|{row['item_id']}|{label}|{fmt(c,100)}%|{fmt(v,100)}%|{fmt(g,1)}|")
lines+=['',
 'AER235-02-R2相对AER232-02频繁切换父的正差伴随17对191笔成交和显著费用节约，但对固定全十年债三情景均落后；一次由十年切五年的路径不能区分迟滞信号与长期持有五年/十年债的机会成本。AER235-01红利替代现金未明显降低现金、增加费用且红利贡献为负；AER235-05相对自身价格控制虽为正，却明显落后固定红利，两者均不能把相关优势解释为路径信息。',
 '原历史目标artifact字节不可直接比对；AER235-01/02必要父仅在当前保留源用原冻结provider重放核同26,796目标格。固定参照报告为同口径历史证据，不能替代新独立样本、首发PIT、开盘容量或统计功效验证。',
 '',f"固定红利原报告SHA256：{refs['fixed_dividend_historical']['sha256']}。固定十年债原报告SHA256：{refs['fixed_ten_year_historical']['sha256']}。"]
(REPORT/'historical-strong-references.md').write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
print({'rows':[(x['item_id'],{k:round(v,3) for k,v in x['gap_pp'].items()}) for x in comparisons]})
