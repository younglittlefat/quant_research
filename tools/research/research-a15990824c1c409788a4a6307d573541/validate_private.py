"""Final narrowly scoped syntax and eight meaningful private research regressions."""
import py_compile
import subprocess
import sys
from common import *
l=ledger()
with session.session_scope(l) as timer,timer.stage('private_code_validation'):
    files=sorted(Path(__file__).parent.glob('*.py'))
    bad=[(str(p),i,ord(c)) for p in files for i,c in enumerate(p.read_text(encoding='utf8')) if ord(c)<32 and ord(c) not in (9,10,13)]
    assert not bad,bad
    for p in files:py_compile.compile(str(p),doraise=True)
    test=Path(__file__).with_name('test_study.py')
    result=subprocess.run([sys.executable,'-m','pytest',str(test),'-q'],cwd=ROOT,capture_output=True,text=True,encoding='utf8')
    assert result.returncode==0,result.stdout+result.stderr
    assert '8 passed' in result.stdout
    body={'control_character_scan':'passed','py_compile':'passed','python_files':len(files),'python_executable':sys.executable,'pytest_returncode':result.returncode,'pytest_output':result.stdout,'unique_private_test_count':8,'reruns_do_not_add_test_count':True,'public_fix_tests':'77 unique tests executed by parent; not rerun or added to private count','code_refs':[session.reference(p) for p in files]}
    freeze(REPORT/'receipts/validation.json',body)
    print({k:v for k,v in body.items() if k!='code_refs'})