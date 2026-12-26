from __future__ import annotations

import hashlib
import json
import shutil
import tarfile
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from packaging.version import InvalidVersion, Version

# Where PyPI says what Kivy has released, and what one release is made of.
PYPI_PROJECT: str = 'https://pypi.org/pypi/kivy/json'
PYPI_RELEASE: str = 'https://pypi.org/pypi/kivy/{}/json'

# The oldest release that is offered: what is before it is too old to patch.
OLDEST: Version = Version('2.3.1')


class ReleaseError(Exception):
    pass


def _json(url: str) -> dict[str, Any]:
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return json.load(response)
    except (OSError, ValueError) as error:
        raise ReleaseError('{}: {}'.format(url, error)) from None


def versions(cache: Path) -> list[str]:
    # The releases of Kivy that have a source archive, the newest first.
    # Without the network, the list the last run got.
    try:
        project = _json(PYPI_PROJECT)
    except ReleaseError:
        if cache.is_file():
            return json.loads(cache.read_text())
        raise
    found: list[Version] = []
    for name, files in project['releases'].items():
        try:
            version = Version(name)
        except InvalidVersion:
            continue
        # A release, not what led up to one.
        if version.is_prerelease or version.is_devrelease:
            continue
        if version < OLDEST:
            continue
        if any(entry['packagetype'] == 'sdist' and not entry.get('yanked')
               for entry in files):
            found.append(version)
    names = [str(version) for version in sorted(found, reverse=True)]
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(names))
    return names


def fetch(
        version: str, downloads: Path, log: Callable[[str], None],
) -> Path:
    # The source archive of the release, kept in `downloads` and checked
    # against the sha256 PyPI gives for it.
    release = _json(PYPI_RELEASE.format(version))
    sources = [entry for entry in release['urls']
               if entry['packagetype'] == 'sdist']
    if len(sources) != 1:
        raise ReleaseError('PyPI has {} source archives for Kivy {}'.format(
            len(sources), version))
    source = sources[0]
    archive = downloads / source['filename']
    if not archive.exists():
        downloads.mkdir(parents=True, exist_ok=True)
        log('fetching {}'.format(source['url']))
        partial = archive.with_suffix('.part')
        try:
            with urllib.request.urlopen(source['url'], timeout=60) as response, \
                    open(partial, 'wb') as fd:
                shutil.copyfileobj(response, fd)
        except OSError as error:
            raise ReleaseError('{}: {}'.format(source['url'], error)) from None
        partial.rename(archive)
    found = hashlib.sha256(archive.read_bytes()).hexdigest()
    wanted: str = source['digests']['sha256']
    if found != wanted:
        archive.unlink()
        raise ReleaseError('{} had sha256 {}, PyPI gives {}'.format(
            archive.name, found, wanted))
    return archive


def unpack(archive: Path, tree: Path) -> Path:
    # A fresh copy of the source: a patch cannot be applied twice.
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    with tarfile.open(archive) as tar:
        tar.extractall(tree, filter='data')
    roots = [path for path in tree.iterdir() if path.is_dir()]
    if len(roots) != 1:
        raise ReleaseError('{} holds no single folder'.format(archive.name))
    return roots[0]
