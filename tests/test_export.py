from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from importlib import metadata
from pathlib import Path
from typing import Any

import pytest

from projectk import cli, export, kivy_source, patch_sets
from projectk.export import ExportError
from projectk.kivy_source import Source
from projectk.patch_sets import PatchNode, PatchSetError

RELEASE: Source = Source('version', '2.3.2')

# kivy/a.py of a Kivy, and the patch for it.
ORIGINAL: str = '''LIMIT = 1


def pick(a):
    return a
'''

LIMIT: str = '''from py_patcher import *

LIMIT = 2
'''

PICK: str = '''from py_patcher import *


@modify
def pick():
    replace('a', 'a + LIMIT')
'''

GONE: str = '''from py_patcher import *
remove_file()
'''


def write(file: Path, text: str) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)


def make_tree(root: Path) -> list[PatchNode]:
    # limit   2.3.x: patches kivy/a.py, takes kivy/old.py out
    # pick    2.3.x: patches kivy/a.py
    # build/
    #   all   2.3.x: no file; a variable for every platform
    #   ios   2.3.x: no file; a variable for iOS, in the cache
    # later   3.x
    for name, files in (
            ('limit', {'kivy/a.py': LIMIT, 'kivy/old.py': GONE}),
            ('pick', {'kivy/a.py': PICK})):
        for relative, text in files.items():
            write(root / name / 'files' / relative, text)
        write(root / name / 'patchset.toml',
              '[[patches]]\nkivy = "==2.3.*"\nfolder = "files"\n')
    write(root / 'build' / 'patchset.toml', 'title = "Build"\n')
    write(root / 'build' / 'all' / 'patchset.toml',
          '[[patches]]\nkivy = "==2.3.*"\n'
          '[cibuildwheel.environment]\nUSE_SDL2 = "0"\n')
    write(root / 'build' / 'ios' / 'patchset.toml',
          '[[patches]]\nkivy = "==2.3.*"\n'
          '[cibuildwheel.ios]\narchs = "all"\n'
          '[cibuildwheel.ios.environment]\nDEPS = "{cache}/deps"\n')
    write(root / 'later' / 'patchset.toml', '[[patches]]\nkivy = ">=3.0"\n')
    return patch_sets.discover(root)


def files_in(folder: Path) -> list[str]:
    return sorted(path.relative_to(folder).as_posix()
                  for path in folder.rglob('*') if path.is_file())


def manifest(out: Path) -> dict[str, Any]:
    return tomllib.loads((out / export.MANIFEST).read_text())


def test_pypatcher_patches_kivy_with_an_export(tmp_path: Path) -> None:
    tree = make_tree(tmp_path / 'tree')
    out = tmp_path / 'out'
    done = export.export(RELEASE, '2.3.2', tree, ['pick', 'limit'], out)
    assert done.folder == out and done.version == '2.3.2'
    # In the order they are merged in, which is the tree's.
    assert done.patches == ['limit', 'pick']
    assert [file.line for file in done.files] == [
        'kivy/a.py  (limit + pick)', 'kivy/old.py  (limit)  removed']
    assert files_in(out) == [
        'export.toml', 'patch/kivy/a.py', 'patch/kivy/old.py']
    # As what patches Kivy later does it: with PyPatcher and the folder.
    kivy = tmp_path / 'kivy-source'
    write(kivy / 'kivy' / 'a.py', ORIGINAL)
    write(kivy / 'kivy' / 'old.py', 'OLD = 1\n')
    write(kivy / 'kivy' / 'other.py', 'OTHER = 1\n')
    patched = subprocess.run(
        [sys.executable, '-m', 'py_patcher', str(out / export.PATCH),
         str(kivy), '--in-place'], capture_output=True, text=True)
    assert patched.returncode == 0, patched.stderr
    assert files_in(kivy) == ['kivy/a.py', 'kivy/other.py']
    code = (kivy / 'kivy' / 'a.py').read_text()
    assert 'LIMIT = 2' in code and 'return a + LIMIT' in code


def test_an_export_says_what_it_is_of(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(export, 'pypatcher', lambda: 'py-patcher==1.2')
    tree = make_tree(tmp_path / 'tree')
    out = tmp_path / 'out'
    export.export(Source('branch', 'stable'), '2.3.2', tree, ['build'], out)
    assert manifest(out) == {
        'kivy': '2.3.2',
        'patches': ['build/all', 'build/ios'],
        'pypatcher': 'py-patcher==1.2',
        'source': {'kind': 'branch', 'value': 'stable'}}
    # What it is, is said above it, with how it is used.
    said = (out / export.MANIFEST).read_text()
    assert said.startswith('# Made by `projectk export`')
    assert 'python -m py_patcher <this folder>/patch' in said
    # A PyPatcher that cannot be named is not.
    monkeypatch.setattr(export, 'pypatcher', lambda: '')
    export.export(RELEASE, '2.3.2', tree, ['build'], out)
    assert 'pypatcher' not in manifest(out)
    # No folder of this machine is in what is kept.
    for name in files_in(out):
        assert str(tmp_path) not in (out / name).read_text()


def test_what_the_patches_add_to_the_build_is_beside_the_patch(
        tmp_path: Path) -> None:
    tree = make_tree(tmp_path / 'tree')
    out = tmp_path / 'out'
    done = export.export(RELEASE, '2.3.2', tree, ['build'], out)
    # No file of Kivy is patched: there is no patch.
    assert done.files == [] and done.configured
    assert files_in(out) == ['cibuildwheel.toml', 'export.toml']
    text = (out / export.CONFIG).read_text()
    config = tomllib.loads(text)['tool']['cibuildwheel']
    assert config['environment'] == {'USE_SDL2': '0'}
    # cibuildwheel takes the environment of a platform in place of the one
    # for all: each platform has all of its own. The cache is the folder of
    # whoever builds, and stays as the patch wrote it.
    assert config['ios'] == {
        'archs': 'all',
        'environment': {'USE_SDL2': '0', 'DEPS': '{cache}/deps'}}
    assert config['linux'] == {'environment': {'USE_SDL2': '0'}}
    assert '{cache} in it' in text
    # Patches that say nothing of the build: nothing is beside the patch.
    done = export.export(RELEASE, '2.3.2', tree, ['limit'], out)
    assert not done.configured
    assert files_in(out) == [
        'export.toml', 'patch/kivy/a.py', 'patch/kivy/old.py']


def test_an_export_takes_the_place_of_the_one_before_it_and_of_nothing_else(
        tmp_path: Path) -> None:
    tree = make_tree(tmp_path / 'tree')
    # A folder with something else in it is left alone.
    taken = tmp_path / 'taken'
    write(taken / 'notes.txt', 'mine')
    write(taken / 'patch' / 'kivy' / 'a.py', 'mine too')
    with pytest.raises(ExportError, match='is no export of this'):
        export.export(RELEASE, '2.3.2', tree, ['limit'], taken)
    assert files_in(taken) == ['notes.txt', 'patch/kivy/a.py']
    assert (taken / 'patch' / 'kivy' / 'a.py').read_text() == 'mine too'
    with pytest.raises(ExportError, match='is no folder'):
        export.export(RELEASE, '2.3.2', tree, ['limit'], taken / 'notes.txt')
    # An empty one is taken, and one that is not there is made.
    (tmp_path / 'empty').mkdir()
    export.export(RELEASE, '2.3.2', tree, ['limit'], tmp_path / 'empty')
    out = tmp_path / 'deep' / 'out'
    export.export(RELEASE, '2.3.2', tree, ['limit', 'build'], out)
    assert files_in(out) == [
        'cibuildwheel.toml', 'export.toml', 'patch/kivy/a.py',
        'patch/kivy/old.py']
    # The next one leaves nothing of it, and what else is kept there stays.
    write(out / 'README.md', 'how the wheels are built')
    export.export(RELEASE, '2.3.2', tree, ['pick'], out)
    assert files_in(out) == ['README.md', 'export.toml', 'patch/kivy/a.py']
    assert (out / 'patch' / 'kivy' / 'a.py').read_text() == PICK
    assert manifest(out)['patches'] == ['pick']


def test_what_cannot_be_exported_leaves_the_export_that_is_there(
        tmp_path: Path) -> None:
    tree = make_tree(tmp_path / 'tree')
    out = tmp_path / 'out'
    export.export(RELEASE, '2.3.2', tree, ['pick'], out)
    before = {name: (out / name).read_text() for name in files_in(out)}
    with pytest.raises(ExportError, match='no patch is named'):
        export.export(RELEASE, '2.3.2', tree, [], out)
    with pytest.raises(PatchSetError, match='later has no patches for Kivy'):
        export.export(RELEASE, '2.3.2', tree, ['pick', 'later'], out)
    # Two patches that do not go together: one takes the file out.
    write(tmp_path / 'tree' / 'pick' / 'files' / 'kivy' / 'old.py', LIMIT)
    with pytest.raises(PatchSetError, match='no other patch can change it'):
        export.export(RELEASE, '2.3.2', patch_sets.discover(
            tmp_path / 'tree'), ['limit', 'pick'], out)
    assert {name: (out / name).read_text()
            for name in files_in(out)} == before


class Installed:
    # A distribution as importlib.metadata finds it.
    version: str = '0.4'
    metadata: dict[str, str] = {'Name': 'py-patcher'}

    def __init__(self, origin: dict[str, Any] | None) -> None:
        self.origin: dict[str, Any] | None = origin

    def read_text(self, name: str) -> str | None:
        assert name == 'direct_url.json'
        return json.dumps(self.origin) if self.origin is not None else None


def test_the_pypatcher_of_an_export_is_the_one_it_is_made_with(
        monkeypatch: pytest.MonkeyPatch) -> None:
    def installed(origin: dict[str, Any] | None) -> str:
        monkeypatch.setattr(
            metadata, 'distribution', lambda name: Installed(origin))
        return export.pypatcher()

    def git(url: str) -> dict[str, Any]:
        return {'url': url, 'vcs_info': {
            'vcs': 'git', 'commit_id': 'abc123',
            'requested_revision': 'main'}}

    # From a repository: at the commit, whatever the branch comes to be.
    assert installed(git('https://github.com/Py-Swift/PyPatcher')) == \
        'py-patcher @ git+https://github.com/Py-Swift/PyPatcher@abc123'
    # What lets one into a repository is not kept.
    assert installed(git('https://someone:secret@example.org/p.git')) == \
        'py-patcher @ git+https://example.org/p.git@abc123'
    assert installed(git('https://secret@example.org/p.git')) == \
        'py-patcher @ git+https://example.org/p.git@abc123'
    assert installed(git('ssh://git@example.org/p.git')) == \
        'py-patcher @ git+ssh://git@example.org/p.git@abc123'
    # From an index, or from a folder of this machine, which is not said.
    assert installed(None) == 'py-patcher==0.4'
    assert installed({'url': 'file:///home/someone/PyPatcher',
                      'dir_info': {'editable': True}}) == 'py-patcher==0.4'

    def missing(name: str) -> Installed:
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, 'distribution', missing)
    assert export.pypatcher() == ''
    # The one this runs with can be named.
    monkeypatch.undo()
    assert export.pypatcher().startswith('py-patcher')


def test_a_release_is_taken_at_its_word(
        monkeypatch: pytest.MonkeyPatch) -> None:
    def opened(url: str, timeout: float) -> Any:
        raise AssertionError('nothing is asked for a release: ' + url)

    monkeypatch.setattr(kivy_source, '_open', opened)
    assert export.version_of(Source('version', '2.3.2')) == '2.3.2'
    assert export.version_of(Source('version', '2.4')) == '2.4'
    with pytest.raises(kivy_source.SourceError, match='too old'):
        export.version_of(Source('version', '2.3.0'))
    # A branch is what its version file says.
    monkeypatch.setattr(
        kivy_source, 'version_of', lambda source, released: '3.0.0.dev0')
    assert export.version_of(Source('branch', 'master')) == '3.0.0.dev0'


def test_the_command_exports_into_the_project_or_where_it_is_told(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project = tmp_path / 'project'
    project.mkdir()
    arguments = ['--project', str(project), 'export', '2.3.2']
    assert cli.main(arguments + ['--patch', 'kivy-vulkan']) == 0
    out = project / 'kivy-patch'
    # Nothing else is made in the project: nothing is built.
    assert [path.name for path in project.iterdir()] == ['kivy-patch']
    assert files_in(out) == [
        'cibuildwheel.toml', 'export.toml', 'patch/kivy/core/__init__.py',
        'patch/kivy/core/image/__init__.py']
    assert manifest(out)['patches'] == [
        'kivy-vulkan/external-providers', 'kivy-vulkan/image-save',
        'kivy-vulkan/no-sdl']
    said = capsys.readouterr().out
    assert 'kivy/core/__init__.py  (kivy-vulkan/external-providers)' in said
    assert '== exported to {}'.format(out) in said
    assert 'python -m py_patcher {} <source of Kivy> --in-place'.format(
        out / 'patch') in said
    # Where it is told.
    other = tmp_path / 'other'
    assert cli.main(arguments + [
        '--patch', 'kivy-vulkan/no-sdl', '--to', str(other)]) == 0
    assert files_in(other) == ['cibuildwheel.toml', 'export.toml']
    assert 'no file of Kivy is patched' in capsys.readouterr().out
    # What cannot be exported is said, and nothing is.
    assert cli.main(arguments + ['--to', str(tmp_path / 'none')]) == 1
    assert 'error: there is nothing to export' in capsys.readouterr().out
    assert cli.main([
        '--project', str(project), 'export', '3.0.0', '--patch',
        'kivy-vulkan', '--to', str(tmp_path / 'none')]) == 1
    assert 'no patches for Kivy 3.0.0' in capsys.readouterr().out
    assert cli.main(arguments + [
        '--patch', 'kivy-vulkan', '--to', str(project)]) == 1
    assert 'is no export of this' in capsys.readouterr().out
    assert not (tmp_path / 'none').exists()
