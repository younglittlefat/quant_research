import json
from pathlib import Path
import shutil
import subprocess
import sys
import pytest


SCRIPT=Path(__file__).resolve().parents[1]/'tools'/'Manage-ResearchTemporary.ps1'


def invoke(workspace, action, *extra):
    shell=shutil.which('pwsh')
    if sys.platform!='win32' or not shell: pytest.skip('native Windows lifecycle acceptance')
    return subprocess.run([shell,'-NoProfile','-NonInteractive','-File',str(SCRIPT),
        '-Action',action,'-Workspace',str(workspace),'-Owner','fixture',*map(str,extra)],capture_output=True,text=True,encoding='utf-8')


def test_owned_temporary_lifecycle_and_protected_material(tmp_path):
    created=invoke(tmp_path,'Create'); assert created.returncode==0,created.stderr
    root=Path(json.loads(created.stdout)['root']);(root/'test-output.txt').write_text('regenerable')
    inspected=invoke(tmp_path,'Inspect','-Root',root,'-ProtectedPath',root/'test-output.txt')
    assert json.loads(inspected.stdout)['status']=='blocked'
    rejected=invoke(tmp_path,'Clean','-Root',root)
    assert rejected.returncode!=0 and root.exists()
    cleaned=invoke(tmp_path,'Clean','-Root',root,'-Verified')
    assert json.loads(cleaned.stdout)['status']=='cleaned' and not root.exists()
    outside=invoke(tmp_path,'Inspect','-Root',tmp_path)
    assert outside.returncode!=0


def test_unowned_directory_is_never_adopted(tmp_path):
    root=tmp_path/'artifacts'/'formal';root.mkdir(parents=True);(root/'evidence').write_text('preserve')
    rejected=invoke(tmp_path,'Clean','-Root',root,'-Verified')
    assert rejected.returncode!=0 and (root/'evidence').read_text()=='preserve'


def test_junction_is_not_followed_or_deleted_by_recursive_cleanup(tmp_path):
    created=invoke(tmp_path,'Create');root=Path(json.loads(created.stdout)['root'])
    target=tmp_path/'protected';target.mkdir();sentinel=target/'sentinel';sentinel.write_text('preserve')
    helper=tmp_path/'junction.ps1'
    helper.write_text('param([string]$Workspace,[string]$Link,[string]$Target,[switch]$Detach)\n'
        '$ErrorActionPreference="Stop"\n'
        '$scope=[IO.Path]::GetFullPath($Workspace)+[IO.Path]::DirectorySeparatorChar\n'
        'foreach($p in @($Link,$Target)){if(-not [IO.Path]::GetFullPath($p).StartsWith($scope)){throw "outside fixture"}}\n'
        'if($Detach){Remove-Item -LiteralPath $Link -Force}else{New-Item -ItemType Junction -Path $Link -Target $Target | Out-Null}\n',encoding='utf-8')
    command=[shutil.which('pwsh'),'-NoProfile','-File',str(helper),'-Workspace',str(tmp_path),'-Link',str(root/'link'),'-Target',str(target)]
    subprocess.run(command,check=True,capture_output=True)
    blocked=invoke(tmp_path,'Clean','-Root',root,'-Verified')
    assert json.loads(blocked.stdout)['status']=='blocked' and sentinel.read_text()=='preserve'
    subprocess.run([*command,'-Detach'],check=True,capture_output=True)
    cleaned=invoke(tmp_path,'Clean','-Root',root,'-Verified')
    assert json.loads(cleaned.stdout)['status']=='cleaned' and sentinel.read_text()=='preserve'
