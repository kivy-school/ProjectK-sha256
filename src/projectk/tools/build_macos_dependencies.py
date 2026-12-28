# SDL2, SDL2_image, SDL2_mixer and SDL2_ttf for macOS, built from their
# release sources into KIVY_DEPS_ROOT, where Kivy's setup.py looks for them:
#
#   dist/Frameworks/<name>.framework   for Intel and for Apple silicon
#
# It is what tools/build_macos_dependencies.sh of Kivy's repository does for
# Kivy's own wheels. A source archive of Kivy has no such tool, and without
# the frameworks setup.py builds Kivy without SDL2 and says nothing of it.
#
# What is there already is not built again. FORCE_REBUILD=1 starts from
# nothing. With USE_SDL2=0, which tells setup.py to build Kivy without SDL2,
# there is nothing to build.
#
# It runs by itself, before cibuildwheel builds a wheel: only what Python
# comes with is used.
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

SDL_RELEASE: str = ('https://github.com/libsdl-org/{repository}/releases/'
                    'download/release-{version}/{name}-{version}.tar.gz')
PNG_RELEASE: str = ('https://download.sourceforge.net/libpng/libpng16/'
                    '{version}/{name}-{version}.tar.gz')

# The oldest macOS the frameworks run on: the oldest a Python that is built
# for here runs on. On Apple silicon it is 11.0, whatever is said.
DEPLOYMENT_TARGET: str = '10.13'
ARCHS: tuple[str, ...] = ('x86_64', 'arm64')


@dataclass(frozen=True)
class Library:
    # SDL2_image
    name: str
    version: str
    # Of the release's .tar.gz.
    sha256: str
    # Where the release is: {name} and {version} are its own.
    release: str
    # Its Xcode project, in which `Framework` is the framework for macOS.
    project: str = ''

    @property
    def folder(self) -> str:
        return '{}-{}'.format(self.name, self.version)

    @property
    def url(self) -> str:
        return self.release.format(name=self.name, version=self.version)


def sdl(name: str, repository: str, version: str, sha256: str,
        project: str) -> Library:
    return Library(name, version, sha256, SDL_RELEASE.replace(
        '{repository}', repository), project)


# The releases Kivy 2.3.2 builds its own wheels for macOS with.
SDL2: Library = sdl(
    'SDL2', 'SDL', '2.30.7',
    '2508c80438cd5ff3bbeb8fe36b8f3ce7805018ff30303010b61b03bb83ab9694',
    'Xcode/SDL/SDL.xcodeproj')
SDL2_MIXER: Library = sdl(
    'SDL2_mixer', 'SDL_mixer', '2.8.0',
    '1cfb34c87b26dbdbc7afd68c4f545c0116ab5f90bbfecc5aebe2a9cb4bb31549',
    'Xcode/SDL_mixer.xcodeproj')
SDL2_IMAGE: Library = sdl(
    'SDL2_image', 'SDL_image', '2.8.2',
    '8f486bbfbcf8464dd58c9e5d93394ab0255ce68b51c5a966a918244820a76ddc',
    'Xcode/SDL_image.xcodeproj')
SDL2_TTF: Library = sdl(
    'SDL2_ttf', 'SDL_ttf', '2.22.0',
    'd48cbd1ce475b9e178206bf3b72d56b66d84d44f64ac05803328396234d67723',
    'Xcode/SDL_ttf.xcodeproj')
# SDL2_ttf draws an emoji from the PNG its font has for it. Kivy's own
# wheels have libpng 1.6.41; this is the 1.6 with what was fixed since.
PNG: Library = Library(
    'libpng', '1.6.59',
    '86a3e4b501f7f50e392c4e456ea158893e9a595b1c63eb88c7bb9f6cf8772dad',
    PNG_RELEASE)

# In the order they are built: all the others are linked to SDL2.
FRAMEWORKS: tuple[Library, ...] = (SDL2, SDL2_MIXER, SDL2_IMAGE, SDL2_TTF)

# What libpng is made of. Nothing in it is written for one processor.
PNG_SOURCES: tuple[str, ...] = (
    'png.c', 'pngerror.c', 'pngget.c', 'pngmem.c', 'pngpread.c', 'pngread.c',
    'pngrio.c', 'pngrtran.c', 'pngrutil.c', 'pngset.c', 'pngtrans.c',
    'pngwio.c', 'pngwrite.c', 'pngwtran.c', 'pngwutil.c')


class Failed(Exception):
    pass


def say(text: str) -> None:
    print(text, flush=True)


def without_sdl2() -> bool:
    # USE_SDL2=0, as setup.py reads it.
    try:
        return not int(os.environ.get('USE_SDL2') or '1')
    except ValueError:
        return False


def run(command: list[str], cwd: Path | None = None) -> None:
    say('$ ' + ' '.join(command))
    try:
        code = subprocess.call(command, cwd=cwd)
    except OSError as error:
        raise Failed('{}: {}'.format(command[0], error)) from None
    if code != 0:
        raise Failed('{} ended with {}'.format(command[0], code))


def download(library: Library, folder: Path) -> Path:
    archive = folder / (library.folder + '.tar.gz')
    if not archive.is_file():
        say('Downloading {}'.format(library.url))
        folder.mkdir(parents=True, exist_ok=True)
        part = archive.with_name(archive.name + '.part')
        try:
            with urllib.request.urlopen(library.url, timeout=60) as response, \
                    open(part, 'wb') as fd:
                shutil.copyfileobj(response, fd)
        except OSError as error:
            raise Failed('{}: {}'.format(library.url, error)) from None
        part.replace(archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != library.sha256:
        archive.unlink()
        raise Failed(
            '{} is not the release that is built here: its sha256 is {}, '
            'not {}'.format(library.url, digest, library.sha256))
    return archive


def source_of(library: Library, root: Path) -> Path:
    # The source of the library, taken out of its archive once.
    source = root / 'build' / library.folder
    if not source.is_dir():
        archive = download(library, root / 'download')
        say('Unpacking {}'.format(archive.name))
        fresh = root / 'build' / (library.folder + '.unpacking')
        if fresh.exists():
            shutil.rmtree(fresh)
        with tarfile.open(archive) as tar:
            tar.extractall(fresh, filter='data')
        (fresh / library.folder).replace(source)
        shutil.rmtree(fresh)
    return source


def check_xcode() -> None:
    # The frameworks are built by the Xcode projects of their sources.
    try:
        found = subprocess.run(
            ['xcodebuild', '-version'], stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        found = False
    if not found:
        raise Failed(
            'SDL2 for macOS is built with Xcode, and `xcodebuild -version` '
            'finds none: install Xcode and choose it with xcode-select, or '
            'build Kivy without SDL2 (USE_SDL2=0)')


def build_png(root: Path) -> tuple[Path, Path]:
    # libpng for both kinds of Mac, as a library SDL2_ttf takes in: the
    # folder of its headers, and the library.
    source = source_of(PNG, root)
    library = source / 'libpng16.a'
    if library.is_file():
        return source, library
    say('-- {}'.format(PNG.folder))
    # What a configure would write: the libpng that has all of it.
    shutil.copyfile(source / 'scripts' / 'pnglibconf.h.prebuilt',
                    source / 'pnglibconf.h')
    objects = source / 'build-macos'
    if objects.exists():
        shutil.rmtree(objects)
    objects.mkdir()
    archs = [flag for arch in ARCHS for flag in ('-arch', arch)]
    for name in PNG_SOURCES:
        run(['xcrun', 'clang', '-c', '-O2', '-fPIC', '-fvisibility=hidden',
             *archs, '-mmacosx-version-min=' + DEPLOYMENT_TARGET,
             '-DPNG_ARM_NEON_OPT=0', '-DPNG_INTEL_SSE_OPT=0',
             '-I', str(source), str(source / name),
             '-o', str(objects / (Path(name).stem + '.o'))])
    # Made beside it and then moved: one that is there is whole.
    fresh = objects / library.name
    run(['xcrun', 'libtool', '-static', '-o', str(fresh),
         *[str(objects / (Path(name).stem + '.o')) for name in PNG_SOURCES]])
    fresh.replace(library)
    shutil.rmtree(objects)
    return source, library


def build(root: Path) -> None:
    frameworks = root / 'dist' / 'Frameworks'
    missing = [library for library in FRAMEWORKS if not (
        frameworks / (library.name + '.framework')).is_dir()]
    if not missing:
        say('The frameworks are there already in {}'.format(frameworks))
        return
    check_xcode()
    frameworks.mkdir(parents=True, exist_ok=True)
    jobs = str(os.cpu_count() or 4)
    for library in missing:
        say('-- {}'.format(library.folder))
        source = source_of(library, root)
        products = source / 'build-macos'
        if products.exists():
            shutil.rmtree(products)
        settings = [
            'ONLY_ACTIVE_ARCH=NO',
            'MACOSX_DEPLOYMENT_TARGET=' + DEPLOYMENT_TARGET,
            'SYMROOT={}'.format(products),
            # SDL2 has its Metal shaders compiled in a header: their
            # source needs a Metal toolchain for nothing.
            'EXCLUDED_SOURCE_FILE_NAMES=SDL_shaders_metal.metal',
            # Thousands of them, and none is about this build.
            'GCC_WARN_INHIBIT_ALL_WARNINGS=YES']
        headers: list[str] = []
        if library is not SDL2:
            # The SDL2 that was built here comes first, its headers as
            # well: the source of the others has an SDL2 of its own.
            settings.append(
                'FRAMEWORK_SEARCH_PATHS={} $(inherited)'.format(frameworks))
            headers.append(str(frameworks / 'SDL2.framework' / 'Headers'))
            # And at run time SDL2 is the framework beside this one: what
            # puts the libraries into the wheel finds it by that.
            settings.append(
                'LD_RUNPATH_SEARCH_PATHS=$(inherited) @loader_path/../../..')
        if library is SDL2_TTF:
            png_headers, png = build_png(root)
            headers.append(str(png_headers))
            settings += [
                'GCC_PREPROCESSOR_DEFINITIONS=$(inherited) '
                'FT_CONFIG_OPTION_USE_PNG=1',
                'OTHER_LDFLAGS=$(inherited) {} -lz'.format(png)]
        if headers:
            settings.append('HEADER_SEARCH_PATHS={} $(inherited)'.format(
                ' '.join(headers)))
        run(['xcodebuild', '-quiet', '-project', library.project,
             '-target', 'Framework', '-configuration', 'Release',
             '-jobs', jobs, *settings], cwd=source)
        built = products / 'Release' / (library.name + '.framework')
        if not built.is_dir():
            raise Failed('{} was not built: there is no {}'.format(
                library.name, built))
        # Copied beside the others and then moved: one that is there is
        # whole. A framework is links to its newest version.
        fresh = frameworks / ('.' + built.name)
        if fresh.exists():
            shutil.rmtree(fresh)
        shutil.copytree(built, fresh, symlinks=True)
        fresh.replace(frameworks / built.name)
        shutil.rmtree(products)


def main() -> int:
    if without_sdl2():
        say('USE_SDL2=0: Kivy is built without SDL2, nothing to build')
        return 0
    root = Path(
        os.environ.get('KIVY_DEPS_ROOT') or 'macos-kivy-dependencies'
    ).resolve()
    if os.environ.get('FORCE_REBUILD', '0') not in ('', '0') and root.exists():
        say('FORCE_REBUILD: removing {}'.format(root))
        shutil.rmtree(root)
    say('SDL2 for macOS in {}'.format(root))
    try:
        build(root)
    except Failed as error:
        print('error: {}'.format(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
