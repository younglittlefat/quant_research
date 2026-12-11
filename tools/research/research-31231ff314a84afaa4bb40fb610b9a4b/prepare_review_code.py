from common import *
import ast
path=ROOT/'tools/research'/RUN/'review.py'
text=(ROOT/'tools/research/research-4f336a16ee924bf885421c11ba8b3b7d/review.py').read_text(encoding='utf-8').replace('research-4f336a16ee924bf885421c11ba8b3b7d',RUN).replace('FIRE75','FIRE76')
start=text.index('PARENT_ROLES=');end=text.index('\nfrom paths',start)
text=text[:start]+'''PARENT_ROLES=dict(zip(policy.KEYS,[
 '自身低原值方差；control同mask低beta、extra自身偏度',
 '少数股东部分实付负值/上年资产；control混合实付P/上年资产',
 '负三个列示营运调节W/上年资产；control间接CFO、extra同表NP',
 '负递延税负债调节绝对值/上年资产；control税资产调节绝对值负值、extra直接CFO',
 '负取得业务净现金支付/上年资产；control直接CFO、extraCFO扣购建实付']))
ROLE_LEAD=dict(zip(policy.KEYS,[
 '自身与留一peer同有效mask中心化的混合三阶矩；共同二次幅度同时包括上涨/下跌，仍含beta×peer三阶矩。',
 '混合利润/股利/利息实付扣子公司少数股东利润股利；剩余仍非母公司普通股股息或现金上划。',
 '间接CFO扣有符号存货减少、经营性应收减少、经营性应付增加；只去三个列示部分，非完整营运资本/可分配现金。',
 '递延税资产减少与负债增加有符号净和低幅度，异号相抵可能主导；非毛幅度或低税务不确定性。',
 '直接CFO扣取得子公司及其他业务净支付，负净支付保留；不扣处置流入，不是完整FCF或并购价值。']))
''' + text[end:]
ast.parse(text);path.write_text(text,encoding='utf-8');print('FIRE76 review source adapted/AST checked; no returns or targets',flush=True)
