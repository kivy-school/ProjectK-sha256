from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .patch_sets import PatchNode, PatchSetError

# What PyPatcher reads as a patch; any other file in a set is left out.
PATCH_SUFFIXES: tuple[str, ...] = ('.py', '.pyi', '.pyx', '.pxd', '.pxi')

# What PyPatcher calls it when a patch file is about the whole file, said at
# its top level: Kivy has no such file and this is it, or Kivy's own is taken
# out.
ADD_FILE: str = 'add_file'
REMOVE_FILE: str = 'remove_file'
# What each does to the file, and what a patch that says it does.
_WHOLE: dict[str, tuple[str, str]] = {
    ADD_FILE: ('added', 'adds'), REMOVE_FILE: ('removed', 'removes')}
_WHOLE_FILE = re.compile(
    r'(?m)^(?:\w+\.)?({})\(\s*\)'.format('|'.join(_WHOLE)))


def change(text: str) -> str:
    # What a patch file does to the file of Kivy it is for: `patched`,
    # `added` or `removed`.
    whole = _WHOLE_FILE.search(text)
    return _WHOLE[whole.group(1)][0] if whole is not None else 'patched'


@dataclass
class MergedFile:
    # Relative to the folder of the merged patch, as in Kivy's source.
    path: str
    # The patches it is made of, in the order they are merged in.
    patches: list[str]
    # What they do to the file: `patched`, `added` or `removed`.
    change: str = 'patched'

    @property
    def line(self) -> str:
        # In a line, as a build and an export print it: the file, the
        # patches, and what they do to it when that is not patching.
        return '{}  ({}){}'.format(
            self.path, ' + '.join(self.patches),
            '' if self.change == 'patched' else '  ' + self.change)


@dataclass
class Merged:
    folder: Path
    files: list[MergedFile] = field(default_factory=list)
    cibuildwheel: dict[str, Any] = field(default_factory=dict)


def _leading(text: str) -> tuple[list[str], str]:
    # The comments and blank lines above the first statement, and the rest.
    # A `#!` line or a `# cython:` setting up there has a meaning.
    lines = text.splitlines(keepends=True)
    count = 0
    for line in lines:
        if line.strip() and not line.lstrip().startswith('#'):
            break
        count += 1
    return [line.rstrip() for line in lines[:count]], ''.join(lines[count:])


def join(parts: list[tuple[str, str]]) -> str:
    # One patch file from the patch files several patches have for one file
    # of Kivy: `parts` is (name of the patch, text of its file). PyPatcher
    # merges the statements of a patch into the file one by one, so the
    # patches' statements after each other say the same as the patches
    # applied in turn.
    if len(parts) == 1:
        return parts[0][1]
    for name, text in parts:
        whole = _WHOLE_FILE.search(text)
        if whole is not None:
            raise PatchSetError(
                '{} {} this file with {}(), so no other patch can change '
                'it: {}'.format(
                    name, _WHOLE[whole.group(1)][1], whole.group(1),
                    ', '.join(name for name, _ in parts)))
    top: list[str] = []
    bodies: list[str] = []
    for name, text in parts:
        comments, rest = _leading(text.replace('\r\n', '\n'))
        for line in comments:
            if line and line not in top:
                top.append(line)
        bodies.append('# ---- patch: {} ----\n{}'.format(
            name, rest if rest.endswith('\n') else rest + '\n'))
    return '\n'.join(top + [''] if top else []) + '\n\n'.join(bodies)


def merge_config(base: dict[str, Any], more: dict[str, Any]) -> dict[str, Any]:
    # Tables are merged key by key, a list is added to, any other value is
    # replaced: the patch that comes later has the last word.
    merged = dict(base)
    for key, value in more.items():
        current = merged.get(key)
        if isinstance(current, dict) and isinstance(value, dict):
            merged[key] = merge_config(current, value)
        elif isinstance(current, list) and isinstance(value, list):
            merged[key] = current + [item for item in value
                                     if item not in current]
        else:
            merged[key] = value
    return merged


def merge(patches: list[PatchNode], version: str, out: Path) -> Merged:
    # What the patches have for this release of Kivy, as one folder of
    # patch files for PyPatcher: the one big patch. `out` is made again
    # from nothing.
    parts: dict[str, list[tuple[str, str]]] = {}
    merged = Merged(out)
    for patch in patches:
        if not patch.is_for(version):
            raise PatchSetError('{} has no patches for Kivy {}'.format(
                patch.name, version))
        folder = patch.folder_for(version)
        for path in sorted(folder.rglob('*')) if folder is not None else ():
            if path.is_file() and path.suffix in PATCH_SUFFIXES:
                parts.setdefault(
                    path.relative_to(folder).as_posix(), []).append(
                        (patch.name, path.read_text(encoding='utf-8')))
        merged.cibuildwheel = merge_config(
            merged.cibuildwheel, patch.cibuildwheel)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for relative in sorted(parts):
        try:
            text = join(parts[relative])
        except PatchSetError as error:
            raise PatchSetError('{}: {}'.format(relative, error)) from None
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
        merged.files.append(MergedFile(
            relative, [name for name, _ in parts[relative]], change(text)))
    return merged
