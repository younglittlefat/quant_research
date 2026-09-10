"""Explicit historical execution from the archived wheel (invoke with python -S)."""
from pathlib import Path
import hashlib
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def activate(evidence_root=ROOT):
    if not sys.flags.no_site:
        raise RuntimeError('Historical replay must use python -S; editable imports are forbidden')
    wheel = Path(evidence_root) / 'dist/quant_research-0.1.0-py3-none-any.whl'
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    if digest != '8c5d61502769f69fad90b454d6ec3e1222a23bd2952a701612e7f1894d38485e':
        raise RuntimeError('Unexpected historical wheel')
    package = ROOT / 'artifacts/verification/packages' / digest
    package.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(package)
    sys.path.insert(0, str(ROOT / '.venv/Lib/site-packages'))
    sys.path.insert(0, str(package))
    import quant_research
    assert Path(quant_research.__file__).is_relative_to(package)
    return wheel, package
