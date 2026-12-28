from __future__ import annotations

import hashlib
import importlib.util
import io
import sys
import tarfile
from pathlib import Path
from types import ModuleType

import pytest

from projectk.paths import tools_root


@pytest.fixture
def tool() -> ModuleType:
    # The tool as a build runs it: a file of its own, not a part of the
    # package.
    file = tools_root() / 'build_macos_dependencies.py'
    spec = importlib.util.spec_from_file_location(file.stem, file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[file.stem] = module
    spec.loader.exec_module(module)
    return module


def no_command(command: list[str], cwd: Path | None = None) -> None:
    raise AssertionError('nothing is to be run: {}'.format(command))


def test_the_four_frameworks_are_built_from_their_releases(
        tool: ModuleType) -> None:
    assert [library.name for library in tool.FRAMEWORKS] == [
        'SDL2', 'SDL2_mixer', 'SDL2_image', 'SDL2_ttf']
    assert tool.SDL2.url == (
        'https://github.com/libsdl-org/SDL/releases/download/release-2.30.7/'
        'SDL2-2.30.7.tar.gz')
    assert tool.SDL2_TTF.url == (
        'https://github.com/libsdl-org/SDL_ttf/releases/download/'
        'release-2.22.0/SDL2_ttf-2.22.0.tar.gz')
    assert tool.PNG.url == (
        'https://download.sourceforge.net/libpng/libpng16/1.6.59/'
        'libpng-1.6.59.tar.gz')
    for library in (*tool.FRAMEWORKS, tool.PNG):
        assert len(library.sha256) == 64, library.name


def test_what_is_there_already_is_not_built_again(
        tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    for library in tool.FRAMEWORKS:
        (tmp_path / 'dist' / 'Frameworks'
         / (library.name + '.framework')).mkdir(parents=True)
    monkeypatch.setattr(tool, 'run', no_command)
    monkeypatch.setattr(tool, 'check_xcode', lambda: no_command(['xcode']))
    monkeypatch.setenv('KIVY_DEPS_ROOT', str(tmp_path))
    monkeypatch.delenv('USE_SDL2', raising=False)
    monkeypatch.delenv('FORCE_REBUILD', raising=False)
    assert tool.main() == 0
    assert 'are there already' in capsys.readouterr().out


def test_without_sdl2_nothing_is_built(
        tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(tool, 'build', lambda root: no_command(['build']))
    monkeypatch.setenv('KIVY_DEPS_ROOT', str(tmp_path / 'deps'))
    monkeypatch.setenv('USE_SDL2', '0')
    assert tool.main() == 0
    assert 'nothing to build' in capsys.readouterr().out
    assert not (tmp_path / 'deps').exists()
    # As setup.py reads it: anything else is with SDL2.
    for value, without in (('0', True), ('1', False), ('', False),
                           ('no', False)):
        monkeypatch.setenv('USE_SDL2', value)
        assert tool.without_sdl2() is without, value


def test_a_build_without_xcode_says_what_it_needs(
        tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    def missing(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError('xcodebuild')

    monkeypatch.setattr(tool.subprocess, 'run', missing)
    monkeypatch.setattr(tool, 'run', no_command)
    monkeypatch.setenv('KIVY_DEPS_ROOT', str(tmp_path))
    monkeypatch.delenv('USE_SDL2', raising=False)
    monkeypatch.delenv('FORCE_REBUILD', raising=False)
    assert tool.main() == 1
    said = capsys.readouterr().err
    assert 'is built with Xcode' in said and 'USE_SDL2=0' in said


def archive_of(folder: str) -> bytes:
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w:gz') as tar:
        text = b'the source'
        info = tarfile.TarInfo(folder + '/README')
        info.size = len(text)
        tar.addfile(info, io.BytesIO(text))
    return data.getvalue()


def test_only_the_release_that_is_named_is_built(
        tool: ModuleType, tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    data = archive_of('SDL2-9.9.9')
    asked: list[str] = []

    def opened(url: str, timeout: float) -> io.BytesIO:
        asked.append(url)
        return io.BytesIO(data)

    monkeypatch.setattr(tool.urllib.request, 'urlopen', opened)
    release = 'https://example.org/{name}-{version}.tar.gz'
    other = tool.Library('SDL2', '9.9.9', '0' * 64, release)
    with pytest.raises(tool.Failed, match='is not the release'):
        tool.source_of(other, tmp_path)
    # What was fetched is not kept.
    assert list((tmp_path / 'download').iterdir()) == []
    named = tool.Library(
        'SDL2', '9.9.9', hashlib.sha256(data).hexdigest(), release)
    source = tool.source_of(named, tmp_path)
    assert source == tmp_path / 'build' / 'SDL2-9.9.9'
    assert (source / 'README').read_text() == 'the source'
    assert asked == ['https://example.org/SDL2-9.9.9.tar.gz'] * 2
    # Taken out of its archive once.
    assert tool.source_of(named, tmp_path) == source
    assert len(asked) == 2
