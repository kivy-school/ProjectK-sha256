from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import tomli_w

from . import kivy_releases, merge, patch_sets
from .kivy_releases import ReleaseError
from .patch_sets import PatchSet, PatchSetError
from .paths import Project


@dataclass(frozen=True)
class Platform:
    # What cibuildwheel calls it (--platform).
    name: str
    title: str
    # The values of sys.platform it can be built on.
    hosts: tuple[str, ...]
    # What a build for it needs on this machine, said beside it.
    needs: str = ''


PLATFORMS: tuple[Platform, ...] = (
    Platform('macos', 'macOS', ('darwin',)),
    Platform('ios', 'iOS', ('darwin',), 'Xcode'),
    Platform('android', 'Android', ('darwin', 'linux'), 'the Android SDK'),
    Platform('linux', 'Linux', ('darwin', 'linux', 'win32'), 'Docker'),
    Platform('windows', 'Windows', ('win32',)),
)

# The Pythons a wheel can be asked for, as cibuildwheel names them.
PYTHONS: tuple[str, ...] = ('cp310', 'cp311', 'cp312', 'cp313', 'cp314')
HOST_PYTHON: str = 'cp{}{}'.format(*sys.version_info[:2])


# The platform a build is for when none is named, by sys.platform.
HOST_PLATFORMS: dict[str, str] = {
    'darwin': 'macos', 'linux': 'linux', 'win32': 'windows'}


def host_platform() -> str:
    return HOST_PLATFORMS.get(sys.platform, 'linux')


class BuildError(Exception):
    pass


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class BuildRequest:
    kivy: str
    # The patch sets, in the order they are merged in.
    sets: tuple[str, ...]
    platforms: tuple[str, ...]
    pythons: tuple[str, ...] = (HOST_PYTHON,)

    def check(self) -> None:
        known = {platform.name: platform for platform in PLATFORMS}
        if not self.platforms:
            raise BuildError('no platform to build for')
        for name in self.platforms:
            platform = known.get(name)
            if platform is None:
                raise BuildError('there is no platform {}'.format(name))
            if sys.platform not in platform.hosts:
                raise BuildError(
                    '{} wheels cannot be built on this machine'.format(
                        platform.title))
        if not self.pythons:
            raise BuildError('no Python to build for')
        for python in self.pythons:
            if python not in PYTHONS:
                raise BuildError('there is no Python {}'.format(python))


class Runner:
    # Runs the commands of one build and hands on what they print. A cancel
    # ends the command that runs and lets no other start.

    def __init__(self, log: Callable[[str], None]) -> None:
        self.log: Callable[[str], None] = log
        self._process: subprocess.Popen[str] | None = None
        self._cancelled: bool = False
        self._lock: threading.Lock = threading.Lock()

    def run(self, command: list[str], env: dict[str, str]) -> None:
        self.log('$ ' + ' '.join(command))
        with self._lock:
            if self._cancelled:
                raise Cancelled()
            self._process = process = subprocess.Popen(
                command, env=env, text=True, errors='replace',
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, **_own_group())
        assert process.stdout is not None
        for line in process.stdout:
            self.log(line.rstrip('\n'))
        code = process.wait()
        with self._lock:
            self._process = None
            if self._cancelled:
                raise Cancelled()
        if code != 0:
            raise BuildError('{} ended with {}'.format(command[0], code))

    def cancel(self) -> None:
        with self._lock:
            self._cancelled = True
            if self._process is not None:
                _end_group(self._process)

    def check(self) -> None:
        if self._cancelled:
            raise Cancelled()


def _own_group() -> dict[str, Any]:
    # A build starts compilers and containers of its own: they are ended
    # with it, as one group.
    if sys.platform == 'win32':
        return {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP}
    return {'start_new_session': True}


def _end_group(process: subprocess.Popen[str]) -> None:
    if sys.platform == 'win32':
        process.terminate()
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass


def prepare(
        request: BuildRequest, project: Project, available: list[PatchSet],
        runner: Runner,
) -> tuple[Path, Path, merge.Merged]:
    # The source of the release with the patch sets applied, and the
    # configuration cibuildwheel builds it with.
    log = runner.log
    chosen = patch_sets.select(available, list(request.sets), request.kivy)
    project.prepare()

    log('== Kivy {}'.format(request.kivy))
    archive = kivy_releases.fetch(
        request.kivy, project.work / 'download', log)
    source = kivy_releases.unpack(archive, project.work / 'source')
    log('source in {}'.format(source))
    runner.check()

    log('== merging {}'.format(
        ', '.join(patch_set.name for patch_set in chosen) or 'no patch set'))
    merged = merge.merge(chosen, request.kivy, project.work / 'patch')
    for file in merged.files:
        log('{}  ({})'.format(file.path, ' + '.join(file.sets)))
    if merged.files:
        log('== patching')
        runner.run([
            sys.executable, '-m', 'py_patcher', str(merged.folder),
            str(source), '--in-place'], dict(os.environ))

    config = project.work / 'cibuildwheel.toml'
    config.write_text(tomli_w.dumps(
        {'tool': {'cibuildwheel': _configuration(request, source, merged)}}))
    return source, config, merged


def _configuration(
        request: BuildRequest, source: Path, merged: merge.Merged,
) -> dict[str, Any]:
    # What the release itself has in [tool.cibuildwheel], then what the
    # patch sets add, then the Pythons asked for.
    own: dict[str, Any] = {}
    pyproject = source / 'pyproject.toml'
    if pyproject.is_file():
        with open(pyproject, 'rb') as fd:
            own = tomllib.load(fd).get('tool', {}).get('cibuildwheel', {})
    configuration = merge.merge_config(own, merged.cibuildwheel)
    configuration['build'] = ' '.join(
        '{}-*'.format(python) for python in request.pythons)
    return configuration


def build(
        request: BuildRequest, project: Project, available: list[PatchSet],
        runner: Runner,
) -> list[Path]:
    # The wheels of the build, in the wheelhouse of the project.
    request.check()
    source, config, _ = prepare(request, project, available, runner)
    env = dict(os.environ)
    # Kivy's setup.py imports Kivy, which writes a log of the whole build
    # into the user's own Kivy folder and drops the oldest logs there.
    env.setdefault('KIVY_HOME', str(project.work / 'home'))
    env.setdefault('KIVY_NO_FILELOG', '1')
    before = _wheels(project.wheelhouse)
    for platform in request.platforms:
        runner.log('== cibuildwheel --platform {}'.format(platform))
        runner.run([
            sys.executable, '-m', 'cibuildwheel', str(source),
            '--platform', platform,
            '--output-dir', str(project.wheelhouse),
            '--config-file', str(config)], env)
    after = _wheels(project.wheelhouse)
    built = sorted(path for path, changed in after.items()
                   if before.get(path) != changed)
    runner.log('== done: {}'.format(
        ', '.join(path.name for path in built) or 'no new wheel'))
    return built


def _wheels(wheelhouse: Path) -> dict[Path, int]:
    return {path: path.stat().st_mtime_ns
            for path in wheelhouse.glob('*.whl')}


class BuildJob:
    # One build in a thread of its own, with what it has printed so far.

    def __init__(
            self, number: int, request: BuildRequest, project: Project,
            available: list[PatchSet],
    ) -> None:
        self.number: int = number
        self.request: BuildRequest = request
        # running, done, failed or cancelled
        self.status: str = 'running'
        self.error: str = ''
        self.wheels: list[str] = []
        self._lines: list[str] = []
        self._lock: threading.Lock = threading.Lock()
        self._runner: Runner = Runner(self._log)
        self._thread: threading.Thread = threading.Thread(
            target=self._run, args=(project, available), daemon=True)
        self._thread.start()

    def _log(self, line: str) -> None:
        with self._lock:
            self._lines.append(line)

    def _run(self, project: Project, available: list[PatchSet]) -> None:
        try:
            built = build(self.request, project, available, self._runner)
        except Cancelled:
            self._finish('cancelled', 'cancelled')
        except (BuildError, PatchSetError, ReleaseError, OSError) as error:
            self._finish('failed', str(error))
        else:
            self.wheels = [path.name for path in built]
            self.status = 'done'

    def _finish(self, status: str, error: str) -> None:
        self._log('== {}'.format(error))
        self.error = error
        self.status = status

    def lines(self, after: int) -> list[str]:
        with self._lock:
            return self._lines[after:]

    def cancel(self) -> None:
        self._runner.cancel()

    def wait(self) -> None:
        self._thread.join()
