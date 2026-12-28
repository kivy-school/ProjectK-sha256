from __future__ import annotations

import secrets
import sys
import threading
from typing import Any

from .. import builds, export, kivy_source, merge, patch_sets, settings
from ..builds import BuildError, BuildJob, BuildRequest
from ..kivy_source import Source, SourceError
from ..patch_sets import PatchNode
from ..paths import Project, patch_sets_root, shown
from ..settings import Settings, SettingsError


class Workspace:
    # What the routes work on: the project the server was started in, the
    # tree of patches, and the builds of this run.

    def __init__(self, project: Project) -> None:
        self.project: Project = project
        self.tree: list[PatchNode] = patch_sets.discover(patch_sets_root())
        # What the page has to send back with every call: see views.py.
        self.token: str = secrets.token_urlsafe(32)
        self._jobs: list[BuildJob] = []
        self._versions: list[str] | None = None
        self._lock: threading.Lock = threading.Lock()
        # What is set for the builds; a file that cannot be read is said
        # on the page, and nothing is set until it is saved again.
        self.settings: Settings = Settings()
        self.settings_error: str = ''
        try:
            self.settings = settings.load(project.settings)
        except SettingsError as error:
            self.settings_error = str(error)

    def versions(self) -> list[str]:
        with self._lock:
            versions = self._versions
            if versions is None:
                versions = self._versions = kivy_source.versions(
                    self.project.work / 'releases.json')
            return versions

    def state(self) -> dict[str, Any]:
        self.project.prepare()
        error = ''
        try:
            versions = self.versions()
        except SourceError as failure:
            versions, error = [], str(failure)
        job = self._jobs[-1] if self._jobs else None
        return {
            'project': shown(self.project.root),
            'wheelhouse': shown(self.project.wheelhouse),
            # Where an export of the patches goes.
            'exportFolder': shown(self.project.export),
            'error': error or self.settings_error,
            # The releases of Kivy this works with, the newest first, and
            # the oldest it takes.
            'versions': versions,
            'oldest': str(kivy_source.OLDEST),
            'repository': kivy_source.REPOSITORY,
            'tree': [self._node(node) for node in self.tree],
            'platforms': [{
                'name': platform.name,
                'title': platform.title,
                'available': sys.platform in platform.hosts,
                'needs': platform.needs,
                # Why a build for it cannot start as things are set.
                'problem': self.settings.problem(platform.name),
                # The Pythons cibuildwheel builds for it.
                'pythons': list(builds.PLATFORM_PYTHONS.get(platform.name, ())),
            } for platform in builds.PLATFORMS],
            'pythons': list(builds.PYTHONS),
            'hostPlatform': builds.host_platform(),
            'hostPython': builds.HOST_PYTHON,
            'wheels': self.wheels(),
            'build': job.number if job is not None else None,
            'settings': self.settings.state(),
        }

    def set_settings(self, data: dict[str, Any]) -> dict[str, Any]:
        # Checked, kept in the project, and in every build from now on.
        changed = settings.of(data)
        self.project.prepare()
        settings.save(changed, self.project.settings)
        with self._lock:
            self.settings = changed
            self.settings_error = ''
        return self.state()

    def _node(self, node: PatchNode) -> dict[str, Any]:
        return {
            'name': node.name,
            'title': node.title,
            'description': node.description,
            # A patch: the Kivy it is for, as its manifest says it. Whether
            # that is the Kivy that is picked, the preview says.
            'kivy': node.kivy,
            # A group: what is under it.
            'children': [self._node(child) for child in node.children],
        }

    def version_of(self, source: Source) -> str:
        return kivy_source.version_of(source, self.versions())

    def wheels(self) -> list[str]:
        return sorted(
            path.name for path in self.project.wheelhouse.glob('*.whl'))

    def preview(
            self, source: Source, names: list[str],
            platforms: tuple[str, ...] | None = None,
    ) -> dict[str, Any]:
        # Which Kivy the source is, the patches that are for it, and what
        # those of the named ones come to as one patch, without touching a
        # source. A named patch that is not for it is left out: the page
        # names what was enabled for the Kivy picked before. And what each
        # of the platforms is built with as things are set; when none is
        # named, every platform.
        version = self.version_of(source)
        known = [platform.name for platform in builds.PLATFORMS]
        for name in platforms or ():
            if name not in known:
                raise BuildError('there is no platform {}'.format(name))
        offered = [patch.name for top in self.tree for patch in top.leaves()
                   if patch.is_for(version)]
        chosen = patch_sets.fitting(self.tree, names, version)
        merged = merge.merge(chosen, version, self.project.work / 'preview')
        # As the patches say it: {cache} is not a folder of this machine
        # until a build runs.
        added = merged.cibuildwheel
        return {
            'version': version,
            'offered': offered,
            # `change`: whether the file is patched, added or removed.
            'files': [{'path': file.path, 'patches': file.patches,
                       'change': file.change} for file in merged.files],
            'cibuildwheel': added,
            # What this Kivy starts from, what the patches add to it and
            # what is set, as each platform comes to be built with it.
            'platforms': builds.built_with(
                added, self.settings, version,
                tuple(known) if platforms is None else platforms),
        }

    def export(self, source: Source, names: list[str]) -> dict[str, Any]:
        # The named patches as the one patch they come to for the source,
        # in the folder of the project that is kept for it: what PyPatcher
        # patches Kivy with where this is not. As a build, and unlike the
        # preview, it refuses a named patch that is not for this Kivy.
        version = self.version_of(source)
        with self._lock:
            # One at a time: they write the same folder.
            done = export.export(
                source, version, self.tree, names, self.project.export)
        return {
            'folder': shown(done.folder),
            'version': done.version,
            'files': len(done.files),
        }

    def start(self, request: BuildRequest) -> BuildJob:
        builds.check(request, self.settings)
        # Refused now, not minutes into the build.
        patch_sets.select(
            self.tree, list(request.patches), self.version_of(request.source))
        with self._lock:
            # One at a time: they share the source they patch.
            if self._jobs and self._jobs[-1].status == 'running':
                raise BuildError('a build is running already')
            job = BuildJob(
                len(self._jobs) + 1, request, self.project, self.tree,
                self.settings)
            self._jobs.append(job)
            return job

    def job(self, number: int) -> BuildJob | None:
        with self._lock:
            if 1 <= number <= len(self._jobs):
                return self._jobs[number - 1]
            return None


_workspace: Workspace | None = None


def use(workspace: Workspace) -> None:
    global _workspace
    _workspace = workspace


def current() -> Workspace:
    if _workspace is None:
        raise RuntimeError('the server has no workspace')
    return _workspace
