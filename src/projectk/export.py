from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import tomli_w
from packaging.version import Version

from . import builds, kivy_source, merge, patch_sets
from .kivy_source import Source
from .patch_sets import PatchNode
from .paths import shown
from .settings import Settings

# What makes a folder an export, and says what it is an export of.
MANIFEST: str = 'export.toml'
# The patch files, laid out as Kivy's source is: what PyPatcher takes.
PATCH: str = 'patch'
# What the patches add to the build, as cibuildwheel reads it.
CONFIG: str = 'cibuildwheel.toml'

ABOUT: str = '''\
# Made by `projectk export`: the patches named below, as the one patch they
# come to for this Kivy.
#
# `{patch}` is a folder of patch files for PyPatcher, laid out as the source
# of Kivy is. It patches a source of this Kivy before its wheels are built:
#
#     python -m py_patcher <this folder>/{patch} <source of Kivy> --in-place
#
# `{config}` is there when the patches change how Kivy is built.
# `pypatcher` is the PyPatcher this is made with, as pip is told to install it.

'''

ABOUT_CONFIG: str = '''\
# What the patches add to [tool.cibuildwheel] of a build of this Kivy. Where
# a value has {cache} in it, that stands for a folder that stays from build
# to build.

'''


class ExportError(Exception):
    pass


@dataclass(frozen=True)
class Exported:
    folder: Path
    # The Kivy it is for.
    version: str
    # The patches it is made of, in the order they are merged in.
    patches: list[str]
    files: list[merge.MergedFile]
    # Whether the patches add to the build: there is a CONFIG.
    configured: bool


def version_of(source: Source) -> str:
    # The Kivy a source is. A release is taken at its word, so nothing is
    # asked of PyPI: the patches go by the number alone. A branch or a
    # commit is looked up.
    source.check()
    if source.kind == 'version':
        return str(Version(source.value))
    return kivy_source.version_of(source, [])


def _bare(url: str) -> str:
    # Without the name and the password a URL can have in it: what is
    # written here is kept in a repository. `git@` of ssh is no secret.
    parts = urlsplit(url)
    if parts.username == 'git' and parts.password is None:
        return url
    return urlunsplit(parts._replace(netloc=parts.netloc.rpartition('@')[2]))


def pypatcher() -> str:
    # The PyPatcher this runs with, as pip is told to install it: the patch
    # is in the words that one knows. Nothing when it cannot be said.
    try:
        found = metadata.distribution('py-patcher')
        origin = json.loads(found.read_text('direct_url.json') or '{}')
    except (metadata.PackageNotFoundError, ValueError):
        return ''
    name: str = found.metadata['Name']
    vcs = origin.get('vcs_info', {})
    # From a repository: at the commit it is of. A folder of this machine is
    # not said.
    if origin.get('url') and vcs.get('vcs') and vcs.get('commit_id'):
        return '{} @ {}+{}@{}'.format(
            name, vcs['vcs'], _bare(origin['url']), vcs['commit_id'])
    return '{}=={}'.format(name, found.version)


def _check(out: Path) -> None:
    # An export takes the place of the one before it, and of nothing else.
    if not out.exists():
        return
    if not out.is_dir():
        raise ExportError('{} is no folder'.format(shown(out)))
    if not (out / MANIFEST).is_file() and any(out.iterdir()):
        raise ExportError(
            '{} has files in it and is no export of this: name a new folder '
            'or an empty one'.format(shown(out)))


def export(
        source: Source, version: str, tree: list[PatchNode],
        names: list[str], out: Path,
) -> Exported:
    # The named patches as the one patch they come to for this Kivy, in a
    # folder that needs nothing else of this: PyPatcher patches a source of
    # Kivy with it, anywhere. What the patches add to the build is beside
    # it. What a project has set for its own builds is no part of it.
    chosen = patch_sets.select(tree, names, version)
    if not chosen:
        raise ExportError('there is nothing to export: no patch is named')
    _check(out)
    with tempfile.TemporaryDirectory() as scratch:
        # Merged first: when the patches do not go together, the export
        # that is there stays as it is.
        merged = merge.merge(chosen, version, Path(scratch) / PATCH)
        builds.cannot_remove(merged)
        # As cibuildwheel reads it: each platform with all of its
        # environment.
        added = builds.layered([merged.cibuildwheel], Settings())
        manifest: dict[str, Any] = {
            'kivy': version,
            'patches': [patch.name for patch in chosen],
        }
        patcher = pypatcher()
        if patcher:
            manifest['pypatcher'] = patcher
        manifest['source'] = {'kind': source.kind, 'value': source.value}
        try:
            out.mkdir(parents=True, exist_ok=True)
            # The manifest first: what is under way is an export already,
            # and the next one takes its place.
            (out / MANIFEST).write_text(
                ABOUT.format(patch=PATCH, config=CONFIG)
                + tomli_w.dumps(manifest), encoding='utf-8')
            if (out / PATCH).exists():
                shutil.rmtree(out / PATCH)
            (out / CONFIG).unlink(missing_ok=True)
            if merged.files:
                shutil.copytree(merged.folder, out / PATCH)
            if added:
                (out / CONFIG).write_text(
                    ABOUT_CONFIG + tomli_w.dumps(
                        {'tool': {'cibuildwheel': added}}), encoding='utf-8')
        except OSError as error:
            raise ExportError('{}: {}'.format(
                shown(out), error.strerror or error)) from None
    return Exported(
        out, version, manifest['patches'], merged.files, bool(added))
