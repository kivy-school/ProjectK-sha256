from __future__ import annotations

import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.version import InvalidVersion, Version

# What makes a folder under patch_set/ a part of the tree.
MANIFEST: str = 'patchset.toml'


class PatchSetError(Exception):
    pass


@dataclass(frozen=True)
class PatchFolder:
    # The releases of Kivy this is for.
    kivy: SpecifierSet
    # The same, as the manifest says it.
    text: str
    # The patch files for them, laid out as Kivy's source is; None for a
    # patch that changes only how Kivy is built.
    path: Path | None


@dataclass(frozen=True)
class PatchNode:
    # patch_set/ is a tree. A group is a kind of patches: it has the folders
    # under it that have a manifest. A patch is a leaf: it says what it does
    # to which releases of Kivy.

    # Its folder, from patch_set/: `kivy-vulkan/external-providers`.
    name: str
    title: str
    description: str
    # A patch: what it has for which releases.
    folders: tuple[PatchFolder, ...]
    # A group: what is under it, in the order it is merged in.
    children: tuple[PatchNode, ...]
    # What it adds to [tool.cibuildwheel] of the build, with what the
    # groups it is in add.
    cibuildwheel: dict[str, Any]

    @property
    def is_group(self) -> bool:
        return bool(self.children)

    def _folder(self, version: str) -> PatchFolder | None:
        try:
            wanted = Version(version)
        except InvalidVersion:
            return None
        for folder in self.folders:
            if folder.kivy.contains(wanted, prereleases=True):
                return folder
        return None

    def is_for(self, version: str) -> bool:
        return self._folder(version) is not None

    def folder_for(self, version: str) -> Path | None:
        folder = self._folder(version)
        return folder.path if folder is not None else None

    @property
    def kivy(self) -> str:
        return ' || '.join(folder.text for folder in self.folders)

    def leaves(self) -> Iterator[PatchNode]:
        # The patches of the subtree, in the order they are merged in.
        if not self.children:
            yield self
        for child in self.children:
            yield from child.leaves()


def load(
        folder: Path, name: str, inherited: dict[str, Any] | None = None,
) -> PatchNode:
    from .merge import merge_config

    manifest = folder / MANIFEST
    try:
        with open(manifest, 'rb') as fd:
            data = tomllib.load(fd)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise PatchSetError('{}: {}'.format(manifest, error)) from None
    configuration = merge_config(
        inherited or {}, dict(data.get('cibuildwheel', {})))

    folders: list[PatchFolder] = []
    for entry in data.get('patches', []):
        try:
            kivy = SpecifierSet(entry['kivy'])
        except (KeyError, TypeError, InvalidSpecifier) as error:
            raise PatchSetError(
                '{}: [[patches]] needs `kivy`, the releases it is for '
                '({!r})'.format(manifest, error)) from None
        path = folder / entry['folder'] if 'folder' in entry else None
        if path is not None and not path.is_dir():
            raise PatchSetError('{}: there is no {}'.format(manifest, path))
        folders.append(PatchFolder(kivy, str(entry['kivy']), path))
    children = tuple(
        load(child, '{}/{}'.format(name, child.name), configuration)
        for child in sorted(folder.iterdir())
        if (child / MANIFEST).is_file())
    if folders and children:
        raise PatchSetError(
            '{}: a group of patches has no [[patches]] of its own'.format(
                manifest))
    if not folders and not children:
        raise PatchSetError(
            '{}: neither [[patches]] nor a folder with patches in '
            'it'.format(manifest))
    return PatchNode(
        name=name,
        title=str(data.get('title', folder.name)),
        description=str(data.get('description', '')),
        folders=tuple(folders),
        children=children,
        cibuildwheel=configuration)


def discover(root: Path) -> list[PatchNode]:
    if not root.is_dir():
        return []
    return [
        load(folder, folder.name) for folder in sorted(root.iterdir())
        if (folder / MANIFEST).is_file()]


def _named(tree: list[PatchNode], name: str) -> PatchNode:
    def find(nodes: tuple[PatchNode, ...] | list[PatchNode]) -> PatchNode | None:
        for node in nodes:
            if node.name == name:
                return node
            # A name is the folders down to it: one branch can have it.
            if name.startswith(node.name + '/'):
                return find(node.children)
        return None

    node = find(tree)
    if node is None:
        raise PatchSetError('there is no patch {}'.format(name))
    return node


def _in_order(tree: list[PatchNode], wanted: set[str]) -> list[PatchNode]:
    # In the order of the tree, which is the order they are merged in.
    return [leaf for top in tree for leaf in top.leaves()
            if leaf.name in wanted]


def select(
        tree: list[PatchNode], names: list[str], version: str,
) -> list[PatchNode]:
    # The patches that are named, in the order they are merged in. The name
    # of a group stands for the patches under it that are for this Kivy. A
    # patch named itself has to be for it.
    wanted: set[str] = set()
    for name in names:
        node = _named(tree, name)
        fitting = [leaf.name for leaf in node.leaves()
                   if leaf.is_for(version)]
        if not fitting:
            raise PatchSetError(
                '{} has no patches for Kivy {}{}'.format(
                    name, version,
                    '' if node.is_group else
                    ' (it is for {})'.format(node.kivy)))
        wanted.update(fitting)
    return _in_order(tree, wanted)


def fitting(
        tree: list[PatchNode], names: list[str], version: str,
) -> list[PatchNode]:
    # As select(), but what is not for this Kivy is left out and not
    # refused: for showing what a pick comes to while the Kivy is changed.
    wanted: set[str] = {
        leaf.name for name in names for leaf in _named(tree, name).leaves()
        if leaf.is_for(version)}
    return _in_order(tree, wanted)
