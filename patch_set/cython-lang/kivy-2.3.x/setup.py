# The builder and the parser of the kv language are built: Cython is told of
# kivy/lang/builder.pyx and parser.pyx, and their stubs go into the wheel
# beside what is built of them.
#
# Both are edits, which go where the code they name is: another patch of
# setup.py can come before this one or after it.
#
# setup.py has a merge() of its own, so the names of py_patcher are in `p`.
import py_patcher as p  # type: ignore

p.insert_after(
    'sources = ...',
    "sources['lang/parser.pyx'] = base_flags\n"
    "sources['lang/builder.pyx'] = base_flags")

p.replace(
    "glob_paths('*.pxd', '*.pxi')",
    "glob_paths('*.pxd', '*.pxi', 'lang/*.pyi')")
