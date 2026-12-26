from __future__ import annotations

import secrets
import sys
import threading
from typing import Any

from .. import builds, kivy_releases, merge, patch_sets
from ..builds import BuildError, BuildJob, BuildRequest
from ..kivy_releases import ReleaseError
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
                versions = self._versions = kivy_releases.versions(
                    self.project.work / 'releases.json')
            return versions

    def state(self) -> dict[str, Any]:
        self.project.prepare()
        error = ''
        try:
            versions = self.versions()
        except ReleaseError as failure:
            versions, error = [], str(failure)
        job = self._jobs[-1] if self._jobs else None
        return {
            'project': str(self.project.root),
            'wheelhouse': str(self.project.wheelhouse),
            'error': error,
            'versions': versions,
            'tree': [self._node(node, versions) for node in self.tree],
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

    def _node(self, node: PatchNode, versions: list[str]) -> dict[str, Any]:
        return {
            'name': node.name,
            'title': node.title,
            'description': node.description,
            # A patch: the releases it is for, as its manifest says it and
            # as those of the releases on offer, so the page has no version
            # specifiers to read.
            'kivy': node.kivy,
            'versions': [version for version in versions
                         if node.is_for(version)],
            # A group: what is under it.
            'children': [self._node(child, versions)
                         for child in node.children],
        }

    def wheels(self) -> list[str]:
        return sorted(
            path.name for path in self.project.wheelhouse.glob('*.whl'))

    def preview(self, kivy: str, names: list[str]) -> dict[str, Any]:
        # What the patches come to as one patch, without touching a source.
        chosen = patch_sets.select(self.tree, names, kivy)
        merged = merge.merge(chosen, kivy, self.project.work / 'preview')
        return {
            'files': [{'path': file.path, 'patches': file.patches}
                      for file in merged.files],
            'cibuildwheel': merged.cibuildwheel,
            # The same, a line for each value, for the page to show.
            'settings': [{'key': key, 'value': value}
                         for key, value in _flat(merged.cibuildwheel)],
        }

    def start(self, request: BuildRequest) -> BuildJob:
        request.check()
        patch_sets.select(self.tree, list(request.patches), request.kivy)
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
