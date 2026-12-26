from __future__ import annotations

import json
import secrets
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import django
import pytest
from django.conf import settings
from django.test import Client

from projectk import kivy_releases
from projectk.paths import Project
from projectk.server import views, workspace

VERSIONS: list[str] = ['3.0.0', '2.3.2', '2.3.1']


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
        kivy_releases, 'versions', lambda cache: list(VERSIONS))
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
    assert state['wheelhouse'] == str(space.project.wheelhouse)
    vulkan = {entry['name']: entry for entry in state['tree']}['kivy-vulkan']
    assert [child['name'] for child in vulkan['children']] == [
        'kivy-vulkan/external-providers', 'kivy-vulkan/image-save',
        'kivy-vulkan/no-sdl']
    for child in vulkan['children']:
        assert child['versions'] == ['2.3.2', '2.3.1']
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
        'kivy': '2.3.1', 'patches': ['kivy-vulkan']}).json()
    assert preview['files'] == [
        {'path': 'kivy/core/__init__.py',
         'patches': ['kivy-vulkan/external-providers']},
        {'path': 'kivy/core/image/__init__.py',
         'patches': ['kivy-vulkan/image-save']}]
    assert preview['cibuildwheel']['environment']['USE_SDL2'] == '0'
    assert {'key': 'environment.USE_SDL2', 'value': '0'} in preview['settings']
    assert {'key': 'linux.environment.USE_WAYLAND', 'value': '0'} \
        in preview['settings']
    # One patch of the group: only what it says.
    preview = post(page, '/api/preview', {
        'kivy': '2.3.1', 'patches': ['kivy-vulkan/image-save']}).json()
    assert [file['path'] for file in preview['files']] == [
        'kivy/core/image/__init__.py']
    assert preview['cibuildwheel'] == {}
    assert preview['settings'] == []


def test_what_cannot_be_built_is_said(page: Client) -> None:
    response = post(page, '/api/builds', {
        'kivy': '3.0.0', 'patches': ['kivy-vulkan'],
        'platforms': ['macos'], 'pythons': ['cp313']})
    assert response.status_code == 400
    assert 'no patches for Kivy 3.0.0' in response.json()['error']
    response = post(page, '/api/builds', {
        'kivy': '2.3.2', 'patches': [], 'platforms': [],
        'pythons': ['cp313']})
    assert 'no platform' in response.json()['error']
    # Nothing older than 3.13 is built.
    response = post(page, '/api/builds', {
        'kivy': '2.3.2', 'patches': [], 'platforms': ['macos'],
        'pythons': ['cp312']})
    assert 'there is no Python cp312' in response.json()['error']
    assert page.get('/api/builds/1').status_code == 404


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
