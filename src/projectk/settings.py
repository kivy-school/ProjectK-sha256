from __future__ import annotations

import os
import re
import sys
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
    description: str
    # `folder` or `text`: what its value is.
    kind: str
    # The platforms it is for; none: all of them.
    platforms: tuple[str, ...] = ()
    # What a build takes when it is not set and nothing is found.
    default: str = ''


OPTIONS: tuple[Option, ...] = (
    Option(
        'ANDROID_HOME', 'Android SDK',
        'The folder of the Android SDK. cibuildwheel builds for Android '
        'with it.', 'folder', ('android',)),
    Option(
        'ANDROID_NDK_HOME', 'Android NDK',
        'The folder of the NDK that what a patch builds for Android is '
        'built with, like SDL2.', 'folder', ('android',),
        'the newest in ndk/ of the SDK'),
    Option(
        'ANDROID_API_LEVEL', 'Android API level',
        'The oldest Android the wheels run on.', 'text', ('android',),
        '24'),
    Option(
        'IPHONEOS_DEPLOYMENT_TARGET', 'iOS deployment target',
        'The oldest iOS the wheels run on.', 'text', ('ios',), '13.0'),
    Option(
        'MACOSX_DEPLOYMENT_TARGET', 'macOS deployment target',
        'The oldest macOS the wheels run on.', 'text', ('macos',),
        'what the Python it is built for runs on'),
)

_NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')


def _sdk_folders() -> list[Path]:
    # Where an Android SDK is when no ANDROID_HOME says it: the one of the
    # kivy-school tools, then the one of Android Studio.
    home = Path.home()
    folders = [home / '.kivyschool' / 'android-sdk']
    if sys.platform == 'darwin':
        folders.append(home / 'Library' / 'Android' / 'sdk')
    elif sys.platform == 'win32':
        local = os.environ.get('LOCALAPPDATA')
        if local:
            folders.append(Path(local) / 'Android' / 'Sdk')
    else:
        folders.append(home / 'Android' / 'Sdk')
    return folders


def found(name: str) -> str:
    # What a build takes for an option that is not set here: what the
    # environment this runs in has, or what is found on the machine.
    said = os.environ.get(name, '')
    if said:
        return said
    if name == 'ANDROID_HOME':
        return next((str(folder) for folder in _sdk_folders()
                     if folder.is_dir()), '')
    return ''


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

    def value(self, name: str) -> str:
        # What a build has for an option: what is set, else what is found.
        return self.values.get(name, '') or found(name)

    def environment(self, platform: str | None = None) -> dict[str, str]:
        # The variables a build gets. With a platform: those that are for
        # it, which is what goes into its part of the configuration.
        environment: dict[str, str] = {}
        for option in OPTIONS:
            value = self.value(option.name)
            if value and (platform is None or not option.platforms
                          or platform in option.platforms):
                environment[option.name] = value
        environment.update(self.variables)
        return environment

    def problem(self, platform: str) -> str:
        # Why a build for the platform cannot start, or nothing.
        if platform == 'android':
            sdk = self.value('ANDROID_HOME')
            if not sdk:
                return ('Android wheels need the Android SDK: set its '
                        'folder in the settings')
            if not Path(sdk).is_dir():
                return 'the Android SDK is set to {}, which is no ' \
                       'folder'.format(sdk)
        return ''

    def state(self) -> dict[str, Any]:
        # For the page.
        return {
            'options': [{
                'name': option.name,
                'title': option.title,
                'description': option.description,
                'kind': option.kind,
                'platforms': list(option.platforms),
                'value': self.values.get(option.name, ''),
                # What a build takes while nothing is set.
                'found': found(option.name),
                # And what it takes when nothing is found either, in words.
                'fallback': option.default,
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
        raise SettingsError('{}: {}'.format(file, error)) from None


def save(settings: Settings, file: Path) -> None:
    settings.check()
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(tomli_w.dumps({
        'values': dict(settings.values),
        'variables': [{'name': name, 'value': value}
                      for name, value in settings.variables],
    }), encoding='utf-8')
