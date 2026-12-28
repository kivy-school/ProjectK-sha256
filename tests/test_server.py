from __future__ import annotations

import io
import json
import secrets
import urllib.error
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import django
import pytest
from django.conf import settings
from django.test import Client

from projectk import kivy_source
from projectk.export import ExportError
from projectk.paths import Project
from projectk.server import views, workspace

VERSIONS: list[str] = ['3.0.0', '2.3.2', '2.3.1']

# kivy/_version.py as the repository has it on master.
MASTER: str = '''MAJOR = 3
MINOR = 0
MICRO = 0
RELEASE = False

__version__ = '%d.%d.%d' % (MAJOR, MINOR, MICRO)

if not RELEASE:
    __version__ += '.dev0'
'''


def version(value: str) -> dict[str, str]:
    return {'kind': 'version', 'value': value}


class Answer(io.BytesIO):
    # What urlopen gives: read in a `with`.
    def __enter__(self) -> Answer:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


@pytest.fixture(scope='session', autouse=True)
def configured() -> None:
    settings.configure(
        SECRET_KEY=secrets.token_urlsafe(32),
        ALLOWED_HOSTS=['127.0.0.1', 'localhost', 'testserver'],
        ROOT_URLCONF='projectk.server.urls',
        MIDDLEWARE=['projectk.server.views.known_host'],
        INSTALLED_APPS=[], LOGGING_CONFIG=None)
    django.setup()


@pytest.fixture
def space(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> Iterator[workspace.Workspace]:
    # No network: the releases are these.
    monkeypatch.setattr(
        kivy_source, 'versions', lambda cache: list(VERSIONS))

    def opened(url: str, timeout: float) -> Answer:
        # The repository has master, and nothing else.
        if url == kivy_source.VERSION_FILE.format(
                kivy_source.REPOSITORY, 'master'):
            return Answer(MASTER.encode())
        raise urllib.error.HTTPError(url, 404, 'Not Found', None, None)

    monkeypatch.setattr(kivy_source, '_open', opened)
    kivy_source._found.clear()
    current = workspace.Workspace(Project(tmp_path))
    workspace.use(current)
    yield current


@pytest.fixture
def page(space: workspace.Workspace) -> Client:
    # A client that has loaded the page: it holds the cookie.
    client = Client()
    client.cookies[views.COOKIE] = space.token
    return client


def post(client: Client, path: str, data: dict[str, Any]) -> Any:
    return client.post(
        path, json.dumps(data), content_type='application/json')


def test_a_call_without_the_cookie_is_turned_away(
        space: workspace.Workspace) -> None:
    assert Client().get('/api/state').status_code == 403
    other = Client()
    other.cookies[views.COOKIE] = 'not it'
    assert post(other, '/api/builds', {}).status_code == 403


def test_another_host_name_is_turned_away(page: Client) -> None:
    assert page.get('/api/state', HTTP_HOST='evil.example').status_code == 400


def test_state_says_what_can_be_picked(
        page: Client, space: workspace.Workspace) -> None:
    state = page.get('/api/state').json()
    assert state['versions'] == VERSIONS
    assert state['oldest'] == '2.3.1'
    assert state['wheelhouse'] == str(space.project.wheelhouse)
    vulkan = {entry['name']: entry for entry in state['tree']}['kivy-vulkan']
    assert [child['name'] for child in vulkan['children']] == [
        'kivy-vulkan/external-providers', 'kivy-vulkan/image-save',
        'kivy-vulkan/no-sdl']
    for child in vulkan['children']:
        assert child['kivy'] == '>=2.3.1,<3.0'
        assert child['children'] == []
    assert state['hostPlatform'] in [
        entry['name'] for entry in state['platforms'] if entry['available']]
    assert state['hostPython'] in state['pythons']
    # 3.13 to 3.15, and nothing older, on every platform.
    assert state['pythons'] == ['cp313', 'cp314', 'cp315']
    for entry in state['platforms']:
        assert entry['pythons'] == ['cp313', 'cp314', 'cp315'], entry['name']
    assert state['build'] is None


def test_preview_lists_the_merged_patch(page: Client) -> None:
    preview = post(page, '/api/preview', {
        'source': version('2.3.1'), 'patches': ['kivy-vulkan']}).json()
    assert preview['version'] == '2.3.1'
    assert preview['offered'] == [
        'cython-lang', 'kivy-vulkan/external-providers',
        'kivy-vulkan/image-save', 'kivy-vulkan/no-sdl',
        'mobile-support/wheels']
    assert preview['files'] == [
        {'path': 'kivy/core/__init__.py',
         'patches': ['kivy-vulkan/external-providers'], 'change': 'patched'},
        {'path': 'kivy/core/image/__init__.py',
         'patches': ['kivy-vulkan/image-save'], 'change': 'patched'}]
    assert preview['cibuildwheel']['environment']['USE_SDL2'] == '0'
    # Without platforms named, what each of them is built with.
    built = {entry['name']: entry for entry in preview['platforms']}
    assert list(built) == [
        'macos', 'ios', 'android', 'linux', 'windows', 'pyodide']
    assert {'key': 'USE_SDL2', 'value': '0'} in built['macos']['environment']
    assert {'key': 'USE_WAYLAND', 'value': '0'} \
        in built['linux']['environment']
    assert {'key': 'USE_WAYLAND', 'value': '0'} \
        not in built['macos']['environment']
    # One patch of the group: only what it says.
    preview = post(page, '/api/preview', {
        'source': version('2.3.1'),
        'patches': ['kivy-vulkan/image-save'],
        'platforms': ['linux', 'macos']}).json()
    assert [file['path'] for file in preview['files']] == [
        'kivy/core/image/__init__.py']
    assert preview['cibuildwheel'] == {}
    # No patch says how it is built: what a build of this Kivy starts from.
    assert preview['platforms'] == [
        {'name': 'macos', 'title': 'macOS',
         'environment': [
             {'key': 'USE_SDL2', 'value': '1'},
             {'key': 'KIVY_DEPS_ROOT',
              'value': '{cache}/macos-kivy-dependencies'}],
         'options': [
             {'key': 'before-all',
              'value': 'python "{tools}/build_macos_dependencies.py"'}]},
        {'name': 'linux', 'title': 'Linux', 'environment': [],
         'options': []}]
    response = post(page, '/api/preview', {
        'source': version('2.3.1'), 'patches': [], 'platforms': ['amiga']})
    assert response.status_code == 400
    assert response.json()['error'] == 'there is no platform amiga'


def test_what_is_set_of_kivy_is_in_what_a_platform_is_built_with(
        page: Client) -> None:
    def sdl2(patches: list[str]) -> list[str]:
        preview = post(page, '/api/preview', {
            'source': version('2.3.2'), 'patches': patches,
            'platforms': ['macos']}).json()
        return [entry['value']
                for entry in preview['platforms'][0]['environment']
                if entry['key'] == 'USE_SDL2']

    assert sdl2([]) == ['1']
    assert sdl2(['kivy-vulkan/no-sdl']) == ['0']
    # What is set has the last word, over a patch as well.
    state = post(page, '/api/settings', {'values': {'USE_SDL2': '1'}}).json()
    assert {option['name']: option['value']
            for option in state['settings']['options']}['USE_SDL2'] == '1'
    assert sdl2(['kivy-vulkan/no-sdl']) == ['1']
    post(page, '/api/settings', {'values': {'USE_SDL2': '0'}})
    assert sdl2([]) == ['0']
    response = post(page, '/api/settings', {'values': {'USE_SDL2': 'on'}})
    assert response.status_code == 400
    assert response.json()['error'] == "USE_SDL2 is 1 or 0, not 'on'"


def test_a_file_a_patch_adds_or_removes_is_said_to_be(page: Client) -> None:
    # The builder and the parser are built by Cython: Kivy's own two files
    # are taken out, and what is built and its stubs are added.
    preview = post(page, '/api/preview', {
        'source': version('2.3.2'), 'patches': ['cython-lang']}).json()
    assert 'cython-lang' in preview['offered']
    assert {file['path']: file['change'] for file in preview['files']} == {
        'kivy/lang/builder.py': 'removed',
        'kivy/lang/builder.pyi': 'added',
        'kivy/lang/builder.pyx': 'added',
        'kivy/lang/parser.py': 'removed',
        'kivy/lang/parser.pyi': 'added',
        'kivy/lang/parser.pyx': 'added',
        'setup.py': 'patched'}
    # They are whole files of 2.3.2, which 2.3.1 is built with as well, and
    # nothing after them: not what is on the way to Kivy 3.
    same = post(page, '/api/preview', {
        'source': version('2.3.1'), 'patches': ['cython-lang']}).json()
    assert same['files'] == preview['files']
    preview = post(page, '/api/preview', {
        'source': {'kind': 'branch', 'value': 'master'},
        'patches': ['cython-lang']}).json()
    assert 'cython-lang' not in preview['offered']
    assert preview['files'] == []


def test_the_patches_are_exported_into_the_project(
        page: Client, space: workspace.Workspace) -> None:
    out = space.project.export
    assert page.get('/api/state').json()['exportFolder'] == str(out)
    exported = post(page, '/api/export', {
        'source': version('2.3.2'),
        'patches': ['kivy-vulkan', 'cython-lang']})
    assert exported.status_code == 200
    assert exported.json() == {
        'folder': str(out), 'version': '2.3.2', 'files': 9}
    assert (out / 'export.toml').is_file()
    assert (out / 'cibuildwheel.toml').is_file()
    assert (out / 'patch' / 'kivy' / 'lang' / 'builder.pyx').is_file()
    # A branch: for the Kivy it is.
    refused = post(page, '/api/export', {
        'source': {'kind': 'branch', 'value': 'master'},
        'patches': ['kivy-vulkan']})
    assert refused.status_code == 400
    assert refused.json()['error'] == \
        'kivy-vulkan has no patches for Kivy 3.0.0.dev0'
    refused = post(page, '/api/export', {
        'source': version('2.3.2'), 'patches': []})
    assert refused.status_code == 400
    assert 'no patch is named' in refused.json()['error']
    assert post(page, '/api/export', {
        'source': version('2.3.7'), 'patches': ['cython-lang'],
    }).status_code == 400
    # What was exported stays, whatever was refused after it.
    assert (out / 'patch' / 'kivy' / 'lang' / 'builder.pyx').is_file()
    assert page.get('/api/export').status_code == 405


def test_a_branch_or_a_commit_is_the_kivy_its_version_file_says(
        page: Client) -> None:
    # A patch enabled for another Kivy is left out, not refused: master is
    # 3.0.0.dev0, which the patches for 2.3.1 and later 2.x are not for.
    preview = post(page, '/api/preview', {
        'source': {'kind': 'branch', 'value': 'master'},
        'patches': ['kivy-vulkan/image-save']}).json()
    assert preview['version'] == '3.0.0.dev0'
    assert preview['offered'] == []
    assert preview['files'] == []
    response = post(page, '/api/preview', {
        'source': {'kind': 'branch', 'value': 'no-such'}, 'patches': []})
    assert response.status_code == 400
    assert response.json()['error'] == 'kivy/kivy has no branch no-such'
    response = post(page, '/api/preview', {
        'source': {'kind': 'commit', 'value': '0123abc'}, 'patches': []})
    assert response.json()['error'] == 'kivy/kivy has no commit 0123abc'


def test_what_is_no_source_of_kivy_is_said(page: Client) -> None:
    def refusal(kind: str, value: str) -> str:
        response = post(page, '/api/preview', {
            'source': {'kind': kind, 'value': value}, 'patches': []})
        assert response.status_code == 400
        return response.json()['error']

    # Nothing before 2.3.1, whatever PyPI has.
    assert 'too old: this works from 2.3.1 and up' in refusal(
        'version', '2.3.0')
    assert 'too old' in refusal('version', '1.11.1')
    assert 'PyPI has no Kivy 2.9.9' in refusal('version', '2.9.9')
    assert 'is no version of Kivy' in refusal('version', 'newest')
    assert 'no version of Kivy is given' in refusal('version', '')
    assert 'is no name of a branch' in refusal('branch', '../../etc')
    assert 'is no name of a branch' in refusal('branch', 'a b')
    assert 'is no commit id' in refusal('commit', 'master')
    assert 'is no commit id' in refusal('commit', 'abc')
    assert 'version, branch or commit' in refusal('tag', '2.3.2')


def test_what_cannot_be_built_is_said(page: Client) -> None:
    response = post(page, '/api/builds', {
        'source': version('3.0.0'), 'patches': ['kivy-vulkan'],
        'platforms': ['macos'], 'pythons': ['cp313']})
    assert response.status_code == 400
    assert 'no patches for Kivy 3.0.0' in response.json()['error']
    response = post(page, '/api/builds', {
        'source': version('2.3.0'), 'patches': [],
        'platforms': ['macos'], 'pythons': ['cp313']})
    assert 'too old' in response.json()['error']
    response = post(page, '/api/builds', {
        'source': version('2.3.2'), 'patches': [], 'platforms': [],
        'pythons': ['cp313']})
    assert 'no platform' in response.json()['error']
    # Nothing older than 3.13 is built.
    response = post(page, '/api/builds', {
        'source': version('2.3.2'), 'patches': [], 'platforms': ['macos'],
        'pythons': ['cp312']})
    assert 'there is no Python cp312' in response.json()['error']
    assert page.get('/api/builds/1').status_code == 404


def test_settings_are_kept_and_go_into_the_builds(
        page: Client, space: workspace.Workspace, tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('ANDROID_HOME', raising=False)
    state = page.get('/api/state').json()
    options = {entry['name']: entry for entry in state['settings']['options']}
    assert options['ANDROID_HOME']['title'] == 'Android SDK'
    assert options['ANDROID_HOME']['value'] == ''
    assert options['ANDROID_HOME']['platforms'] == ['android']
    assert state['settings']['variables'] == []
    problems = {entry['name']: entry['problem']
                for entry in state['platforms']}
    assert 'needs the Android SDK' in problems['android']
    assert problems['macos'] == ''

    sdk = tmp_path / 'sdk'
    sdk.mkdir()
    state = post(page, '/api/settings', {
        'values': {'ANDROID_HOME': str(sdk)},
        'variables': [{'name': 'USE_X', 'value': '1'}]}).json()
    options = {entry['name']: entry for entry in state['settings']['options']}
    assert options['ANDROID_HOME']['value'] == str(sdk)
    assert state['settings']['variables'] == [{'name': 'USE_X', 'value': '1'}]
    assert {entry['name']: entry['problem']
            for entry in state['platforms']}['android'] == ''
    # Kept in the project: the next run has them.
    again = workspace.Workspace(Project(tmp_path))
    assert again.settings.environment('android') == {
        'ANDROID_HOME': str(sdk), 'USE_X': '1'}

    response = post(page, '/api/settings', {
        'variables': [{'name': 'not a name', 'value': '1'}]})
    assert response.status_code == 400
    assert 'no name for a variable' in response.json()['error']
    # What was refused changed nothing.
    assert space.settings.variables == [('USE_X', '1')]


def test_the_patches_of_mobile_support_say_where_sdl2_is_built(
        page: Client, tmp_path: Path) -> None:
    preview = post(page, '/api/preview', {
        'source': version('2.3.2'), 'patches': ['mobile-support']}).json()
    assert [file['path'] for file in preview['files']] == [
        'setup.py', 'tools/build_mobile_dependencies.py',
        'tools/repair_mobile_wheel.py']
    # As the patch says it: no folder of this machine is on the page.
    assert preview['cibuildwheel']['ios']['environment'][
        'KIVY_DEPS_ROOT'] == '{cache}/ios-kivy-dependencies'
    built = {entry['name']: entry for entry in preview['platforms']}
    assert {'key': 'KIVY_DEPS_ROOT',
            'value': '{cache}/android-kivy-dependencies'} \
        in built['android']['environment']
    assert {'key': 'archs', 'value': 'all'} in built['ios']['options']
    assert str(tmp_path) not in str(preview)
    # Nor is where this is installed.
    assert str(Path(views.__file__).parents[1]) not in str(preview)


def test_the_page_is_not_told_the_home_folder(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / 'home' / 'somebody'
    project = Project(home / 'dev' / 'app')
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('USERPROFILE', str(home))
    monkeypatch.setenv('ANDROID_HOME', str(home / 'sdk'))
    space = workspace.Workspace(project)
    monkeypatch.setattr(space, 'versions', lambda: ['2.3.2'])
    state = space.state()
    assert state['project'] == '~/dev/app'
    assert state['wheelhouse'] == '~/dev/app/wheelhouse'
    assert state['exportFolder'] == '~/dev/app/kivy-patch'
    assert 'somebody' not in str(state)
    # Nor by an export, done or refused.
    monkeypatch.setattr(space, 'version_of', lambda source: '2.3.2')
    release = kivy_source.Source('version', '2.3.2')
    done = space.export(release, ['kivy-vulkan'])
    assert done['folder'] == '~/dev/app/kivy-patch'
    (project.export / 'export.toml').unlink()
    with pytest.raises(ExportError) as refused:
        space.export(release, ['kivy-vulkan'])
    assert str(refused.value).startswith('~/dev/app/kivy-patch has files')


def test_the_page_is_said_to_be_missing_when_it_is_not_built(
        page: Client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(views, 'web_root', lambda: tmp_path / 'nothing')
    response = page.get('/')
    assert response.status_code == 503
    assert b'build_gui.py' in response.content


def test_the_page_brings_the_cookie(
        space: workspace.Workspace, tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    web = tmp_path / 'web'
    web.mkdir()
    (web / 'index.html').write_text('<title>ProjectK</title>')
    (web / 'app.wasm').write_bytes(b'\0asm')
    monkeypatch.setattr(views, 'web_root', lambda: web)
    client = Client()
    assert client.get('/').status_code == 200
    assert client.cookies[views.COOKIE].value == space.token
    assert client.cookies[views.COOKIE]['samesite'] == 'Strict'
    assert client.get('/api/state').status_code == 200
    asset = client.get('/app.wasm')
    assert asset['Content-Type'] == 'application/wasm'
    # Nothing outside of the page's folder is served.
    assert client.get('/../pyproject.toml').status_code == 400
    assert client.get('/missing.js').status_code == 404
