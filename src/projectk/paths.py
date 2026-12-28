from __future__ import annotations

from pathlib import Path

PACKAGE: Path = Path(__file__).resolve().parent
# The repository, when the package runs from a checkout of it.
CHECKOUT: Path = PACKAGE.parents[1]
# The folder of a project an export of the patches goes to when none is
# named: it is kept with the project, for what patches Kivy without this.
EXPORT: str = 'kivy-patch'


def _bundled(name: str, checkout: Path) -> Path:
    # In a wheel it is in the package; in a checkout it is where it is made.
    inside = PACKAGE / name
    return inside if inside.is_dir() else checkout


def patch_sets_root() -> Path:
    return _bundled('patch_set', CHECKOUT / 'patch_set')


def web_root() -> Path:
    return _bundled('web', CHECKOUT / 'build' / 'web')


def tools_root() -> Path:
    # What a build runs before cibuildwheel builds a wheel: `{tools}` in
    # the configuration of a build.
    return PACKAGE / 'tools'


def shown(path: Path) -> str:
    # A path as the page shows it: from the home folder as ~, so the name
    # of who runs it is not on the screen.
    try:
        return (Path('~') / path.relative_to(Path.home())).as_posix()
    except ValueError:
        return str(path)


class Project:
    # The folder `uv run projectk` was started in: a ksproject project.

    def __init__(self, root: Path) -> None:
        self.root: Path = root.resolve()
        self.wheelhouse: Path = self.root / 'wheelhouse'
        self.export: Path = self.root / EXPORT
        self.work: Path = self.root / '.projectk'
        # What a patch builds once and every later build uses: `{cache}`
        # in what a patch adds to the configuration of cibuildwheel.
        self.cache: Path = self.work / 'cache'
        self.settings: Path = self.work / 'settings.toml'

    def prepare(self) -> None:
        self.wheelhouse.mkdir(parents=True, exist_ok=True)
        self.work.mkdir(parents=True, exist_ok=True)
        ignore = self.work / '.gitignore'
        if not ignore.exists():
            ignore.write_text('*\n')
