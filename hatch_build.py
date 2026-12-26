from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class GuiBuildHook(BuildHookInterface):
    # A wheel carries the page of the GUI: the NucleantUI app in gui/, built
    # for WebAssembly by tools/build_gui.py, as projectk/web. An editable
    # install has none; there the page is served from build/web.

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        if version == 'editable':
            return
        root = Path(self.root)
        web = root / 'build' / 'web'
        # From an sdist that already carries the page, it is taken as it is.
        if (root / 'gui' / 'Package.swift').is_file():
            subprocess.run(
                [sys.executable, str(root / 'tools' / 'build_gui.py'),
                 '--output', str(web)],
                check=True)
        if not (web / 'index.html').is_file():
            raise RuntimeError('the page of the GUI was not built: no '
                               '{}'.format(web / 'index.html'))
        build_data['force_include'][str(web)] = 'projectk/web'
