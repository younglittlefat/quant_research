"""Preserve registered reviews and create exact role-semantics corrections."""
from quant_research.adapters.storage import read_json, write_json
from study_v2 import REPORT

NEAR = '由正向候选逐只替换的同池同业规模/ADV/beta匹配近邻参照'
REPL = {
 'FIRE50-03': {
  'mechanism': [('同一现金分配历史主题的直接父', NEAR)],
  'findings': [('直接父3.205%', '匹配近邻参照3.205%'), ('相对父', '相对近邻参照'), ('对父', '对近邻参照')],
  'risk': [('父1084394元', '匹配近邻参照1084394元')],
  'controls': [('直接父保留旧现金历史排序', 'parent角色是'+NEAR+'，并非旧现金历史策略')],
  'minimum_evidence': [('同名年度参与、直接父及真实Base', '同池年度参与控制、同池匹配近邻参照及真实Base')],
 },
 'FIRE50-04': {
  'mechanism': [('直接父保留既有经营现金主题', 'parent角色是'+NEAR+'，并非既有经营现金策略')],
  'findings': [('直接父4.445%', '匹配近邻参照4.445%'), ('相对父', '相对近邻参照')],
  'risk': [('父19.675%', '近邻参照19.675%'), ('父1123556元', '近邻参照1123556元')],
  'controls': [('直接父在这些情景均胜候选', '匹配近邻参照在这些情景均胜候选')],
  'decision': [('两年现金生产率下限在本窗没有改善直接父的净收益、回撤和双费提款财富；停止这一加长观察窗变体',
                '已检验的相邻两财政年CFO/资产取较低值规则在本窗没有改善匹配近邻参照的净收益、回撤和双费提款财富；关闭这一精确定义，不推及其他观察窗定义')],
  'minimum_evidence': [('单年控制、直接父和Base', '单年控制、同池匹配近邻参照和Base')],
 },
 'FIRE50-05': {
  'mechanism': [('直接父保留原资产负债质量主题', 'parent角色是'+NEAR+'，并非旧资产负债质量策略')],
  'findings': [('直接父-0.230%', '匹配近邻参照-0.230%'), ('相对父', '相对近邻参照'), ('对父', '对近邻参照')],
  'risk': [('父19.319%', '近邻参照19.319%')],
  'controls': [('直接父给出历史主题机会成本', '匹配近邻参照检验正向候选相对相似但不同股票的表现；没有本轮历史父策略对照')],
 },
}

for item, changes in REPL.items():
    p=REPORT/'candidates'/item
    notes=read_json(p/'judgment.json')
    for field, pairs in changes.items():
        for old,new in pairs:
            assert notes[field].count(old)>=1, (item,field,old)
            notes[field]=notes[field].replace(old,new)
    # The original economic review and judgment are immutable historical evidence.
    assert all(not any(x in notes[field] for x in ['直接父','相对父','对父','同名年度参与']) for field in notes)
    write_json(p/'judgment-role-corrected.json',notes)
    print(item,'judgment role mapping corrected')
