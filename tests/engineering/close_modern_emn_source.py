"""Restore the exact EMN release used by original SignalEMN provider gates."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path, PurePosixPath
import subprocess
import tarfile

from close_modern_aer_catalog import reference, write


def freeze_emn_source(execution, inventory, cache):
    from quant_research.adapters.storage import read_json
    from quant_research.continuity.contracts import verify_ref
    from quant_research.core.experiment import canonical_hash
    from quant_research_signal_runtime.release import _committed_files

    workspace = execution['workspace']
    request = read_json(verify_ref(execution['request_ref'], workspace))
    entry = request['providers']['candidate']
    packet = read_json(verify_ref(entry['config']['packet_ref'], workspace))
    release = packet['source_release']
    fingerprint = canonical_hash(release)
    if fingerprint in cache:
        return cache[fingerprint]
    repository = Path(__file__).resolve().parents[2]
    stage = inventory / 'modern-equity-preflight-v2' / 'frozen-emn' / fingerprint
    stage.mkdir(parents=True, exist_ok=True)
    receipt_path = stage / 'source.json'
    if receipt_path.is_file():
        value = read_json(receipt_path)
        if value['release'] != release or value['archived_runtime'] != packet['runtime']:
            raise ValueError('Existing EMN release stage differs')
        cache[fingerprint] = reference(receipt_path)
        return cache[fingerprint]
    names = list(release['files'])
    committed = _committed_files(repository, release['commit'], names)

    def stage_file(name, raw):
        relative = PurePosixPath(name)
        if relative.is_absolute() or '..' in relative.parts or relative.parts[0] != 'src':
            raise ValueError('Invalid original EMN release path')
        output = stage / name
        output.parent.mkdir(parents=True, exist_ok=True)
        if not output.is_file():
            with output.open('xb') as stream:
                stream.write(raw)
        if output.read_bytes() != raw:
            raise ValueError(f'Staged EMN source changed: {name}')
        return reference(output)

    refs = {}
    for name, meta in release['files'].items():
        blob, raw = committed[name]
        if blob != meta['git_blob']:
            raise ValueError(f'Historical EMN Git source differs: {name}')
        lf = raw.replace(b'\r\n', b'\n')
        for content in (raw, lf, lf.replace(b'\n', b'\r\n')):
            if len(content) == meta['bytes'] and sha256(content).hexdigest() == meta['sha256']:
                refs[name] = stage_file(name, content)
                break
        else:
            raise ValueError(f'Historical EMN execution bytes unavailable: {name}')
    inventory_bytes = subprocess.check_output(['git', '-C', str(repository), 'archive', '--format=tar',
        release['commit'], 'src/quant_research'], creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    with tarfile.open(fileobj=BytesIO(inventory_bytes), mode='r:') as source:
        for member in source:
            if member.isfile() and member.name not in refs:
                refs[member.name] = stage_file(member.name, source.extractfile(member).read())
    write(receipt_path, {'schema': 'historical_emn_committed_source_v1', 'release': release,
                         'archived_runtime': packet['runtime'], 'files': refs, 'source_root': str(stage)})
    cache[fingerprint] = reference(receipt_path)
    return cache[fingerprint]
