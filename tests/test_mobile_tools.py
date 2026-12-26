from __future__ import annotations

import base64
import hashlib
import importlib.util
import sys
import zipfile
from pathlib import Path
from types import ModuleType

import pytest
from py_patcher import patch_source

from projectk.paths import patch_sets_root

TOOLS: Path = patch_sets_root() / 'mobile-support' / 'wheels' / 'kivy-2.3.x' \
    / 'tools'


def tool(name: str, folder: Path) -> ModuleType:
    # The tool as the patch adds it to Kivy, imported from there.
    file = folder / (name + '.py')
    file.write_text(patch_source(
        None, (TOOLS / file.name).read_text(), patch_name=file.name))
    spec = importlib.util.spec_from_file_location(name, file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def write(file: Path, text: str = 'x') -> Path:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)
    return file


def wheel(folder: Path, tag: str) -> Path:
    file = folder / 'Kivy-2.3.2-cp313-cp313-{}.whl'.format(tag)
    with zipfile.ZipFile(file, 'w') as out:
        out.writestr('kivy/__init__.py', 'kivy')
        out.writestr('Kivy-2.3.2.dist-info/RECORD',
                     'kivy/__init__.py,sha256=abc,4\n'
                     'Kivy-2.3.2.dist-info/RECORD,,\n')
    return file


def record(file: Path) -> list[str]:
    with zipfile.ZipFile(file) as built:
        return built.read(
            'Kivy-2.3.2.dist-info/RECORD').decode().splitlines()


def test_an_ios_wheel_gets_the_xcframeworks(tmp_path: Path) -> None:
    repair = tool('repair_mobile_wheel', tmp_path)
    dist = tmp_path / 'deps' / 'dist'
    binary = write(dist / 'Frameworks' / 'SDL2.xcframework' / 'ios-arm64'
                   / 'SDL2.framework' / 'SDL2', 'the library')
    write(dist / 'Frameworks' / 'SDL2.xcframework' / 'Info.plist')
    write(dist / 'Frameworks' / 'not-a-framework.txt')
    built = repair.repair(
        wheel(tmp_path, 'ios_13_0_arm64_iphoneos'), tmp_path / 'out', dist)
    assert built == tmp_path / 'out' / (
        'Kivy-2.3.2-cp313-cp313-ios_13_0_arm64_iphoneos.whl')
    with zipfile.ZipFile(built) as archive:
        assert archive.namelist() == [
            'kivy/__init__.py',
            '.frameworks/SDL2.xcframework/Info.plist',
            '.frameworks/SDL2.xcframework/ios-arm64/SDL2.framework/SDL2',
            'Kivy-2.3.2.dist-info/RECORD']
        assert archive.read('kivy/__init__.py') == b'kivy'
    # What was added is in the RECORD, as an installer checks it.
    digest = base64.urlsafe_b64encode(hashlib.sha256(
        binary.read_bytes()).digest()).rstrip(b'=').decode()
    assert record(built) == [
        'kivy/__init__.py,sha256=abc,4',
        'Kivy-2.3.2.dist-info/RECORD,,',
        '.frameworks/SDL2.xcframework/Info.plist,sha256={},1'.format(
            base64.urlsafe_b64encode(hashlib.sha256(b'x').digest())
            .rstrip(b'=').decode()),
        '.frameworks/SDL2.xcframework/ios-arm64/SDL2.framework/SDL2,'
        'sha256={},11'.format(digest)]


def test_an_android_wheel_gets_the_libraries_of_its_abi(
        tmp_path: Path) -> None:
    repair = tool('repair_mobile_wheel', tmp_path)
    dist = tmp_path / 'deps' / 'dist'
    for abi in ('arm64-v8a', 'x86_64'):
        write(dist / 'libs' / abi / 'libSDL2.so', abi)
    write(dist / 'java' / 'org' / 'libsdl' / 'app' / 'SDLActivity.java')
    write(dist / 'include' / 'SDL2' / 'SDL.h')
    for tag, abi in (('android_24_arm64_v8a', 'arm64-v8a'),
                     ('android_24_x86_64', 'x86_64')):
        built = repair.repair(wheel(tmp_path, tag), tmp_path / 'out', dist)
        with zipfile.ZipFile(built) as archive:
            assert archive.namelist() == [
                'kivy/__init__.py',
                '.libs/{}/libSDL2.so'.format(abi),
                '.java/org/libsdl/app/SDLActivity.java',
                '.include/SDL2/SDL.h',
                'Kivy-2.3.2.dist-info/RECORD']
            assert archive.read(
                '.libs/{}/libSDL2.so'.format(abi)) == abi.encode()


def test_a_wheel_that_cannot_be_repaired_is_said(tmp_path: Path) -> None:
    repair = tool('repair_mobile_wheel', tmp_path)
    dist = tmp_path / 'deps' / 'dist'
    for tag, said in (
            ('macosx_10_13_x86_64', 'not a wheel for iOS or Android'),
            ('ios_13_0_arm64_iphoneos', 'there is no xcframework'),
            ('android_24_arm64_v8a', 'there is no library'),
            ('android_24_armeabi_v7a', 'not an ABI of Android')):
        with pytest.raises(repair.Failed, match=said):
            repair.repair(wheel(tmp_path, tag), tmp_path / 'out', dist)


def test_the_ndk_is_the_one_named_or_the_newest_of_the_sdk(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    build = tool('build_mobile_dependencies', tmp_path)
    for name in ('ANDROID_NDK_HOME', 'ANDROID_NDK_ROOT', 'ANDROID_HOME',
                 'ANDROID_SDK_ROOT'):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(build.Failed, match='ANDROID_HOME is not set'):
        build.android_ndk()
    sdk = tmp_path / 'sdk'
    monkeypatch.setenv('ANDROID_HOME', str(sdk))
    with pytest.raises(build.Failed, match='there is no NDK'):
        build.android_ndk()
    for version in ('27.3.13750724', '28.2.13676358', '9.0.1'):
        (sdk / 'ndk' / version).mkdir(parents=True)
    assert build.android_ndk() == sdk / 'ndk' / '28.2.13676358'
    monkeypatch.setenv('ANDROID_NDK_HOME', '/the/ndk')
    assert build.android_ndk() == Path('/the/ndk')


def test_what_is_built_already_is_not_built_again(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    build = tool('build_mobile_dependencies', tmp_path)

    def refused(command: list[str], cwd: Path | None = None) -> None:
        raise AssertionError('ran {}'.format(command))

    monkeypatch.setattr(build, 'run', refused)
    monkeypatch.setattr(build, 'download', refused)
    root = tmp_path / 'deps'
    for library in build.IOS:
        (root / 'dist' / 'Frameworks'
         / (library.name + '.xcframework')).mkdir(parents=True)
    build.build_ios(root)
    for abi in build.ANDROID_ABIS:
        for library in build.ANDROID:
            write(build.android_library(root, abi, library))
    (root / 'dist' / 'include' / 'SDL2').mkdir(parents=True)
    (root / 'dist' / 'java').mkdir()
    build.build_android(root)


def test_the_slice_of_an_xcframework_is_the_one_of_the_sdk(
        tmp_path: Path) -> None:
    build = tool('build_mobile_dependencies', tmp_path)
    xcframework = tmp_path / 'SDL2.xcframework'
    for part in ('ios-arm64', 'ios-arm64_x86_64-simulator'):
        (xcframework / part).mkdir(parents=True)
    write(xcframework / 'Info.plist')
    assert build.ios_slice(xcframework, 'iphoneos').name == 'ios-arm64'
    assert build.ios_slice(xcframework, 'iphonesimulator').name == \
        'ios-arm64_x86_64-simulator'
