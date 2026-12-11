from common import *
import shutil,py_compile,re,json
shutil.copyfile(CODE/'provider.py',ART/'provider-pre-freeze-v1.py');s=(CODE/'provider.py').read_text(encoding='utf8').replace("'version':1,'signal_start'","'version':2,'signal_start'");(CODE/'provider.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'test_boundaries.py').read_text(encoding='utf-8-sig').replace('assert P.gold_fraction(.04,.01,0)==.8','assert np.isclose(P.gold_fraction(.04,.01,0),.8)');(CODE/'test_boundaries_v2.py').write_text(s,encoding='utf8',newline='\n')
write_json(ART/'pre-freeze-qa-failure.json',{'stage':'boundary QA before freeze/accounts','original_test_ref':ref(CODE/'test_boundaries.py'),'original_provider_ref':ref(ART/'provider-pre-freeze-v1.py'),'failure':'GMV float exact equality 0.7999999999999999 != 0.8; 1failed2passed; preserved original source, corrected numerical tolerance in v2','provider_version_fix':'father read public implementation: participation requires version2; no prior provider prepare or account attempted','account_attempts':0})
for p in [CODE/'provider.py',CODE/'analyze.py',CODE/'mechanism_audit.py',CODE/'test_boundaries_v2.py']:
 assert not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]',p.read_text(encoding='utf8'));py_compile.compile(str(p),cfile=str(ART/(p.stem+'.freeze-ready.pyc')),doraise=True)
print('control scan/compile passed; version2 fixed; old test retained')
