from __future__ import annotations

import re
from pathlib import Path

import py_patcher
import pytest
from py_patcher import patch_source

from projectk import builds, merge, patch_sets
from projectk.builds import BuildError
from projectk.patch_sets import PatchNode, PatchSetError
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
"""What the first patch does."""
from py_patcher import *

LIMIT = 2


@merge
class Image:

    @modify
    def save():
        replace('self._texture', 'self.texture')
'''

SECOND: str = '''"""What the second patch does."""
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


def write_patch(
        folder: Path, kivy: str, files: dict[str, str] | None = None,
) -> None:
    # A patch: a leaf of the tree. Without files it changes only the build.
    folder.mkdir(parents=True, exist_ok=True)
    for relative, text in (files or {}).items():
        path = folder / 'patches' / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    (folder / 'patchset.toml').write_text(
        'title = "{0}"\n[[patches]]\nkivy = "{1}"\n{2}'
        '[cibuildwheel.environment]\n{3} = "1"\n'.format(
            folder.name, kivy, 'folder = "patches"\n' if files else '',
            folder.name.upper()))


def write_group(folder: Path, configuration: str = '') -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'patchset.toml').write_text(
        'title = "{}"\n{}'.format(folder.name, configuration))


def make_patch(
        root: Path, name: str, kivy: str, files: dict[str, str],
) -> PatchNode:
    write_patch(root / name, kivy, files)
    return patch_sets.load(root / name, name)


def make_tree(root: Path) -> list[PatchNode]:
    # kind/
    #   first       2.3.x, patches kivy/a.py
    #   deeper/
    #     second    2.3.1 and later, patches kivy/a.py
    #     build     3.x, no files
    # alone         2.3.x
    write_group(root / 'kind', '[cibuildwheel.environment]\nKIND = "1"\n')
    write_patch(root / 'kind' / 'first', '==2.3.*', {'kivy/a.py': FIRST})
    write_group(root / 'kind' / 'deeper')
    write_patch(root / 'kind' / 'deeper' / 'second', '>=2.3.1,<3.0',
                {'kivy/a.py': SECOND})
    write_patch(root / 'kind' / 'deeper' / 'build', '>=3.0')
    write_patch(root / 'alone', '==2.3.*', {'kivy/b.py': FIRST})
    return patch_sets.discover(root)


def names(patches: list[PatchNode]) -> list[str]:
    return [patch.name for patch in patches]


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


def test_a_file_one_patch_adds_cannot_be_changed_by_another() -> None:
    adding = 'from py_patcher import *\nadd_file()\nVALUE = 1\n'
    with pytest.raises(PatchSetError, match='first adds this file'):
        merge.join([('first', adding), ('second', SECOND)])


def test_a_file_one_patch_removes_cannot_be_changed_by_another() -> None:
    removing = 'from py_patcher import *\nremove_file()\n'
    with pytest.raises(PatchSetError, match='first removes this file'):
        merge.join([('first', removing), ('second', SECOND)])
    with pytest.raises(PatchSetError, match='second removes this file'):
        merge.join([('first', FIRST), ('second', removing)])


def test_what_a_patch_does_to_a_file_is_said(tmp_path: Path) -> None:
    # As PyPatcher reads it: add_file() and remove_file() at the top level
    # are about the whole file, under any name py_patcher is imported by.
    patch = make_patch(tmp_path / 'tree', 'first', '==2.3.*', {
        'kivy/a.py': FIRST,
        'kivy/new.pyx': 'from py_patcher import *\nadd_file()\nVALUE = 1\n',
        'kivy/old.py': 'import py_patcher as p\n\np.remove_file()\n',
        'kivy/kept.py': 'def remove_file():\n    remove_file()\n'})
    merged = merge.merge([patch], '2.3.2', tmp_path / 'out')
    assert {file.path: file.change for file in merged.files} == {
        'kivy/a.py': 'patched', 'kivy/new.pyx': 'added',
        'kivy/old.py': 'removed', 'kivy/kept.py': 'patched'}


def test_a_file_is_taken_out_by_a_pypatcher_that_knows_how(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # One that does not would read remove_file() as code of the file.
    removing = merge.Merged(tmp_path, [
        merge.MergedFile('kivy/a.py', ['first'], 'removed')])
    monkeypatch.setattr(py_patcher, '__all__', ['add_file'])
    with pytest.raises(BuildError, match='first takes kivy/a.py out of Kivy'):
        builds.cannot_remove(removing)
    builds.cannot_remove(merge.Merged(tmp_path, [
        merge.MergedFile('kivy/a.py', ['first'], 'added')]))
    monkeypatch.setattr(py_patcher, '__all__', ['add_file', 'remove_file'])
    builds.cannot_remove(removing)


def test_merge_writes_one_folder(tmp_path: Path) -> None:
    first = make_patch(tmp_path / 'tree', 'first', '==2.3.*', {
        'kivy/a.py': FIRST, 'kivy/only_first.pyx': 'from py_patcher import *\n',
        'kivy/notes.txt': 'not a patch'})
    second = make_patch(tmp_path / 'tree', 'second', '>=2.3.1', {
        'kivy/a.py': SECOND})
    merged = merge.merge([first, second], '2.3.2', tmp_path / 'out')
    assert [(file.path, file.patches) for file in merged.files] == [
        ('kivy/a.py', ['first', 'second']),
        ('kivy/only_first.pyx', ['first'])]
    assert not (tmp_path / 'out' / 'kivy' / 'notes.txt').exists()
    assert merged.cibuildwheel == {
        'environment': {'FIRST': '1', 'SECOND': '1'}}
    text = (tmp_path / 'out' / 'kivy' / 'a.py').read_text()
    assert 'def load(self):' in patch_source(ORIGINAL, text)


def test_a_patch_that_is_not_for_the_release_is_refused(
        tmp_path: Path) -> None:
    first = make_patch(tmp_path, 'first', '==2.3.*', {'kivy/a.py': FIRST})
    assert patch_sets.select([first], ['first'], '2.3.0') == [first]
    with pytest.raises(PatchSetError, match='no patches for Kivy 3.0.0'):
        patch_sets.select([first], ['first'], '3.0.0')
    with pytest.raises(PatchSetError, match='no patch other'):
        patch_sets.select([first], ['other'], '2.3.0')


def test_the_tree_is_groups_above_patches(tmp_path: Path) -> None:
    tree = make_tree(tmp_path)
    assert names(tree) == ['alone', 'kind']
    kind = tree[1]
    assert kind.is_group and not tree[0].is_group
    assert names(list(kind.children)) == ['kind/deeper', 'kind/first']
    assert names(list(kind.leaves())) == [
        'kind/deeper/build', 'kind/deeper/second', 'kind/first']
    # What a group adds to the build, the patches under it add.
    second = kind.children[0].children[1]
    assert second.cibuildwheel == {
        'environment': {'KIND': '1', 'SECOND': '1'}}
    assert tree[0].cibuildwheel == {'environment': {'ALONE': '1'}}
    # A patch without files is for its releases all the same.
    build = kind.children[0].children[0]
    assert build.is_for('3.0.0') and build.folder_for('3.0.0') is None


def test_a_group_stands_for_its_patches_for_the_release(
        tmp_path: Path) -> None:
    tree = make_tree(tmp_path)
    assert names(patch_sets.select(tree, ['kind'], '2.3.2')) == [
        'kind/deeper/second', 'kind/first']
    assert names(patch_sets.select(tree, ['kind'], '2.3.0')) == ['kind/first']
    assert names(patch_sets.select(tree, ['kind'], '3.0.0')) == [
        'kind/deeper/build']
    # The order is the tree's, however they are named.
    assert names(patch_sets.select(
        tree, ['kind/first', 'alone', 'kind/deeper'], '2.3.2')) == [
            'alone', 'kind/deeper/second', 'kind/first']
    with pytest.raises(PatchSetError, match='kind has no patches for Kivy 2'):
        patch_sets.select(tree, ['kind'], '2.2.0')
    with pytest.raises(PatchSetError, match='it is for'):
        patch_sets.select(tree, ['kind/deeper/second'], '2.3.0')


def test_a_patch_without_files_only_changes_the_build(tmp_path: Path) -> None:
    tree = make_tree(tmp_path / 'tree')
    chosen = patch_sets.select(tree, ['kind/deeper'], '3.0.0')
    merged = merge.merge(chosen, '3.0.0', tmp_path / 'out')
    assert merged.files == []
    assert merged.cibuildwheel == {
        'environment': {'KIND': '1', 'BUILD': '1'}}


def test_a_manifest_is_a_group_or_a_patch(tmp_path: Path) -> None:
    write_group(tmp_path / 'empty')
    with pytest.raises(PatchSetError, match='neither'):
        patch_sets.discover(tmp_path)
    write_patch(tmp_path / 'empty' / 'under', '==2.3.*')
    assert names(patch_sets.discover(tmp_path)) == ['empty']
    (tmp_path / 'empty' / 'patchset.toml').write_text(
        '[[patches]]\nkivy = "==2.3.*"\n')
    with pytest.raises(PatchSetError, match='no \\[\\[patches\\]\\] of its own'):
        patch_sets.discover(tmp_path)


def test_later_configuration_has_the_last_word() -> None:
    assert merge.merge_config(
        {'environment': {'A': '1', 'B': '1'}, 'skip': ['x'], 'build': 'a'},
        {'environment': {'B': '2'}, 'skip': ['x', 'y'], 'build': 'b'},
    ) == {'environment': {'A': '1', 'B': '2'}, 'skip': ['x', 'y'],
          'build': 'b'}


def test_the_version_of_a_source_is_read_from_its_version_file() -> None:
    from projectk.kivy_source import read_version
    parts = 'MAJOR = 2\nMINOR = 3\nMICRO = 1\nRELEASE = {}\n' \
        "__version__ = '%d.%d.%d' % (MAJOR, MINOR, MICRO)\n" \
        "if not RELEASE:\n    __version__ += '{}'\n"
    assert read_version(parts.format('True', '')) == '2.3.1'
    assert read_version(parts.format('False', '.dev0')) == '2.3.1.dev0'
    assert read_version(parts.format('False', 'rc2')) == '2.3.1rc2'
    assert read_version("__version__ = '2.2.0'\n") == '2.2.0'


def test_kivy_vulkan_is_for_2_3_1_and_what_comes_after() -> None:
    tree = patch_sets.discover(patch_sets_root())
    vulkan = {node.name: node for node in tree}['kivy-vulkan']
    assert names(list(vulkan.leaves())) == [
        'kivy-vulkan/external-providers', 'kivy-vulkan/image-save',
        'kivy-vulkan/no-sdl']
    for patch in vulkan.leaves():
        for version in ('2.3.1', '2.3.2', '2.3.3', '2.4.0'):
            assert patch.is_for(version), (patch.name, version)
        # Not what is on the way to Kivy 3 either: master.
        for version in ('2.2.1', '2.3.0', '3.0.0.dev0', '3.0.0'):
            assert not patch.is_for(version), (patch.name, version)
    # The whole of it is one file of patches and a build without SDL.
    assert names(patch_sets.select(tree, ['kivy-vulkan'], '2.3.2')) == names(
        list(vulkan.leaves()))


def test_the_builder_and_the_parser_are_built_for_the_releases_they_fit(
        tmp_path: Path) -> None:
    tree = patch_sets.discover(patch_sets_root())
    cython = {node.name: node for node in tree}['cython-lang']
    assert not cython.is_group
    # Whole files of Kivy 2.3.2 take the place of Kivy's own: for it, for
    # 2.3.1, which has the same builder, and for no release after them.
    for version in ('2.3.1', '2.3.2'):
        assert cython.is_for(version), version
    for version in ('2.3.0', '2.3.3', '2.4.0', '3.0.0.dev0'):
        assert not cython.is_for(version), version
    assert cython.folder_for('2.3.1') == cython.folder_for('2.3.2')
    merged = merge.merge([cython], '2.3.2', tmp_path / 'patch')
    assert [(file.path, file.change) for file in merged.files] == [
        ('kivy/lang/builder.py', 'removed'),
        ('kivy/lang/builder.pyi', 'added'),
        ('kivy/lang/builder.pyx', 'added'),
        ('kivy/lang/parser.py', 'removed'),
        ('kivy/lang/parser.pyi', 'added'),
        ('kivy/lang/parser.pyx', 'added'),
        ('setup.py', 'patched')]
    assert merged.cibuildwheel == {}
    folder = cython.folder_for('2.3.2')
    assert folder is not None
    for name in ('builder', 'parser'):
        # What the module says of itself is in the stub, and nowhere in
        # what is built.
        built = (folder / 'kivy' / 'lang' / (name + '.pyx')).read_text()
        assert re.search(r'''(?m)^\s*('{3}|"{3})''', built) is None, name
        stub = (folder / 'kivy' / 'lang' / (name + '.pyi')).read_text()
        assert "'''\n{}\n======\n".format(name.capitalize()) in stub
    # With mobile-support, which patches setup.py too: both say their own.
    both = merge.merge(patch_sets.select(
        tree, ['cython-lang', 'mobile-support'], '2.3.2'), '2.3.2',
        tmp_path / 'both')
    setup = {file.path: file for file in both.files}['setup.py']
    assert setup.patches == ['cython-lang', 'mobile-support/wheels']
    assert setup.change == 'patched'


def test_mobile_support_builds_ios_and_android_with_cibuildwheel(
        tmp_path: Path) -> None:
    tree = patch_sets.discover(patch_sets_root())
    mobile = {node.name: node for node in tree}['mobile-support']
    assert names(list(mobile.leaves())) == ['mobile-support/wheels']
    wheels = next(mobile.leaves())
    for version in ('2.3.1', '2.3.2', '2.3.3', '2.4.0'):
        assert wheels.is_for(version), version
    # Kivy 3 is built with SDL3, and in another way.
    for version in ('2.3.0', '3.0.0.dev0', '3.0.0'):
        assert not wheels.is_for(version), version
    merged = merge.merge([wheels], '2.3.2', tmp_path / 'patch')
    assert [file.path for file in merged.files] == [
        'setup.py', 'tools/build_mobile_dependencies.py',
        'tools/repair_mobile_wheel.py']
    for platform in ('ios', 'android'):
        table = merged.cibuildwheel[platform]
        # Every arch: the phone, and the simulator or the emulator.
        assert table['archs'] == 'all'
        assert 'build_mobile_dependencies.py" ' + platform \
            in table['before-all']
        assert 'repair_mobile_wheel.py' in table['repair-wheel-command']
        assert table['environment']['KIVY_DEPS_ROOT'].startswith('{cache}/')
    # With kivy-vulkan: both say something about the build, each its own.
    both = merge.merge(patch_sets.select(
        tree, ['kivy-vulkan', 'mobile-support'], '2.3.2'), '2.3.2',
        tmp_path / 'both')
    assert both.cibuildwheel['environment']['USE_SDL2'] == '0'
    assert both.cibuildwheel['ios']['archs'] == 'all'
    # Which is for iOS and Android as well: the tools of the patch build
    # and add nothing then.
    for platform in ('ios', 'android'):
        assert 'USE_SDL2' not in both.cibuildwheel[platform]['environment']
