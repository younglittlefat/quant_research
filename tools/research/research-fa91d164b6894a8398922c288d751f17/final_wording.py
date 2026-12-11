from common import *
D=read_json(ART/'draft-definitions-v2.json')
for d in D['definitions']:
 for k,v in list(d.items()):
  if isinstance(v,str):d[k]=v.replace('否则医药','否则医疗').replace('全国余额','沪深合计余额').replace('钢铁与医药','钢铁与医疗')
write_json(ART/'draft-definitions-v2.json',D)
p=REPORT/'plan-draft-v2.md';s=p.read_text(encoding='utf8').replace('否则医药','否则医疗').replace('全国余额','沪深合计余额').replace('钢铁与医药','钢铁与医疗');p.write_text(s,encoding='utf8',newline='\n')
import py_compile
for n in ('freeze.py','probe.py'):py_compile.compile(str(CODE/n),cfile=str(ART/'qa-before-first-account'/(n+'.pyc')),doraise=True)
