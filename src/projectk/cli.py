from __future__ import annotations

import argparse
import logging
import secrets
import sys
import threading
import webbrowser
from collections.abc import Sequence
from pathlib import Path

from . import builds, export, kivy_source, patch_sets, settings
from .builds import BuildError, BuildRequest, Cancelled, Runner
from .export import ExportError
from .kivy_source import Source, SourceError
from .patch_sets import PatchSetError
from .paths import EXPORT, Project, patch_sets_root
from .settings import SettingsError

HOST: str = '127.0.0.1'
PORT: int = 8000


def say(line: str) -> None:
    print(line, flush=True)


def serve(project: Project, port: int, browser: bool) -> int:
    import django
    from django.conf import settings
    from django.core.servers.basehttp import (
        ThreadedWSGIServer, WSGIRequestHandler)
    from django.core.wsgi import get_wsgi_application

    from .server.workspace import Workspace, use

    settings.configure(
        DEBUG=False,
        SECRET_KEY=secrets.token_urlsafe(32),
        # Only this machine, and by no other name: a page of another site
        # cannot reach the routes through a name of its own.
        ALLOWED_HOSTS=[HOST, 'localhost'],
        ROOT_URLCONF='projectk.server.urls',
        MIDDLEWARE=['projectk.server.views.known_host'],
        INSTALLED_APPS=[],
        LOGGING_CONFIG=None,
    )
    django.setup()
    # A line for every request would bury what the builds print.
    logging.getLogger('django.server').setLevel(logging.WARNING)
    use(Workspace(project))

    try:
        server = ThreadedWSGIServer((HOST, port), WSGIRequestHandler)
    except OSError:
        # The port is taken: any free one.
        server = ThreadedWSGIServer((HOST, 0), WSGIRequestHandler)
    server.set_app(get_wsgi_application())
    url = 'http://{}:{}/'.format(HOST, server.server_address[1])
    say('ProjectK for {}'.format(project.root))
    say('wheels go to {}'.format(project.wheelhouse))
    say('serving {}  (Ctrl-C to stop)'.format(url))
    if browser:
        threading.Timer(0.3, webbrowser.open, (url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def source_of(args: argparse.Namespace) -> Source:
    # One of them: a version, --branch or --commit.
    given = [Source(kind, value) for kind, value in (
        ('version', args.kivy), ('branch', args.branch),
        ('commit', args.commit)) if value]
    if len(given) != 1:
        raise SourceError(
            'name the Kivy to build once: a version like 2.3.2, '
            '--branch or --commit')
    return given[0]


def request_of(args: argparse.Namespace) -> BuildRequest:
    return BuildRequest(
        source=source_of(args),
        patches=tuple(args.patch),
        platforms=tuple(args.platform) or (builds.host_platform(),),
        pythons=tuple(args.python) or (builds.HOST_PYTHON,))


def build(project: Project, args: argparse.Namespace) -> int:
    tree = patch_sets.discover(patch_sets_root())
    runner = Runner(say)
    try:
        # What the GUI has set for the builds of this project.
        chosen = settings.load(project.settings)
        if args.command == 'patch':
            builds.prepare(request_of(args), project, tree, runner, chosen)
        else:
            builds.build(request_of(args), project, tree, runner, chosen)
    except KeyboardInterrupt:
        runner.cancel()
        return 130
    except (BuildError, PatchSetError, SourceError, SettingsError,
            Cancelled) as error:
        say('error: {}'.format(error))
        return 1
    return 0


def export_patches(project: Project, args: argparse.Namespace) -> int:
    # The patches as the one patch they come to, in a folder that is kept:
    # what patches Kivy later needs PyPatcher and that folder, and not this.
    tree = patch_sets.discover(patch_sets_root())
    out = (args.to or project.export).resolve()
    try:
        source = source_of(args)
        done = export.export(
            source, export.version_of(source), tree, list(args.patch), out)
    except (BuildError, ExportError, PatchSetError, SourceError) as error:
        say('error: {}'.format(error))
        return 1
    say('== Kivy {} with {}'.format(done.version, ', '.join(done.patches)))
    for file in done.files:
        say(file.line)
    say('== exported to {}'.format(done.folder))
    if done.files:
        say('to patch Kivy with it: python -m py_patcher {} <source of Kivy> '
            '--in-place'.format(done.folder / export.PATCH))
    else:
        say('no file of Kivy is patched: there is no {}'.format(export.PATCH))
    if done.configured:
        say('{} is what the patches add to the build'.format(export.CONFIG))
    return 0


def patches() -> int:
    # The tree of patches, a group above what is in it.
    def show(node: patch_sets.PatchNode, depth: int) -> None:
        say('{:44} {:16} {}'.format(
            '  ' * depth + node.name.rsplit('/', 1)[-1],
            '' if node.is_group else 'Kivy ' + node.kivy, node.title))
        for child in node.children:
            show(child, depth + 1)

    for node in patch_sets.discover(patch_sets_root()):
        show(node, 0)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog='projectk',
        description='Builds Kivy wheels from a release, a branch or a '
                    'commit and the patches picked for it, into '
                    './wheelhouse. Without a command, '
                    'serves the GUI and opens it in the browser.')
    parser.add_argument(
        '--project', type=Path, default=Path.cwd(),
        help='the project folder (default: where it is started)')
    parser.add_argument(
        '--port', type=int, default=PORT,
        help='the port of the GUI (default: {})'.format(PORT))
    parser.add_argument(
        '--no-browser', action='store_true',
        help='serve the GUI without opening it')
    commands = parser.add_subparsers(dest='command')
    commands.add_parser('patches', help='list the tree of patches')
    for name, text in (
            ('build', 'patch Kivy and build its wheels'),
            ('patch', 'patch Kivy and stop there'),
            ('export', 'write the patches for a Kivy into a folder, as the '
                       'one patch PyPatcher takes')):
        command = commands.add_parser(name, help=text)
        command.add_argument(
            'kivy', nargs='?', default='',
            help='the release of Kivy, like 2.3.2 ({} and up)'.format(
                kivy_source.OLDEST))
        command.add_argument(
            '--branch', default='', metavar='NAME',
            help='a branch of {} instead, like master'.format(
                kivy_source.REPOSITORY))
        command.add_argument(
            '--commit', default='', metavar='ID',
            help='a commit of {} instead'.format(kivy_source.REPOSITORY))
        command.add_argument(
            '--patch', action='append', default=[], metavar='NAME',
            help='a patch, or a group for all that is in it, like '
                 'kivy-vulkan or kivy-vulkan/no-sdl')
        if name == 'export':
            # Nothing is built: there is no platform and no Python to it.
            command.add_argument(
                '--to', type=Path, metavar='FOLDER',
                help='where it goes (default: {} in the project)'.format(
                    EXPORT))
            continue
        command.add_argument(
            '--platform', action='append', default=[], metavar='NAME',
            choices=[platform.name for platform in builds.PLATFORMS],
            help='a platform of cibuildwheel (default: this machine)')
        command.add_argument(
            '--python', action='append', default=[], metavar='TAG',
            choices=list(builds.PYTHONS),
            help='a Python, like cp313 (default: {})'.format(
                builds.HOST_PYTHON))
    args = parser.parse_args(argv)

    project = Project(args.project)
    if args.command == 'patches':
        return patches()
    if args.command in ('build', 'patch'):
        return build(project, args)
    if args.command == 'export':
        return export_patches(project, args)
    return serve(project, args.port, not args.no_browser)


if __name__ == '__main__':
    sys.exit(main())
