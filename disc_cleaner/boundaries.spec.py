"""Architecture: which layer may import which. The UI never leaks into the logic.

core  -> stdlib only            (scan, clean, config: no printing, no terminal)
cli   -> core                   (plain text view)
tui   -> core                   (full screen view, never the cli view)
system, __main__                (the only places that wire the layers together)
"""

from pathlib import Path

from splin import splin
from splin.plugins import boundaries
from tapify import test

ROOT = Path(__file__).parent
PURE_TUI = ('state', 'view', 'format', 'texts')
TERMINAL = ('curses', 'termios', 'tty', 'readline', 'pty', 'select')

ALLOWED = {
    '': {'_version'},
    '__main__': {'', 'cli', 'core', 'exit_codes', 'system', 'tui'},
    'cli': {'core', 'exit_codes'},
    'core': set(),
    'exit_codes': set(),
    'system': {'core'},
    '_version': set(),
    'tui': {'core'},
}

OPTIONS = {
    'package': 'disc_cleaner',
    'allowed': ALLOWED,
    'public': {
        'cli': ['args', 'commands', 'console'],
        'core': ['clean', 'config', 'scan', 'sizes', 'variables'],
        'tui': ['app', 'format', 'state', 'texts', 'view'],
    },
    'external': {
        'textual': ['tui'],
        'rich': ['tui'],
        **{name: [] for name in TERMINAL},
    },
    'calls': {'core': ['print', 'input']},
    'forbidden': {f'tui.{name}': ['textual', 'rich', 'disc_cleaner.tui.app'] for name in PURE_TUI},
}


def sources():
    return sorted(
        path
        for path in ROOT.rglob('*.py')
        if not path.name.endswith('.spec.py') and '__pycache__' not in path.parts
    )


def module_of(path):
    parts = path.relative_to(ROOT).parts
    return parts[0].removesuffix('.py') if len(parts) > 1 or path.name != '__init__.py' else ''


def file_of(path):
    parts = path.relative_to(ROOT).parts
    return parts[1].removesuffix('.py') if len(parts) > 1 else None


def _places(path):
    options = {**OPTIONS, 'layer': module_of(path), 'file': file_of(path)}
    rules = {boundaries.name: ['on', options]}
    _, places = splin(path.read_text(encoding='utf-8'), plugins=[boundaries], rules=rules)
    return [f'{path.relative_to(ROOT)}:{place.position.line}: {place.message}' for place in places]


@test('boundaries: every import follows the table of layers')
def _(t):
    result = [problem for path in sources() for problem in _places(path)]
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('boundaries: the pure tui files are all there')
def _(t):
    result = sorted(name for name in PURE_TUI if (ROOT / 'tui' / f'{name}.py').is_file())
    t.deep_equal(result, sorted(PURE_TUI))
    t.end()
