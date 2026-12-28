from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomli_w


class SettingsError(Exception):
    pass


@dataclass(frozen=True)
class Option:
    # The variable of the environment it sets, for every build.
    name: str
    title: str
    # `folder` or `text`: what its value is. `switch`: 1 or 0, a part of
    # Kivy that is in the build or not.
    kind: str
    # The platforms it is for; none: all of them.
    platforms: tuple[str, ...] = ()
    # What a build takes when it is not set, in a word or two.
    default: str = ''


OPTIONS: tuple[Option, ...] = (
    Option('ANDROID_HOME', 'Android SDK', 'folder', ('android',)),
    Option('ANDROID_NDK_HOME', 'Android NDK', 'folder', ('android',),
           'newest in the SDK'),
    Option('ANDROID_API_LEVEL', 'Android API level', 'text', ('android',),
           '24'),
    Option('IPHONEOS_DEPLOYMENT_TARGET', 'iOS deployment target', 'text',
           ('ios',), '13.0'),
    Option('MACOSX_DEPLOYMENT_TARGET', 'macOS deployment target', 'text',
           ('macos',)),
    # What of Kivy is in a build. Kivy's setup.py reads each as 1 or 0 on
    # the platforms that have it; one that is not set is as the patches say
    # it, else as setup.py finds it.
    Option('USE_SDL2', 'SDL2', 'switch'),
    Option('USE_GSTREAMER', 'GStreamer', 'switch',
           ('macos', 'linux', 'windows')),
    Option('USE_PANGOFT2', 'Pango', 'switch', ('macos', 'linux')),
    Option('USE_X11', 'X11', 'switch', ('linux',)),
    Option('USE_WAYLAND', 'Wayland', 'switch', ('linux',)),
    Option('USE_AVFOUNDATION', 'AVFoundation', 'switch', ('macos', 'ios')),
)

# What a switch can be set to.
SWITCH: tuple[str, ...] = ('1', '0')

_OPTION: dict[str, Option] = {option.name: option for option in OPTIONS}

_NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')


def inherited(name: str) -> str:
    # What a build has for an option that is not set here: what the
    # environment this runs in says. Nothing is looked for on the machine:
    # where a tool is, is said, not guessed.
    return os.environ.get(name, '')


@dataclass
class Settings:
    # What is set for the builds of a project, kept in its .projectk.

    # By the name of the option; one that is not set is not in it.
    values: dict[str, str] = field(default_factory=dict)
    # Any other variable of the environment, in the order they were added.
    variables: list[tuple[str, str]] = field(default_factory=list)

    def check(self) -> None:
        known = {option.name for option in OPTIONS}
        for name, value in self.values.items():
            if name not in known:
                raise SettingsError('there is no option {}'.format(name))
            _check_value(name, value)
            if _OPTION[name].kind == 'switch' and value not in SWITCH:
                raise SettingsError(
                    '{} is 1 or 0, not {!r}'.format(name, value))
        seen: set[str] = set()
        for name, value in self.variables:
            if not _NAME.match(name):
                raise SettingsError(
                    '{!r} is no name for a variable of the environment: '
                    'letters, digits and _, no digit first'.format(name))
            if name in known:
                raise SettingsError(
                    '{} is an option above: set it there'.format(name))
            if name in seen:
                raise SettingsError('{} is set twice'.format(name))
            seen.add(name)
            _check_value(name, value)

    def set(self, name: str) -> str:
        # What is set here for an option. A folder can be written from the
        # home folder, as ~/sdk.
        value = self.values.get(name, '')
        option = _OPTION.get(name)
        if value and option is not None and option.kind == 'folder':
            return os.path.expanduser(value)
        return value

    def value(self, name: str) -> str:
        # What a build has for an option: what is set here, else what the
        # environment this runs in says.
        return self.set(name) or inherited(name)

    def environment(
            self, platform: str | None = None, shown: bool = False,
    ) -> dict[str, str]:
        # The variables a build gets from what is set here. With a
        # platform: those that are for it, which is what goes into its part
        # of the configuration. Without one: what cibuildwheel itself is
        # started with, which a part of Kivy is nothing to; that goes only
        # to the platforms that have it. `shown`: as it was written, for
        # the page.
        environment: dict[str, str] = {}
        for option in OPTIONS:
            if platform is None and option.kind == 'switch':
                continue
            value = self.values.get(option.name, '') if shown \
                else self.set(option.name)
            if value and (platform is None or not option.platforms
                          or platform in option.platforms):
                environment[option.name] = value
        environment.update(self.variables)
        return environment

    def trouble(self, name: str) -> str:
        # What is wrong with an option as it is, in a word or two.
        if name == 'ANDROID_HOME':
            sdk = self.value(name)
            if not sdk:
                return 'required'
            if not Path(sdk).is_dir():
                return 'no folder'
        return ''

    def problem(self, platform: str) -> str:
        # Why a build for the platform cannot start, or nothing.
        if platform == 'android':
            trouble = self.trouble('ANDROID_HOME')
            if trouble == 'required':
                return 'Android needs the Android SDK: see Settings'
            if trouble:
                return 'The Android SDK is no folder: see Settings'
        return ''

    def state(self) -> dict[str, Any]:
        # For the page. No path of the machine is in it but what was typed.
        return {
            'options': [{
                'name': option.name,
                'title': option.title,
                'kind': option.kind,
                'platforms': list(option.platforms),
                'value': self.values.get(option.name, ''),
                # What the empty field says: the variable of the
                # environment a build takes, or what it takes without one.
                'placeholder': '$' + option.name
                if inherited(option.name) else option.default,
                'problem': self.trouble(option.name),
            } for option in OPTIONS],
            'variables': [{'name': name, 'value': value}
                          for name, value in self.variables],
        }


def _check_value(name: str, value: str) -> None:
    if '\n' in value or '\r' in value or '\0' in value:
        raise SettingsError('{} is one line'.format(name))


def of(data: dict[str, Any]) -> Settings:
    # From what the page or the file says:
    # {"values": {name: value}, "variables": [{"name": ..., "value": ...}]}
    values = data.get('values', {})
    variables = data.get('variables', [])
    if not isinstance(values, dict) or not isinstance(variables, list):
        raise SettingsError('settings are `values` and `variables`')
    settings = Settings()
    for name, value in values.items():
        if str(value).strip():
            settings.values[str(name)] = str(value).strip()
    for entry in variables:
        if not isinstance(entry, dict):
            raise SettingsError('a variable is a name and a value')
        name = str(entry.get('name', '')).strip()
        # A row that has no name yet is not kept.
        if name:
            settings.variables.append((name, str(entry.get('value', ''))))
    settings.check()
    return settings


def load(file: Path) -> Settings:
    if not file.is_file():
        return Settings()
    try:
        with open(file, 'rb') as fd:
            return of(tomllib.load(fd))
    except (OSError, tomllib.TOMLDecodeError, SettingsError) as error:
        raise SettingsError('{}: {}'.format(file.name, error)) from None


def save(settings: Settings, file: Path) -> None:
    settings.check()
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(tomli_w.dumps({
        'values': dict(settings.values),
        'variables': [{'name': name, 'value': value}
                      for name, value in settings.variables],
    }), encoding='utf-8')
