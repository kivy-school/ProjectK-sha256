from __future__ import annotations

import secrets
import sys
import threading
from typing import Any

from .. import builds, kivy_source, merge, patch_sets
from ..builds import BuildError, BuildJob, BuildRequest
from ..kivy_source import Source, SourceError
from ..patch_sets import PatchNode
from ..paths import Project, patch_sets_root


def _flat(table: dict[str, Any], above: str = '') -> list[tuple[str, str]]:
    # A table of TOML as `linux.environment.USE_X11`, `0` pairs.
    pairs: list[tuple[str, str]] = []
    for key, value in table.items():
        name = '{}.{}'.format(above, key) if above else key
        if isinstance(value, dict):
            pairs.extend(_flat(value, name))
        elif isinstance(value, list):
            pairs.append((name, ', '.join(str(item) for item in value)))
        else:
            pairs.append((name, str(value)))
    return pairs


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
            'project': str(self.project.root),
            'wheelhouse': str(self.project.wheelhouse),
            'error': error,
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
                # The Pythons cibuildwheel builds for it.
                'pythons': list(builds.PLATFORM_PYTHONS.get(platform.name, ())),
            } for platform in builds.PLATFORMS],
            'pythons': list(builds.PYTHONS),
            'hostPlatform': builds.host_platform(),
            'hostPython': builds.HOST_PYTHON,
            'wheels': self.wheels(),
            'build': job.number if job is not None else None,
        }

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

    def preview(self, source: Source, names: list[str]) -> dict[str, Any]:
        # Which Kivy the source is, the patches that are for it, and what
        # those of the named ones come to as one patch, without touching a
        # source. A named patch that is not for it is left out: the page
        # names what was enabled for the Kivy picked before.
        version = self.version_of(source)
        offered = [patch.name for top in self.tree for patch in top.leaves()
                   if patch.is_for(version)]
        chosen = patch_sets.fitting(self.tree, names, version)
        merged = merge.merge(chosen, version, self.project.work / 'preview')
        return {
            'version': version,
            'offered': offered,
            'files': [{'path': file.path, 'patches': file.patches}
                      for file in merged.files],
            'cibuildwheel': merged.cibuildwheel,
            # The same, a line for each value, for the page to show.
            'settings': [{'key': key, 'value': value}
                         for key, value in _flat(merged.cibuildwheel)],
        }

    def start(self, request: BuildRequest) -> BuildJob:
        request.check()
        # Refused now, not minutes into the build.
        patch_sets.select(
            self.tree, list(request.patches), self.version_of(request.source))
        with self._lock:
            # One at a time: they share the source they patch.
            if self._jobs and self._jobs[-1].status == 'running':
                raise BuildError('a build is running already')
            job = BuildJob(
                len(self._jobs) + 1, request, self.project, self.tree)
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
