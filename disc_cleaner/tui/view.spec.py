import tempfile
from pathlib import Path

from tapify import test

from disc_cleaner.core.config import Config, Target
from disc_cleaner.system import System
from disc_cleaner.tui.format import INNER
from disc_cleaner.tui.state import CLEANING, SCANNING, Session
from disc_cleaner.tui.view import confirm_lines, render


class Clock:
    now = 0

    def __call__(self):
        return self.now


def _free_values():
    values = iter([100 * 1024**3, 250 * 1024**3])

    return lambda _path: next(values)


def _nothing(_path):
    return None


def _session(root, *, dry=False, remove=None):
    for name, size in {'a/x': 10, 'a/y': 5, 'b/n1': 20}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(b'x' * size)

    config = Config(
        targets=(
            Target(id='a', title='Bun cache', paths=('$ROOT/a',)),
            Target(id='b', title='Old Node', paths=('$ROOT/b',)),
            Target(id='c', title='Gone', paths=('$ROOT/c',)),
            Target(id='e', title='Root', paths=('/',)),
        ),
    )
    options = {
        'env': {'ROOT': str(root)},
        'home': root / 'h',
        'variables': {},
        'free': _free_values(),
    }

    if remove:
        options['remove'] = remove

    return Session(
        config,
        'a/very/long/path/to/my/own/disk-clean.toml',
        System(**options),
        dry=dry,
        clock=Clock(),
    )


def _scan(session, steps=None):
    session.start_scan()

    for _ in range(steps if steps is not None else 99):
        if session.phase != SCANNING:
            break

        session.step()

    return session


def _result(root, **kwargs):
    return _scan(_session(root, **kwargs))


def _clean(root, steps, **kwargs):
    session = _result(root, **kwargs)
    session.begin_clean()

    for _ in range(steps):
        if session.phase == CLEANING:
            session.step()

    return session


def _buttons(view):
    return [(button.key, button.label, button.enabled) for button in view.buttons]


def _wide(view):
    return all(len(line) == INNER for line in view.body)


@test('view: start')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_session(Path(name)), 0)
        expected = (
            'DISK CLEANER',
            'Config: 4 paths loaded'.ljust(INNER),
            (),
            [('scan', 'Scan', True), ('exit', 'Exit', True)],
            True,
        )
        t.deep_equal(
            (view.title, view.body[0], view.footer, _buttons(view), _wide(view)),
            expected,
        )
        t.end()


@test('view: start shows the end of a long config path')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_session(Path(name)), 0)
        t.ok(any(line.rstrip().endswith('disk-clean.toml') and '…' in line for line in view.body))
        t.end()


@test('view: start says when it is a dry run')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_session(Path(name), dry=True), 0)
        t.ok(any('Dry run' in line for line in view.body))
        t.end()


@test('view: scanning shows the done paths and the current one, not the pending')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_scan(_session(Path(name)), 1), 0)
        expected = ('SCANNING...', True, True, True, True, 2, True)
        t.deep_equal(
            (
                view.title,
                view.body[0].startswith('[+] Bun cache'),
                view.body[0].endswith(' 15B     2'),
                view.body[1].startswith('[|] Old Node'),
                view.body[1].endswith('checking...'),
                len(view.body),
                _wide(view),
            ),
            expected,
        )
        t.end()


@test('view: scanning shows one overall progress bar and a Stop button')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_scan(_session(Path(name)), 2), 0)
        expected = (('█' * 12 + '░' * 12 + '  50%',), [('stop', 'Stop', True)])
        t.deep_equal((view.footer, _buttons(view)), expected)
        t.end()


@test('view: scanning shows a path that was not found')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_scan(_session(Path(name)), 3), 0)
        expected = (True, True)
        t.deep_equal(
            (view.body[2].startswith('[-] Gone'), view.body[2].endswith('not found')), expected
        )
        t.end()


@test('view: scanning shows a path that is blocked and one that is empty')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        (Path(name) / 'empty').mkdir()
        config = Config(
            targets=(
                Target(id='r', title='Root', paths=('/',)),
                Target(id='e', title='Empty', paths=('$ROOT/empty',)),
                Target(id='n', title='Next', paths=('$ROOT/next',)),
            ),
        )
        system = System(env={'ROOT': name}, home=Path(name) / 'h', variables={})
        view = render(_scan(Session(config, 'x', system, clock=Clock()), 2), 0)
        expected = (True, True, True)
        t.deep_equal(
            (
                view.body[0].endswith('blocked'),
                view.body[1].startswith('[-] Empty'),
                view.body[1].endswith('empty'),
            ),
            expected,
        )
        t.end()


@test('view: result lists found items with a checkbox, size and file count')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_result(Path(name)), 0)
        expected = ('SCAN RESULT', True, True, True)
        t.deep_equal(
            (
                view.title,
                view.body[0].startswith('[X] Bun cache'),
                view.body[1].startswith('[X] Old Node'),
                view.body[1].endswith(' 20B     1'),
            ),
            expected,
        )
        t.end()


@test('view: result names what is blocked, once')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        text = '\n'.join(render(_result(Path(name)), 0).body)
        t.ok(all(word in text for word in ('Blocked: Root',)))
        t.end()


@test('view: result footer shows the selection and the size to free')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_result(Path(name)), 0)
        expected = (
            ('Sel: 2   Will free: 35B',),
            [
                ('clean', 'Clean', True),
                ('exit', 'Exit', True),
            ],
        )
        t.deep_equal(
            (view.footer, _buttons(view)),
            expected,
        )
        t.end()


@test('view: result marks the cursor row')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        t.equal(render(_result(Path(name)), 1).cursor, 1)
        t.end()


@test('view: result shows a cleared checkbox')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _result(Path(name))
        session.toggle(0)
        view = render(session, 0)
        expected = (True, ('Sel: 1   Will free: 20B',))
        t.deep_equal((view.body[0].startswith('[ ] Bun cache'), view.footer), expected)
        t.end()


@test('view: result with nothing selected disables Clean')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _result(Path(name))
        session.toggle(0)
        session.toggle(1)
        expected = ('clean', 'Clean', False)
        t.deep_equal(_buttons(render(session, 0))[0], expected)
        t.end()


@test('view: result with nothing found says so and has no cursor')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        config = Config(targets=(Target(id='c', title='Gone', paths=('$ROOT/c',)),))
        session = Session(
            config,
            'x',
            System(env={'ROOT': name}, home=Path(name) / 'h', variables={}),
            clock=Clock(),
        )
        view = render(_scan(session), 0)
        expected = ('Nothing to clean.', None)
        t.deep_equal((view.body[0].strip(), view.cursor), expected)
        t.end()


@test('view: confirm lines state the count, the size and that it cannot be undone')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        lines = confirm_lines(_result(Path(name)))
        expected = (
            'Remove 2 selected items?',
            'This will free about 35B.',
            '',
            'This cannot be undone.',
        )
        t.deep_equal(
            lines,
            expected,
        )
        t.end()


@test('view: confirm lines for a dry run')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        t.equal(confirm_lines(_result(Path(name), dry=True))[-1], 'Dry run: nothing is deleted.')
        t.end()


@test('view: confirm lines for one item')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _result(Path(name))
        session.toggle(1)
        t.equal(confirm_lines(session)[0], 'Remove 1 selected item?')
        t.end()


@test('view: cleaning shows done, active and queued items')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_clean(Path(name), 2), 0)
        expected = ('CLEANING...', True, True, True, True)
        t.deep_equal(
            (
                view.title,
                view.body[0].startswith('[v] Bun cache'),
                view.body[0].endswith(' 15B done'),
                view.body[1].startswith('[*] Old Node'),
                view.body[1].endswith(' 20B...'),
            ),
            expected,
        )
        t.end()


@test('view: cleaning shows a queued item without a state word')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_clean(Path(name), 0), 0)
        expected = (True, True, True)
        t.deep_equal(
            (view.body[1].startswith('[ ] Old Node'), view.body[1].endswith(' 20B'), _wide(view)),
            expected,
        )
        t.end()


@test('view: cleaning shows progress, freed size and elapsed time')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_clean(Path(name), 2), 0)
        expected = (True, 'Freed: 15B / 35B   Elapsed:0:00', [('stop', 'Stop', True)])
        t.deep_equal(
            (view.footer[0].endswith('  43%'), view.footer[1], _buttons(view)),
            expected,
        )
        t.end()


@test('view: done shows every item finished and the free space before and after')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_clean(Path(name), 9), 0)
        expected = (
            'DONE',
            True,
            True,
            'Freed: 35B   Free: 100.0G->250.0G',
            [('scan', 'Scan again', True), ('exit', 'Exit', True)],
        )
        t.deep_equal(
            (
                view.title,
                view.body[0].endswith(' 15B done'),
                view.footer[0].endswith(' 100%'),
                view.footer[1],
                _buttons(view),
            ),
            expected,
        )
        t.end()


@test('view: done shows an item that could not be removed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_clean(Path(name), 9, remove=_nothing), 0)
        expected = (True, True, 'Failed: 3 entries')
        t.deep_equal(
            (
                view.body[0].startswith('[!] Bun cache'),
                view.body[0].endswith(' 15B failed'),
                view.footer[2],
            ),
            expected,
        )
        t.end()


@test('view: stopped during a clean')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _clean(Path(name), 1)
        session.stop()
        view = render(session, 0)
        expected = (
            'STOPPED',
            'Cleanup stopped by user',
            'Completed: 0 of 2 items',
            'Freed: 10B / 35B',
            True,
            [('resume', 'Resume', True), ('exit', 'Exit', True)],
        )
        t.deep_equal(
            (
                view.title,
                view.body[0].strip(),
                view.body[1].strip(),
                view.body[2].strip(),
                view.body[4].startswith('[*] Bun cache'),
                _buttons(view),
            ),
            expected,
        )
        t.end()


@test('view: stopped during a scan')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scan(_session(Path(name)), 1)
        session.stop()
        view = render(session, 0)
        expected = ('Scan stopped by user', 'Completed: 1 of 4 paths', True, 4)
        t.deep_equal(
            (
                view.body[0].strip(),
                view.body[1].strip(),
                view.body[3].startswith('[+] Bun cache'),
                len(view.body),
            ),
            expected,
        )
        t.end()


@test('view: result with every path found has no notes')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'a').mkdir()
        (root / 'a/x').write_bytes(b'x')
        config = Config(targets=(Target(id='a', title='Bun', paths=('$ROOT/a',)),))
        session = Session(
            config, 'x', System(env={'ROOT': name}, home=root / 'h', variables={}), clock=Clock()
        )
        view = render(_scan(session), 0)
        result = len(view.body)
        t.equal(result, 1)
        t.end()


@test('view: the loader turns, ten frames a second')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scan(_session(Path(name)), 0)
        frames = []

        for now in (0, 0.1, 0.2, 0.3, 0.4):
            session.clock.now = now
            frames.append(render(session, 0).body[0][:3])
        expected = ['[|]', '[/]', '[-]', '[\\]', '[|]']

        t.deep_equal(frames, expected)
        t.end()
