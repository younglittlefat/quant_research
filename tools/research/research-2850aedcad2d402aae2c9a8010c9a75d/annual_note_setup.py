from common import *
p=CODE/'enhance_analysis_v2.py';s=p.read_text(encoding='utf8');n="a['risk_and_regimes']+=' 全cohort按实际日历年净复合收益";start=s.index(n);end=s.index("\na['decision']",start) if "\na['decision']" in s[start:] else -1
anchor="gaps=[v['roles']['information:'";pos=s.index(anchor)
s=s[:pos]+'''yg={y:v['roles']['information:normal']['annual_regimes'][y]-v['roles']['matched:normal']['annual_regimes'][y] for y in v['roles']['information:normal']['annual_regimes']};bestyear=max(yg,key=yg.get);worstyear=min(yg,key=yg.get);a['risk_and_regimes']+=' 普通候选对matched年度净复合收益差（各年不可相加成全cohort年化差）：'+','.join(y+'='+f'{z*100:+.3f}pp' for y,z in yg.items())+'；最大增量在'+bestyear+'、最差在'+worstyear+'，'+('各年均正但仍是曝光历史。' if all(x>0 for x in yg.values()) else '有负年/零年，不能称跨阶段稳健。')
'''+s[pos:];p.write_text(s,encoding='utf8',newline='\n');print('annual concentration explanation uses existing account data only')
