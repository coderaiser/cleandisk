"""Architecture: which package may import which. The UI never leaks into the logic.

core  -> stdlib only            (scan, clean, config: no printing, no terminal)
cli   -> core                   (plain text view)
tui   -> core                   (full screen view, never the cli view)
system, __main__                (the only places that wire the layers together)
"""

import ast
from pathlib import Path

from tapify import test

ROOT = Path(__file__).parent
PREFIX = 'disc_cleaner'
TERMINAL = ('curses', 'termios', 'tty', 'readline', 'pty', 'select')
TOOLKIT = ('textual', 'rich')
PURE_TUI = ('state.py', 'view.py', 'format.py', 'texts.py')


def imported_modules(source):
    modules = set()

    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            modules.add(node.module)

    return modules


def called_names(source):
    return {
        node.func.id
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }


def is_inside(module, name):
    return module == name or module.startswith(f'{name}.')


def violations(package, forbidden, *, banned_calls=(), only=None):
    """Files of `package` that import a forbidden module or call a banned function."""
    found = []

    for path in sorted((ROOT / package).rglob('*.py')):
        if path.name.endswith('.spec.py') or (only and path.name not in only):
            continue

        source = path.read_text(encoding='utf-8')
        bad = [m for m in imported_modules(source) if any(is_inside(m, f) for f in forbidden)]
        bad += sorted(called_names(source) & set(banned_calls))

        if bad:
            found.append((f'{package}/{path.name}', sorted(bad)))

    return found


@test('boundaries: violations finds a forbidden import')
def _(t):
    source = 'import curses\nfrom disc_cleaner.cli import x\nimport os\n'
    result = sorted(imported_modules(source))
    expected = ['curses', 'disc_cleaner.cli', 'os']
    t.deep_equal(result, expected)
    t.end()


@test('boundaries: is_inside matches the package and its children only')
def _(t):
    names = ['disc_cleaner.cli', 'disc_cleaner.cli.report', 'disc_cleaner.client']
    expected = [True, True, False]
    t.deep_equal([is_inside(name, 'disc_cleaner.cli') for name in names], expected)
    t.end()


@test('boundaries: called_names sees plain calls only')
def _(t):
    result = sorted(called_names('print(1)\nx.y()\ninput()'))
    expected = ['input', 'print']
    t.deep_equal(result, expected)
    t.end()


@test('boundaries: core imports no view, no terminal, no wiring')
def _(t):
    forbidden = (
        f'{PREFIX}.cli',
        f'{PREFIX}.tui',
        f'{PREFIX}.system',
        f'{PREFIX}.__main__',
        *TERMINAL,
    )
    result = violations('core', forbidden, banned_calls=('print', 'input'))
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('boundaries: cli does not import the tui or the wiring')
def _(t):
    forbidden = (f'{PREFIX}.tui', f'{PREFIX}.system', f'{PREFIX}.__main__', *TERMINAL)
    result = violations('cli', forbidden)
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('boundaries: tui does not import the cli view or the wiring')
def _(t):
    forbidden = (f'{PREFIX}.cli', f'{PREFIX}.system', f'{PREFIX}.__main__', *TERMINAL)
    result = violations('tui', forbidden)
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('boundaries: the tui state, view, format and texts know no UI toolkit')
def _(t):
    forbidden = (*TOOLKIT, f'{PREFIX}.tui.app')
    result = violations('tui', forbidden, banned_calls=('print', 'input'), only=PURE_TUI)
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('boundaries: the pure tui files are all there')
def _(t):
    result = sorted(name for name in PURE_TUI if (ROOT / 'tui' / name).is_file())
    t.deep_equal(result, sorted(PURE_TUI))
    t.end()
