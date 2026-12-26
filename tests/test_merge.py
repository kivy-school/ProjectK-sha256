from __future__ import annotations

from pathlib import Path

import pytest
from py_patcher import patch_source

from projectk import merge, patch_sets
from projectk.patch_sets import PatchSet, PatchSetError
from projectk.paths import patch_sets_root

ORIGINAL: str = '''
import os

LIMIT = 1


class Image:

    def save(self):
        if self._texture:
            return 1
        return 0


def pick(a):
    x = a
    return x
'''

FIRST: str = '''# cython: language_level=3
"""What the first set does."""
from py_patcher import *

LIMIT = 2


@merge
class Image:

    @modify
    def save():
        replace('self._texture', 'self.texture')
'''

SECOND: str = '''"""What the second set does."""
from py_patcher import *
import sys


@merge
class Image:

    def load(self):
        return sys.argv


@add
def more():
    return LIMIT
'''


def make_set(root: Path, name: str, kivy: str, files: dict[str, str]) -> PatchSet:
    folder = root / name
    for relative, text in files.items():
        path = folder / 'patches' / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    (folder / 'patchset.toml').write_text(
        'title = "{0}"\n[[patches]]\nkivy = "{1}"\nfolder = "patches"\n'
        '[cibuildwheel.environment]\n{2} = "1"\n'.format(
            name, kivy, name.upper()))
    return patch_sets.load(folder)


def test_joined_patches_say_what_both_say() -> None:
    joined = merge.join([('first', FIRST), ('second', SECOND)])
    patched = patch_source(ORIGINAL, joined)
    assert patched.startswith('# cython: language_level=3\n')
    assert 'LIMIT = 2' in patched
    assert 'if self.texture:' in patched
    assert 'def load(self):' in patched
    assert 'def more():' in patched
    assert 'import sys' in patched
    assert 'What the' not in patched


def test_one_part_is_left_as_it_is() -> None:
    assert merge.join([('first', FIRST)]) == FIRST


def test_a_file_one_set_adds_cannot_be_patched_by_another() -> None:
    adding = 'from py_patcher import *\nadd_file()\nVALUE = 1\n'
    with pytest.raises(PatchSetError, match='first adds this file'):
        merge.join([('first', adding), ('second', SECOND)])


def test_merge_writes_one_folder(tmp_path: Path) -> None:
    first = make_set(tmp_path / 'sets', 'first', '==2.3.*', {
        'kivy/a.py': FIRST, 'kivy/only_first.pyx': 'from py_patcher import *\n',
        'kivy/notes.txt': 'not a patch'})
    second = make_set(tmp_path / 'sets', 'second', '>=2.3.1', {
        'kivy/a.py': SECOND})
    merged = merge.merge([first, second], '2.3.2', tmp_path / 'out')
    assert [(file.path, file.sets) for file in merged.files] == [
        ('kivy/a.py', ['first', 'second']),
        ('kivy/only_first.pyx', ['first'])]
    assert not (tmp_path / 'out' / 'kivy' / 'notes.txt').exists()
    assert merged.cibuildwheel == {
        'environment': {'FIRST': '1', 'SECOND': '1'}}
    text = (tmp_path / 'out' / 'kivy' / 'a.py').read_text()
    assert 'def load(self):' in patch_source(ORIGINAL, text)


def test_a_set_without_patches_for_the_release_is_refused(
        tmp_path: Path) -> None:
    first = make_set(tmp_path, 'first', '==2.3.*', {'kivy/a.py': FIRST})
    assert patch_sets.select([first], ['first'], '2.3.0') == [first]
    with pytest.raises(PatchSetError, match='no patches for Kivy 3.0.0'):
        patch_sets.select([first], ['first'], '3.0.0')
    with pytest.raises(PatchSetError, match='no patch set other'):
        patch_sets.select([first], ['other'], '2.3.0')


def test_later_configuration_has_the_last_word() -> None:
    assert merge.merge_config(
        {'environment': {'A': '1', 'B': '1'}, 'skip': ['x'], 'build': 'a'},
        {'environment': {'B': '2'}, 'skip': ['x', 'y'], 'build': 'b'},
    ) == {'environment': {'A': '1', 'B': '2'}, 'skip': ['x', 'y'],
          'build': 'b'}


def test_kivy_vulkan_is_for_2_3_1_and_what_comes_after() -> None:
    sets = {patch_set.name: patch_set
            for patch_set in patch_sets.discover(patch_sets_root())}
    vulkan = sets['kivy-vulkan']
    for version in ('2.3.1', '2.3.2', '2.3.3', '2.4.0'):
        assert vulkan.folder_for(version) is not None
    for version in ('2.2.1', '2.3.0', '3.0.0'):
        assert vulkan.folder_for(version) is None
