#!/usr/bin/env python3
# The page of the GUI
# ===================
#
# The GUI is the NucleantUI app in gui/, built for WebAssembly and laid out
# as a web page that the `projectk` command serves::
#
#     uv run tools/build_gui.py              # into build/web, optimised
#     uv run tools/build_gui.py --debug      # faster to build, larger
#
# A wheel is built with it (hatch_build.py), so `uv build` needs what this
# needs: a swift.org toolchain and its WebAssembly Swift SDK
# (https://www.swift.org/documentation/articles/wasm-getting-started.html).
#
# The page is laid out by NucleantApplication's own script, taken from the
# checkout the app is built against, so the page and the app always fit.

# /// script
# requires-python = ">=3.11"
# ///

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT: Path = Path(__file__).resolve().parent.parent
GUI: Path = ROOT / 'gui'
PRODUCT: str = 'ProjectK'
# Where the wasm build of the package is kept, and with it the checkouts.
SCRATCH: Path = GUI / '.build' / 'wasm'
LAYOUT_SCRIPT: Path = (
    SCRATCH / 'checkouts' / 'NucleantApplication' / 'scripts'
    / 'build_wasm_app.py')


def log(message: str) -> None:
    print('[gui] {}'.format(message), flush=True)


def run(command: Sequence[str], env: dict[str, str]) -> None:
    log(' '.join(command))
    subprocess.run(command, check=True, env=env)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description='Builds the page of the GUI.')
    parser.add_argument(
        '--output', type=Path, default=ROOT / 'build' / 'web',
        help='where the page is put (default: build/web)')
    parser.add_argument(
        '--debug', action='store_true',
        help='a debug build: faster to build, larger and slower to run')
    args = parser.parse_args(argv)

    swift = shutil.which('swift')
    if swift is None:
        raise SystemExit('swift is not on the path: it builds the GUI')
    # The Nucleant packages declare what the browser needs only under this.
    env = dict(os.environ, WASM_BUILD='1')
    run([swift, 'package', '--package-path', str(GUI),
         '--scratch-path', str(SCRATCH), 'resolve'], env)
    if not LAYOUT_SCRIPT.is_file():
        raise SystemExit('{} is not there'.format(LAYOUT_SCRIPT))

    output: Path = args.output.resolve()
    if output.exists():
        shutil.rmtree(output)
    command = [
        sys.executable, str(LAYOUT_SCRIPT), PRODUCT,
        '--package-path', str(GUI), '--output', str(output)]
    if not args.debug:
        command.append('--release')
    run(command, env)
    log('done. The page is in {}'.format(output))
    return 0


if __name__ == '__main__':
    sys.exit(main())
