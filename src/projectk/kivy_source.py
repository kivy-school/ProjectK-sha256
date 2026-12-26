from __future__ import annotations

import hashlib
import json
import re
import shutil
import tarfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from packaging.version import InvalidVersion, Version

# Where PyPI says what Kivy has released, and what one release is made of.
PYPI_PROJECT: str = 'https://pypi.org/pypi/kivy/json'
PYPI_RELEASE: str = 'https://pypi.org/pypi/kivy/{}/json'
# The repository a branch or a commit of Kivy is taken from: the file that
# says which Kivy it is, and all of it as an archive.
REPOSITORY: str = 'kivy/kivy'
VERSION_FILE: str = 'https://raw.githubusercontent.com/{}/{}/kivy/_version.py'
ARCHIVE: str = 'https://github.com/{}/archive/{}.tar.gz'

# The oldest Kivy this works with. Nothing before it is offered or taken.
OLDEST: Version = Version('2.3.1')

# What a source of Kivy can be named by.
KINDS: tuple[str, ...] = ('version', 'branch', 'commit')

# What a branch or a commit may be written as: they go into an address.
_BRANCH: re.Pattern[str] = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,99}')
_COMMIT: re.Pattern[str] = re.compile(r'[0-9a-fA-F]{7,40}')
# How long what a branch was found to be is taken for what it is.
BRANCH_AGE: float = 60.0


class SourceError(Exception):
    pass


@dataclass(frozen=True)
class Source:
    # Where the source of Kivy comes from: a release, by its version, or
    # the repository, at a branch or at a commit.
    kind: str
    value: str

    def check(self) -> None:
        if self.kind not in KINDS:
            raise SourceError(
                'Kivy is taken by version, branch or commit, not by '
                '{!r}'.format(self.kind))
        if not self.value:
            raise SourceError('no {} of Kivy is given'.format(self.kind))
        if self.kind == 'version':
            try:
                version = Version(self.value)
            except InvalidVersion:
                raise SourceError('{!r} is no version of Kivy'.format(
                    self.value)) from None
            if version < OLDEST:
                raise SourceError(
                    'Kivy {} is too old: this works from {} and up'.format(
                        version, OLDEST))
        elif self.kind == 'branch':
            if not _BRANCH.fullmatch(self.value) or '..' in self.value:
                raise SourceError('{!r} is no name of a branch'.format(
                    self.value))
        elif not _COMMIT.fullmatch(self.value):
            raise SourceError(
                '{!r} is no commit id: 7 to 40 hex digits'.format(self.value))

    @property
    def label(self) -> str:
        if self.kind == 'version':
            return 'Kivy {}'.format(self.value)
        return 'Kivy {} {}'.format(self.kind, self.value)


def _open(url: str, timeout: float) -> Any:
    return urllib.request.urlopen(url, timeout=timeout)


def _json(url: str) -> dict[str, Any]:
    try:
        with _open(url, 30) as response:
            return json.load(response)
    except (OSError, ValueError) as error:
        raise SourceError('{}: {}'.format(url, error)) from None


def versions(cache: Path) -> list[str]:
    # The releases of Kivy from OLDEST on that have a source archive, the
    # newest first. Without the network, the list the last run got.
    try:
        project = _json(PYPI_PROJECT)
    except SourceError:
        if cache.is_file():
            # A list an older run kept may go further back.
            return [name for name in json.loads(cache.read_text())
                    if Version(name) >= OLDEST]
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


def read_version(text: str) -> str:
    # The version kivy/_version.py puts together from its parts, read and
    # not run: the file comes from a repository.
    def value(name: str, pattern: str) -> str | None:
        found = re.search(
            r'^{} = ({})\s*$'.format(name, pattern), text, re.MULTILINE)
        return found.group(1) if found else None

    parts = [value(name, r'\d+') for name in ('MAJOR', 'MINOR', 'MICRO')]
    if None in parts:
        # A file that just says it.
        said = re.search(
            r'''^__version__ = ['"]([^'"%]+)['"]''', text, re.MULTILINE)
        if said is None:
            raise SourceError('kivy/_version.py says no version')
        return said.group(1)
    version = '.'.join(part for part in parts if part is not None)
    if value('RELEASE', 'True|False') == 'False':
        more = re.search(r'''__version__ \+= ['"]([^'"]*)['"]''', text)
        version += more.group(1) if more else '.dev0'
    return version


# What a branch or a commit was found to be, and when.
_found: dict[Source, tuple[float, str]] = {}


def version_of(source: Source, released: list[str]) -> str:
    # The version of Kivy a source is: what is patched goes by it.
    source.check()
    if source.kind == 'version':
        version = str(Version(source.value))
        if version not in released:
            raise SourceError('PyPI has no Kivy {}: from {} on it has {}'.format(
                version, OLDEST, ', '.join(released) or 'nothing'))
        return version
    known = _found.get(source)
    if known is not None and (
            source.kind == 'commit' or time.monotonic() - known[0] < BRANCH_AGE):
        return known[1]
    url = VERSION_FILE.format(REPOSITORY, source.value)
    try:
        with _open(url, 30) as response:
            text = response.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise SourceError('{} has no {} {}'.format(
                REPOSITORY, source.kind, source.value)) from None
        raise SourceError('{}: {}'.format(url, error)) from None
    except OSError as error:
        raise SourceError('{}: {}'.format(url, error)) from None
    version = read_version(text)
    _found[source] = (time.monotonic(), version)
    return version


def _download(url: str, archive: Path, log: Callable[[str], None]) -> None:
    archive.parent.mkdir(parents=True, exist_ok=True)
    log('fetching {}'.format(url))
    partial = archive.with_suffix('.part')
    try:
        with _open(url, 60) as response, open(partial, 'wb') as fd:
            shutil.copyfileobj(response, fd)
    except OSError as error:
        raise SourceError('{}: {}'.format(url, error)) from None
    partial.replace(archive)


def fetch(
        source: Source, downloads: Path, log: Callable[[str], None],
) -> Path:
    # The archive of the source, kept in `downloads`.
    source.check()
    if source.kind == 'version':
        return _fetch_release(str(Version(source.value)), downloads, log)
    name = re.sub(r'[^A-Za-z0-9._-]', '-', source.value)
    archive = downloads / 'kivy-{}-{}.tar.gz'.format(source.kind, name)
    if source.kind == 'branch':
        # A branch moves: what was fetched before is not what it is now.
        _download(ARCHIVE.format(
            REPOSITORY, 'refs/heads/' + source.value), archive, log)
    elif not archive.exists():
        _download(ARCHIVE.format(REPOSITORY, source.value), archive, log)
    return archive


def _fetch_release(
        version: str, downloads: Path, log: Callable[[str], None],
) -> Path:
    # The source archive of a release, checked against the sha256 PyPI
    # gives for it.
    release = _json(PYPI_RELEASE.format(version))
    sources = [entry for entry in release['urls']
               if entry['packagetype'] == 'sdist']
    if len(sources) != 1:
        raise SourceError('PyPI has {} source archives for Kivy {}'.format(
            len(sources), version))
    source = sources[0]
    archive = downloads / source['filename']
    if not archive.exists():
        _download(source['url'], archive, log)
    found = hashlib.sha256(archive.read_bytes()).hexdigest()
    wanted: str = source['digests']['sha256']
    if found != wanted:
        archive.unlink()
        raise SourceError('{} had sha256 {}, PyPI gives {}'.format(
            archive.name, found, wanted))
    return archive


def unpack(archive: Path, tree: Path) -> Path:
    # A fresh copy of the source: a patch cannot be applied twice.
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    try:
        with tarfile.open(archive) as tar:
            tar.extractall(tree, filter='data')
    except (tarfile.TarError, OSError) as error:
        raise SourceError('{}: {}'.format(archive.name, error)) from None
    roots = [path for path in tree.iterdir() if path.is_dir()]
    if len(roots) != 1:
        raise SourceError('{} holds no single folder'.format(archive.name))
    return roots[0]


def version_in(source: Path) -> str:
    # The version of an unpacked source of Kivy.
    try:
        return read_version(
            (source / 'kivy' / '_version.py').read_text(encoding='utf-8'))
    except OSError as error:
        raise SourceError('{}: {}'.format(source.name, error)) from None
