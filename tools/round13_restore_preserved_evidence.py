"""Recover exact missing report bytes from authenticated preservation rows.

Uses the existing maintenance reader's path/member checks. The manifest may
point at a different worktree's deduplicated pack; never infer the pack from
the manifest's directory. All outputs are new NAS files, with no registration.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import time

from maintenance.restore_retired_worktree_file import (
    ZSTD, archive_for_row, no_reparse_components, sha256_file)
from validate_round13_aer_preparation import read, reference, save
from quant_research.core.nas_paths import resolved_nas_unc


def recover(matches_path, root):
    started = time.perf_counter()
    assert resolved_nas_unc(root) is not None and not root.exists()
    matches_ref = reference(matches_path)
    matches = read(matches_ref)
    manifest = Path(matches['manifest'])
    manifest_receipt = read(reference(manifest.parent/'verified.json'))
    assert reference(manifest)==manifest_receipt['manifest_ref']
    groups, originals = {}, {}
    for entry in matches['found']:
        row, original = entry['preserved_member'], entry['original_ref']
        assert row['sha256']==original['sha256']
        assert Path(original['path']).parts[3:]==Path(row['relative_path']).parts
        archive = archive_for_row(manifest, row)
        receipt_ref = reference(archive.parent/'verified.json')
        receipt = read(receipt_ref)
        assert Path(receipt['archive_ref']['path'])==archive
        assert archive.stat().st_size==receipt['archive_ref']['bytes']
        assert receipt['readback']['every_member_SHA256_verified'] is True
        groups.setdefault(archive, dict(receipt_ref=receipt_ref,
            previous_archive_verification=receipt['archive_ref'], wanted={} ))['wanted'][row['sha256']] = row
        assert row['sha256'] not in originals
        originals[row['sha256']] = original
    root.mkdir(parents=True)
    (root/'executed-preserved-recovery.py').write_bytes(Path(__file__).read_bytes())
    no_reparse_components(root)
    recovered, pack_proofs = [], []
    for number, (archive, group) in enumerate(groups.items(), 1):
        wanted = dict(group['wanted'])
        assert all(not (root/digest).exists() for digest in wanted)
        with (root/f'decompressor-{number}.stderr.log').open('xb') as log:
            process = subprocess.Popen([str(ZSTD), '-d', '-c', '--no-progress', str(archive)],
                stdout=subprocess.PIPE, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                assert process.stdout is not None
                with tarfile.open(fileobj=process.stdout, mode='r|') as members:
                    for info in members:
                        if info.name not in wanted:
                            continue
                        row = wanted[info.name]
                        assert info.isfile() and info.size==row['bytes']
                        source = members.extractfile(info)
                        assert source is not None
                        target = root/info.name
                        digest, copied = hashlib.sha256(), 0
                        with source, target.open('xb') as out:
                            for chunk in iter(lambda: source.read(4*1024*1024), b''):
                                digest.update(chunk); out.write(chunk); copied += len(chunk)
                        assert copied==row['bytes'] and digest.hexdigest()==row['sha256']
                        assert sha256_file(target)==row['sha256']
                        recovered.append(dict(original_ref=originals[info.name],
                            source_ref=reference(target), preserved_member=row))
                        del wanted[info.name]
                        print(json.dumps(dict(recovered=len(recovered), expected=len(originals),
                            original_ref=originals[info.name], elapsed_seconds=time.perf_counter()-started),
                            ensure_ascii=False), flush=True)
                        if not wanted:
                            break
            finally:
                process.stdout.close()
                if process.poll() is None:
                    process.terminate()  # Same bounded member stop as the original maintenance reader.
                process.wait()
        assert not wanted, 'Preserved members missing; keep partial outputs and STOP'
        pack_proofs.append(dict(archive=str(archive),
            verification_receipt_ref=group['receipt_ref'],
            prior_archive_verification=group['previous_archive_verification'],
            fresh_full_pack_hash_measured=False, all_selected_members_current_SHA_and_bytes_exact=True))
    assert len(recovered)==len(originals)
    result = dict(schema='round13_original_preserved_evidence_byte_recovery',
        matches_ref=matches_ref, authenticated_manifest_ref=reference(manifest),
        rows=recovered, pack_proofs=pack_proofs,
        bytes=sum(r['source_ref']['bytes'] for r in recovered),
        original_refs_rewritten=0, local_outputs=0, production_SQL_writes=0,
        financial_calls=0, elapsed_seconds=time.perf_counter()-started)
    save(root/'recovered-originals.json', result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('rows', 'pack_proofs')},
        ensure_ascii=False), flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matches', type=Path, required=True)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    recover(args.matches, args.root)
