from __future__ import annotations

from pathlib import Path

import pytest
from cibuildwheel.environment import parse_environment

from projectk import builds, merge, settings
from projectk.paths import Project
from projectk.settings import Settings, SettingsError


@pytest.fixture(autouse=True)
def nothing_inherited(monkeypatch: pytest.MonkeyPatch) -> None:
    # Nothing is set where the tests run.
    for option in settings.OPTIONS:
        monkeypatch.delenv(option.name, raising=False)


def test_nothing_is_set_at_first(tmp_path: Path) -> None:
    loaded = settings.load(tmp_path / 'settings.toml')
    assert loaded == Settings()
    assert loaded.environment() == {}


def test_what_is_set_is_kept_in_the_project(tmp_path: Path) -> None:
    file = tmp_path / '.projectk' / 'settings.toml'
    settings.save(settings.of({
        'values': {'ANDROID_HOME': ' /sdk ', 'ANDROID_API_LEVEL': ''},
        'variables': [{'name': 'USE_X', 'value': '1'},
                      {'name': '', 'value': 'left out'}],
    }), file)
    loaded = settings.load(file)
    # A value is trimmed; one that is empty is not set.
    assert loaded.values == {'ANDROID_HOME': '/sdk'}
    assert loaded.variables == [('USE_X', '1')]


def test_an_option_goes_to_the_platforms_it_is_for() -> None:
    chosen = settings.of({
        'values': {'ANDROID_HOME': '/sdk',
                   'IPHONEOS_DEPLOYMENT_TARGET': '15.0'},
        'variables': [{'name': 'USE_X', 'value': '1'}]})
    assert chosen.environment() == {
        'ANDROID_HOME': '/sdk', 'IPHONEOS_DEPLOYMENT_TARGET': '15.0',
        'USE_X': '1'}
    assert chosen.environment('android') == {
        'ANDROID_HOME': '/sdk', 'USE_X': '1'}
    assert chosen.environment('ios') == {
        'IPHONEOS_DEPLOYMENT_TARGET': '15.0', 'USE_X': '1'}
    assert chosen.environment('linux') == {'USE_X': '1'}


def test_what_the_environment_says_is_taken_until_something_is_set(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def sdk(chosen: Settings) -> dict[str, object]:
        return chosen.state()['options'][0]

    # No folder of the machine is looked for: nothing said, nothing taken.
    home = tmp_path / 'home'
    (home / 'Library' / 'Android' / 'sdk').mkdir(parents=True)
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('USERPROFILE', str(home))
    assert Settings().value('ANDROID_HOME') == ''
    assert sdk(Settings())['placeholder'] == ''
    # What the environment this runs in says is taken, and the page is told
    # the variable, not what is in it.
    monkeypatch.setenv('ANDROID_HOME', str(tmp_path))
    assert Settings().value('ANDROID_HOME') == str(tmp_path)
    assert Settings().problem('android') == ''
    assert sdk(Settings()) == {
        'name': 'ANDROID_HOME', 'title': 'Android SDK', 'kind': 'folder',
        'platforms': ['android'], 'value': '',
        'placeholder': '$ANDROID_HOME', 'problem': ''}
    assert str(tmp_path) not in str(Settings().state())
    # The build has it already: it is not written into its configuration.
    assert Settings().environment('android') == {}
    # What is set here comes first.
    assert Settings({'ANDROID_HOME': '/set'}).value('ANDROID_HOME') == '/set'
    assert Settings({'ANDROID_HOME': '/set'}).environment('android') == {
        'ANDROID_HOME': '/set'}


def test_a_folder_can_be_written_from_the_home_folder(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / 'sdk').mkdir()
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('USERPROFILE', str(tmp_path))
    chosen = settings.of({'values': {
        'ANDROID_HOME': '~/sdk', 'ANDROID_API_LEVEL': '~26'}})
    assert chosen.environment('android') == {
        'ANDROID_HOME': str(tmp_path / 'sdk'), 'ANDROID_API_LEVEL': '~26'}
    assert chosen.problem('android') == ''
    # Kept and shown as it was written.
    assert chosen.values['ANDROID_HOME'] == '~/sdk'
    assert chosen.state()['options'][0]['value'] == '~/sdk'


def test_what_a_build_takes_without_a_setting_is_a_word_or_two() -> None:
    options = {option['name']: option
               for option in Settings().state()['options']}
    assert {name: option['placeholder']
            for name, option in options.items()
            if option['kind'] != 'switch'} == {
        'ANDROID_HOME': '', 'ANDROID_NDK_HOME': 'newest in the SDK',
        'ANDROID_API_LEVEL': '24', 'IPHONEOS_DEPLOYMENT_TARGET': '13.0',
        'MACOSX_DEPLOYMENT_TARGET': ''}
    assert all(set(option) == {
        'name', 'title', 'kind', 'platforms', 'value', 'placeholder',
        'problem'} for option in options.values())


def test_what_of_kivy_is_in_a_build_is_1_or_0() -> None:
    switches = {option['name']: option['platforms']
                for option in Settings().state()['options']
                if option['kind'] == 'switch'}
    assert switches == {
        'USE_SDL2': [], 'USE_GSTREAMER': ['macos', 'linux', 'windows'],
        'USE_PANGOFT2': ['macos', 'linux'], 'USE_X11': ['linux'],
        'USE_WAYLAND': ['linux'], 'USE_AVFOUNDATION': ['macos', 'ios']}
    chosen = settings.of({'values': {
        'USE_SDL2': '0', 'USE_X11': '1', 'USE_AVFOUNDATION': '0'}})
    # Each goes to the platforms that have it.
    assert chosen.environment('macos') == {
        'USE_SDL2': '0', 'USE_AVFOUNDATION': '0'}
    assert chosen.environment('linux') == {'USE_SDL2': '0', 'USE_X11': '1'}
    assert chosen.environment('android') == {'USE_SDL2': '0'}
    # cibuildwheel itself is not started with them: a build that runs on
    # this machine would have those of every other platform.
    assert chosen.environment() == {}
    assert 'USE_X11' not in builds.environment(chosen)
    for value in ('yes', '2', 'on'):
        with pytest.raises(SettingsError, match='USE_SDL2 is 1 or 0'):
            settings.of({'values': {'USE_SDL2': value}})


def test_android_needs_its_sdk(tmp_path: Path) -> None:
    gone = Settings({'ANDROID_HOME': str(tmp_path / 'gone')})
    assert Settings().problem('android') == \
        'Android needs the Android SDK: see Settings'
    assert Settings().state()['options'][0]['problem'] == 'required'
    # Said without the folder: that is on the screen where it was typed.
    assert gone.problem('android') == \
        'The Android SDK is no folder: see Settings'
    assert gone.state()['options'][0]['problem'] == 'no folder'
    assert Settings({'ANDROID_HOME': str(tmp_path)}).problem('android') == ''
    assert Settings().problem('ios') == ''
    request = builds.BuildRequest(
        builds.Source('version', '2.3.2'), (), ('android',), ('cp313',))
    with pytest.raises(builds.BuildError, match='needs the Android SDK'):
        builds.check(request, Settings())


def test_what_is_no_setting_is_refused() -> None:
    for data, said in (
            ({'values': {'NO_SUCH': '1'}}, 'there is no option NO_SUCH'),
            ({'variables': [{'name': '1X', 'value': ''}]}, 'no name'),
            ({'variables': [{'name': 'A B', 'value': ''}]}, 'no name'),
            ({'variables': [{'name': 'ANDROID_HOME', 'value': '/x'}]},
             'an option above'),
            ({'variables': [{'name': 'X', 'value': '1'},
                            {'name': 'X', 'value': '2'}]}, 'set twice'),
            ({'variables': [{'name': 'X', 'value': 'a\nb'}]}, 'one line'),
            ({'values': []}, '`values` and `variables`')):
        with pytest.raises(SettingsError, match=said):
            settings.of(data)


def configured(
        tmp_path: Path, added: dict[str, object], chosen: Settings,
        version: str = '3.0.0',
) -> dict[str, object]:
    # Kivy 3 unless another is named: a build of it starts from nothing.
    return builds.configuration(
        tmp_path / 'no-source', merge.Merged(tmp_path, [], added),
        Project(tmp_path), chosen, version)


def test_the_cache_of_the_project_is_in_what_a_patch_adds(
        tmp_path: Path) -> None:
    cache = Project(tmp_path).cache
    config = configured(tmp_path, {'ios': {
        'before-all': 'python "{package}/tools/x.py" "{cache}/deps"',
        'environment': {'KIVY_DEPS_ROOT': '{cache}/deps'}}}, Settings())
    assert config['ios'] == {
        # What cibuildwheel fills in itself is left to it.
        'before-all': 'python "{{package}}/tools/x.py" "{}/deps"'.format(
            cache),
        'environment': {'KIVY_DEPS_ROOT': '{}/deps'.format(cache)}}


def test_every_platform_starts_from_the_environment_for_all(
        tmp_path: Path) -> None:
    config = configured(tmp_path, {
        'environment': {'USE_SDL2': '0', 'SHARED': 'all'},
        'ios': {'archs': 'all', 'environment': {'SHARED': 'ios'}},
    }, settings.of({
        'values': {'ANDROID_HOME': '/sdk'},
        'variables': [{'name': 'USE_X', 'value': '1'}]}))
    assert config['environment'] == {'USE_SDL2': '0', 'SHARED': 'all'}
    # cibuildwheel takes this one in place of the one for all.
    assert config['ios'] == {'archs': 'all', 'environment': {
        'USE_SDL2': '0', 'SHARED': 'ios', 'USE_X': '1'}}
    assert config['android']['environment'] == {
        'USE_SDL2': '0', 'SHARED': 'all', 'ANDROID_HOME': '/sdk',
        'USE_X': '1'}
    assert config['linux']['environment'] == {
        'USE_SDL2': '0', 'SHARED': 'all', 'USE_X': '1'}


def test_kivy_2_is_built_with_sdl2_on_macos(tmp_path: Path) -> None:
    from projectk.paths import tools_root
    tool = tools_root() / 'build_macos_dependencies.py'
    assert tool.is_file()
    for version in ('2.3.1', '2.3.2', '2.4.0.dev0'):
        config = configured(tmp_path, {}, Settings(), version)
        # The frameworks of SDL2 are built before the first wheel, into
        # the folder of the project that stays, where setup.py finds them.
        assert config == {'macos': {
            'before-all': 'python "{}"'.format(tool),
            'environment': {
                'USE_SDL2': '1',
                'KIVY_DEPS_ROOT': '{}/macos-kivy-dependencies'.format(
                    Project(tmp_path).cache)}}}, version
    # Kivy 3 is built with SDL3.
    for version in ('3.0.0', '3.0.0.dev0', 'not a version'):
        assert configured(tmp_path, {}, Settings(), version) == {}, version


def test_a_patch_and_a_setting_come_after_what_a_build_starts_from(
        tmp_path: Path) -> None:
    without = {'environment': {'USE_SDL2': '0'}}
    # What a patch says for all platforms holds on macOS as well.
    config = configured(tmp_path, without, Settings(), '2.3.2')
    assert config['macos']['environment']['USE_SDL2'] == '0'
    assert config['macos']['before-all'].endswith(
        'build_macos_dependencies.py"')
    assert config['linux'] == {'environment': {'USE_SDL2': '0'}}
    # And what is set has the last word.
    config = configured(tmp_path, without, Settings({'USE_SDL2': '1'}),
                        '2.3.2')
    assert config['macos']['environment']['USE_SDL2'] == '1'
    assert config['linux']['environment'] == {'USE_SDL2': '1'}
    config = configured(tmp_path, {}, Settings({'USE_SDL2': '0'}), '2.3.2')
    assert config['macos']['environment']['USE_SDL2'] == '0'


def test_what_a_platform_is_built_with_is_shown_as_it_is_written(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('USERPROFILE', str(tmp_path))
    added = {
        'build-verbosity': 1,
        'environment': {'USE_GSTREAMER': '0'},
        'ios': {'archs': 'all', 'environment': {
            'KIVY_DEPS_ROOT': '{cache}/ios-kivy-dependencies'}}}
    chosen = settings.of({'values': {
        'ANDROID_HOME': '~/sdk', 'USE_PANGOFT2': '0'}})
    built = builds.built_with(
        added, chosen, '2.3.2', ('ios', 'macos', 'android'))
    # In the order of the platforms, whatever order they are named in.
    assert [entry['name'] for entry in built] == ['macos', 'ios', 'android']
    assert built[0] == {
        'name': 'macos', 'title': 'macOS',
        'environment': [
            {'key': 'USE_SDL2', 'value': '1'},
            {'key': 'KIVY_DEPS_ROOT',
             'value': '{cache}/macos-kivy-dependencies'},
            {'key': 'USE_GSTREAMER', 'value': '0'},
            {'key': 'USE_PANGOFT2', 'value': '0'}],
        'options': [
            {'key': 'build-verbosity', 'value': '1'},
            {'key': 'before-all',
             'value': 'python "{tools}/build_macos_dependencies.py"'}]}
    assert built[1]['environment'] == [
        {'key': 'USE_GSTREAMER', 'value': '0'},
        {'key': 'KIVY_DEPS_ROOT', 'value': '{cache}/ios-kivy-dependencies'}]
    assert built[1]['options'] == [
        {'key': 'build-verbosity', 'value': '1'},
        {'key': 'archs', 'value': 'all'}]
    # A folder is shown as it was typed, not as the machine has it.
    assert {'key': 'ANDROID_HOME', 'value': '~/sdk'} \
        in built[2]['environment']
    assert str(tmp_path) not in str(built)
    assert builds.built_with(added, chosen, '2.3.2', ()) == []


def test_a_setting_is_taken_as_it_is_written(tmp_path: Path) -> None:
    written = {'A': 'C:\\Android\\Sdk', 'B': 'a "q" b', 'C': 'cost $HOME `x`',
               'D': '/Users/x y/sdk'}
    config = configured(tmp_path, {}, settings.of({'variables': [
        {'name': name, 'value': value} for name, value in written.items()]}))
    # As cibuildwheel reads the table: `NAME="value"`, the way bash does.
    read = parse_environment(' '.join(
        '{}="{}"'.format(name, value)
        for name, value in config['macos']['environment'].items()))
    assert read.as_dictionary({'HOME': '/home'}) == {
        'HOME': '/home', **written}


def test_a_build_runs_with_the_settings_and_this_python(
        monkeypatch: pytest.MonkeyPatch) -> None:
    import os
    import sys
    monkeypatch.setenv('PATH', '/usr/bin')
    env = builds.environment(settings.of({
        'values': {'ANDROID_HOME': '/sdk'},
        'variables': [{'name': 'USE_X', 'value': '1'}]}))
    assert env['ANDROID_HOME'] == '/sdk' and env['USE_X'] == '1'
    assert env['PATH'].split(os.pathsep) == [
        str(Path(sys.executable).parent), '/usr/bin']
