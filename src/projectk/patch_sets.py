from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.version import InvalidVersion, Version

MANIFEST: str = 'patchset.toml'


class PatchSetError(Exception):
    pass


@dataclass(frozen=True)
class PatchFolder:
    # The releases of Kivy the patches in `path` are for.
    kivy: SpecifierSet
    path: Path


@dataclass(frozen=True)
class PatchSet:
    # The name of its folder in patch_set/.
    name: str
    title: str
    description: str
    folders: tuple[PatchFolder, ...]
    # What it adds to [tool.cibuildwheel] of the build.
    cibuildwheel: dict[str, Any]

    def folder_for(self, version: str) -> Path | None:
        try:
            wanted = Version(version)
        except InvalidVersion:
            return None
        for folder in self.folders:
            if folder.kivy.contains(wanted, prereleases=True):
                return folder.path
        return None

    @property
    def kivy(self) -> str:
        return ' || '.join(str(folder.kivy) for folder in self.folders)


def load(folder: Path) -> PatchSet:
    manifest = folder / MANIFEST
    try:
        with open(manifest, 'rb') as fd:
            data = tomllib.load(fd)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise PatchSetError('{}: {}'.format(manifest, error)) from None
    folders: list[PatchFolder] = []
    for entry in data.get('patches', []):
        try:
            kivy = SpecifierSet(entry['kivy'])
            path = folder / entry['folder']
        except (KeyError, TypeError, InvalidSpecifier) as error:
            raise PatchSetError(
                '{}: [[patches]] needs `kivy` and `folder` ({!r})'.format(
                    manifest, error)) from None
        if not path.is_dir():
            raise PatchSetError('{}: there is no {}'.format(manifest, path))
        folders.append(PatchFolder(kivy, path))
    if not folders:
        raise PatchSetError('{}: no [[patches]]'.format(manifest))
    return PatchSet(
        name=folder.name,
        title=str(data.get('title', folder.name)),
        description=str(data.get('description', '')),
        folders=tuple(folders),
        cibuildwheel=dict(data.get('cibuildwheel', {})))


def discover(root: Path) -> list[PatchSet]:
    if not root.is_dir():
        return []
    return [
        load(folder) for folder in sorted(root.iterdir())
        if (folder / MANIFEST).is_file()]


def select(
        available: list[PatchSet], names: list[str], version: str,
) -> list[PatchSet]:
    # The sets named, in the order they are named in, which is the order
    # they are merged in.
    by_name = {patch_set.name: patch_set for patch_set in available}
    chosen: list[PatchSet] = []
    for name in names:
        patch_set = by_name.get(name)
        if patch_set is None:
            raise PatchSetError('there is no patch set {}'.format(name))
        if patch_set.folder_for(version) is None:
            raise PatchSetError(
                '{} has no patches for Kivy {} (it has them for {})'.format(
                    name, version, patch_set.kivy))
        if patch_set not in chosen:
            chosen.append(patch_set)
    return chosen
