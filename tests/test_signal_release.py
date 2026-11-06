"""Committed provenance is checked against actual bytes, with scoped dirty files."""
import os
from pathlib import Path
import subprocess

import pytest

from quant_research_signal_runtime.release import freeze_release, verify_release


def repository(tmp_path, monkeypatch):
    root = tmp_path/'repository'
    root.mkdir()
    count = int(os.environ.get('GIT_CONFIG_COUNT', '0'))
    monkeypatch.setenv('GIT_CONFIG_COUNT', str(count+1))
    monkeypatch.setenv('GIT_CONFIG_KEY_'+str(count), 'safe.directory')
    monkeypatch.setenv('GIT_CONFIG_VALUE_'+str(count), root.resolve().as_posix())
    def git(*args):
        return subprocess.run(['git', '-C', str(root), *args], check=True, capture_output=True,
                              creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    git('init')
    git('config', 'user.name', 'Engineering Fixture')
    git('config', 'user.email', 'fixture@example.invalid')
    source = root/'source.py'
    source.write_text('def score(value):\n    return value * 2\n', encoding='utf-8')
    (root/'notes.md').write_text('fixture', encoding='utf-8')
    git('add', 'source.py', 'notes.md')
    git('commit', '-m', 'Freeze fixture')
    return root, source


def test_committed_closure_accepts_unrelated_edits_and_exact_frozen_copy(tmp_path, monkeypatch):
    root, source = repository(tmp_path, monkeypatch)
    release = freeze_release(root, [source])
    (root/'notes.md').write_text('unrelated edit', encoding='utf-8')
    assert verify_release(release, root, required_paths=[source])['verified_files'] == 1
    assert verify_release(release, root, entry_file=source)['verified_files'] == 1
    (root/'uncommitted_driver.py').write_text('pass\n', encoding='utf-8')
    with pytest.raises(ValueError, match='formal entry'):
        verify_release(release, root, entry_file=root/'uncommitted_driver.py')
    frozen = tmp_path/'frozen.py'
    frozen.write_bytes(source.read_bytes())
    source.write_text('unrelated current checkout version\n', encoding='utf-8')
    assert verify_release(release, root, frozen_sources={'source.py': frozen})['verified_files'] == 1


def test_dirty_executable_and_untracked_source_are_rejected(tmp_path, monkeypatch):
    root, source = repository(tmp_path, monkeypatch)
    source.write_text('def score(value):\n    return value * 3\n', encoding='utf-8')
    with pytest.raises(ValueError, match='uncommitted'):
        freeze_release(root, [source])
    untracked = root/'new.py'
    untracked.write_text('pass\n', encoding='utf-8')
    with pytest.raises(ValueError, match='absent from Git'):
        freeze_release(root, [untracked])


def test_frozen_corruption_false_provenance_and_omission_are_rejected(tmp_path, monkeypatch):
    root, source = repository(tmp_path, monkeypatch)
    release = freeze_release(root, [source])
    frozen = tmp_path/'frozen.py'
    frozen.write_bytes(source.read_bytes()+b'\n')
    with pytest.raises(ValueError, match='differs from committed release'):
        verify_release(release, root, frozen_sources={'source.py': frozen})
    with pytest.raises(ValueError, match='omits runtime'):
        verify_release(release, root, required_paths=[root/'missing.py'])
    release['files']['source.py']['git_blob'] = '0'*40
    with pytest.raises(ValueError, match='committed provenance'):
        verify_release(release, root)
