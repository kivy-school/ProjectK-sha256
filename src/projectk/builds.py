from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

import tomli_w

from . import kivy_source, merge, patch_sets
from .kivy_source import Source, SourceError
from .patch_sets import PatchNode, PatchSetError
from .paths import Project
from .settings import Settings, SettingsError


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
    Platform('pyodide', 'Pyodide', ('darwin', 'linux')),
)


# The Pythons wheels are built for, as cibuildwheel names them: 3.13 to
# 3.15. Nothing older is supported, whatever cibuildwheel could build.
PYTHONS: tuple[str, ...] = ('cp313', 'cp314', 'cp315')


def _platform_pythons() -> dict[str, tuple[str, ...]]:
    # Those of PYTHONS the cibuildwheel that is installed builds for each
    # of its platforms, from its own table.
    table = tomllib.loads(
        (files('cibuildwheel') / 'resources' / 'build-platforms.toml')
        .read_text())
    pythons: dict[str, tuple[str, ...]] = {}
    for platform, entry in table.items():
        built = {configuration['identifier'].split('-')[0]
                 for configuration in entry['python_configurations']}
        pythons[platform] = tuple(tag for tag in PYTHONS if tag in built)
    return pythons


PLATFORM_PYTHONS: dict[str, tuple[str, ...]] = _platform_pythons()
# The Python a build is for when none is named: the one this runs on.
HOST_PYTHON: str = next(
    (tag for tag in PYTHONS
     if tag == 'cp{}{}'.format(*sys.version_info[:2])), PYTHONS[0])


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
    # The Kivy that is built: a release, a branch or a commit.
    source: Source
    # The patches, or groups of them, by name.
    patches: tuple[str, ...]
    platforms: tuple[str, ...]
    pythons: tuple[str, ...] = (HOST_PYTHON,)

    def check(self) -> None:
        self.source.check()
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
        for name in self.platforms:
            if not self.pythons_for(name):
                raise BuildError(
                    '{} wheels are built for {}: none of them is '
                    'chosen'.format(
                        known[name].title,
                        ', '.join(PLATFORM_PYTHONS.get(name, ()))))

    def pythons_for(self, platform: str) -> list[str]:
        # Those of the chosen Pythons cibuildwheel builds for the platform.
        offered = PLATFORM_PYTHONS.get(platform, ())
        return [python for python in self.pythons if python in offered]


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
        request: BuildRequest, project: Project, tree: list[PatchNode],
        runner: Runner, settings: Settings,
) -> tuple[Path, Path, merge.Merged]:
    # The source of Kivy with the patches applied, and the configuration
    # cibuildwheel builds it with.
    log = runner.log
    request.source.check()
    project.prepare()

    log('== {}'.format(request.source.label))
    archive = kivy_source.fetch(
        request.source, project.work / 'download', log)
    source = kivy_source.unpack(archive, project.work / 'source')
    # Which Kivy it is the source says itself: the patches go by that.
    version = kivy_source.version_in(source)
    log('Kivy {} in {}'.format(version, source))
    runner.check()

    chosen = patch_sets.select(tree, list(request.patches), version)
    log('== merging {}'.format(
        ', '.join(patch.name for patch in chosen) or 'no patch'))
    merged = merge.merge(chosen, version, project.work / 'patch')
    for file in merged.files:
        log('{}  ({})'.format(file.path, ' + '.join(file.patches)))
    if merged.files:
        log('== patching')
        runner.run([
            sys.executable, '-m', 'py_patcher', str(merged.folder),
            str(source), '--in-place'], dict(os.environ))

    config = project.work / 'cibuildwheel.toml'
    config.write_text(tomli_w.dumps({'tool': {'cibuildwheel': configuration(
        source, merged, project, settings)}}))
    return source, config, merged


def _quoted(value: str) -> str:
    # cibuildwheel reads a value of `environment` as bash reads what is
    # between double quotes: this is taken as it is written.
    for mark in ('\\', '"', '$', '`'):
        value = value.replace(mark, '\\' + mark)
    return value


def expanded(value: Any, project: Project, quoted: bool = False) -> Any:
    # What a patch adds to the configuration, with `{cache}` in it as the
    # folder of the project that stays from build to build.
    if isinstance(value, str):
        cache = str(project.cache)
        return value.replace('{cache}', _quoted(cache) if quoted else cache)
    if isinstance(value, dict):
        return {key: expanded(item, project, quoted or key == 'environment')
                for key, item in value.items()}
    if isinstance(value, list):
        return [expanded(item, project, quoted) for item in value]
    return value


def configuration(
        source: Path, merged: merge.Merged, project: Project,
        settings: Settings,
) -> dict[str, Any]:
    # What Kivy itself has in [tool.cibuildwheel], then what the patches
    # add, then the settings.
    own: dict[str, Any] = {}
    pyproject = source / 'pyproject.toml'
    if pyproject.is_file():
        with open(pyproject, 'rb') as fd:
            own = tomllib.load(fd).get('tool', {}).get('cibuildwheel', {})
    config = merge.merge_config(own, expanded(merged.cibuildwheel, project))
    # cibuildwheel takes the `environment` of a platform in place of the one
    # for all of them. Here the one for all is what every platform starts
    # from, so a patch says once what holds everywhere.
    shared = config.get('environment', {})
    for platform in PLATFORMS:
        table = config.get(platform.name, {})
        environment = merge.merge_config(
            merge.merge_config(shared, table.get('environment', {})),
            {name: _quoted(value) for name, value in
             settings.environment(platform.name).items()})
        if environment:
            config[platform.name] = {**table, 'environment': environment}
    return config


def environment(settings: Settings) -> dict[str, str]:
    # What cibuildwheel is started with. It looks for some of the settings
    # there itself, like ANDROID_HOME, before any configuration is read.
    env = dict(os.environ)
    env.update(settings.environment())
    # `python` in what a patch runs before the build is the Python this
    # runs on, whatever else is on the PATH.
    env['PATH'] = os.pathsep.join(
        [str(Path(sys.executable).parent), env.get('PATH', '')])
    return env


def check(request: BuildRequest, settings: Settings) -> None:
    request.check()
    try:
        settings.check()
    except SettingsError as error:
        raise BuildError(str(error)) from None
    for platform in request.platforms:
        problem = settings.problem(platform)
        if problem:
            raise BuildError(problem)


def build(
        request: BuildRequest, project: Project, tree: list[PatchNode],
        runner: Runner, settings: Settings,
) -> list[Path]:
    # The wheels of the build, in the wheelhouse of the project.
    check(request, settings)
    source, config, _ = prepare(request, project, tree, runner, settings)
    project.cache.mkdir(parents=True, exist_ok=True)
    env = environment(settings)
    # Kivy's setup.py imports Kivy, which writes a log of the whole build
    # into the user's own Kivy folder and drops the oldest logs there.
    env.setdefault('KIVY_HOME', str(project.work / 'home'))
    env.setdefault('KIVY_NO_FILELOG', '1')
    before = _wheels(project.wheelhouse)
    for platform in request.platforms:
        runner.log('== cibuildwheel --platform {}'.format(platform))
        # The Pythons asked for, of those this platform is built for.
        env['CIBW_BUILD'] = ' '.join(
            '{}-*'.format(python) for python in request.pythons_for(platform))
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
            tree: list[PatchNode], settings: Settings,
    ) -> None:
        self.number: int = number
        self.request: BuildRequest = request
        # As they were when it started.
        self.settings: Settings = settings
        # running, done, failed or cancelled
        self.status: str = 'running'
        self.error: str = ''
        self.wheels: list[str] = []
        self._lines: list[str] = []
        self._lock: threading.Lock = threading.Lock()
        self._runner: Runner = Runner(self._log)
        self._thread: threading.Thread = threading.Thread(
            target=self._run, args=(project, tree), daemon=True)
        self._thread.start()

    def _log(self, line: str) -> None:
        with self._lock:
            self._lines.append(line)

    def _run(self, project: Project, tree: list[PatchNode]) -> None:
        try:
            built = build(
                self.request, project, tree, self._runner, self.settings)
        except Cancelled:
            self._finish('cancelled', 'cancelled')
        except (BuildError, PatchSetError, SourceError, OSError) as error:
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
