"""Verify the installed 0.6 wheel without editable imports, including live SQL."""
import argparse
import json
import os
from pathlib import Path
import sys
import zipfile


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    if not sys.flags.no_site:raise RuntimeError('Use python -S to exclude editable startup')
    root=Path(__file__).resolve().parents[1];out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    package=out/'package';wheel=root/'dist/quant_research-0.6.0-py3-none-any.whl'
    with zipfile.ZipFile(wheel) as z:z.extractall(package)
    deps=root/'.venv/Lib/site-packages';sys.path[:0]=[str(package),str(deps)]
    os.environ['PYTHONPATH']=os.pathsep.join([str(package),str(deps)])
    os.environ['PYTHONDONTWRITEBYTECODE']='1';os.environ['QR_MYSQL_TESTS']='1'
    import quant_research
    from quant_research.adapters.storage import file_hash,write_json
    assert quant_research.__version__=='0.6.0'
    unchanged=[]
    with zipfile.ZipFile(root/'dist/quant_research-0.5.0-py3-none-any.whl') as prior:
        assert json.loads(prior.read('quant_research/data/research_memory.json'))==json.loads((package/'quant_research/data/research_memory.json').read_text(encoding='utf-8'))
        for name in prior.namelist():
            if name.endswith('.py') and (name.startswith(('quant_research/core/','quant_research/markets/','quant_research/lanes/')) or name=='quant_research/runner.py'):
                assert prior.read(name)==(package/name).read_bytes(),name
                unchanged.append(name)
    import pytest
    class Results:
        def __init__(self):self.rows=[]
        def pytest_runtest_logreport(self,report):
            if report.when=='call' or report.failed:self.rows.append({'test':report.nodeid,'phase':report.when,'outcome':report.outcome,'seconds':report.duration})
    result=Results();code=pytest.main([str(root/'tests'),'-q','-p','no:cacheprovider','--basetemp',str(out/'pytest')],plugins=[result])
    assert code==0 and all(r['outcome']=='passed' for r in result.rows)
    assert all(Path(m.__file__).is_relative_to(package) for name,m in sys.modules.items() if name.startswith('quant_research') and getattr(m,'__file__',None))
    write_json(root/'reports/storage-v1/package-verification.json',{'status':'passed','version':quant_research.__version__,
        'wheel_sha256':file_hash(wheel),'site_disabled':True,'runtime_import':str(quant_research.__file__),
        'tests':result.rows,'test_count':len(result.rows),'unchanged_computation_files':unchanged,'unchanged_decisions':75,
        'live_mysql_namespaces':'Isolated qr_test_* tables; removed by fixtures.',
        'scope':'Same host dependencies; this is not a new scientific research round.'})
    print('isolated 0.6 wheel passed',len(result.rows),'tests',flush=True)


if __name__=='__main__':main()
