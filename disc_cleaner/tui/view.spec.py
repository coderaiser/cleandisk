import functools
import stat
import tempfile
from pathlib import Path
from unittest import mock

from tapify import test as _tapify_test

from disc_cleaner.core.config import Config, Target
from disc_cleaner.system import System
from disc_cleaner.tui.format import INNER
from disc_cleaner.tui.state import CLEANING, SCANNING, Session
from disc_cleaner.tui.view import confirm_lines, exit_lines, render


def _content_size(path, _links):
    """The size of the content, the same on every file system. Directories weigh nothing."""
    try:
        info = Path(path).lstat()
    except OSError:
        return None

    return 0 if stat.S_ISDIR(info.st_mode) else info.st_size


def test(name):
    """A test on content sizes: the disk blocks differ between file systems, the text does not."""
    register = _tapify_test(name)

    def decorate(function):
        @functools.wraps(function)
        def run(t):
            with mock.patch('disc_cleaner.core.sizes._blocks', _content_size):
                return function(t)

        return register(run)

    return decorate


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
                view.body[1].startswith('[*] Old Node'),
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
        expected = (
            (
                '█' * 12 + '░' * 12 + '  50%',
                '| Checking 3 of 4: Gone',
                'Found: 35B, 3 files   0:00',
            ),
            [('stop', 'Stop', True)],
        )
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
                ('rescan', 'Rescan', True),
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


@test('view: the path being checked has a fixed mark, it does not turn')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scan(_session(Path(name)), 0)
        marks = []

        for now in (0, 0.1, 0.2, 0.3):
            session.clock.now = now
            marks.append(render(session, 0).body[0][:3])

        t.deep_equal(marks, ['[*]'] * 4)
        t.end()


@test('view: the spinner in the footer turns with the clock, and the time runs')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scan(_session(Path(name)), 0)
        frames = []

        for now in (0, 0.125, 0.25, 0.375, 65):
            session.clock.now = now
            _bar, checking, seen = render(session, 0).footer
            frames.append((checking[0], seen.split()[-1]))

        expected = [('|', '0:00'), ('/', '0:00'), ('-', '0:00'), ('\\', '0:00'), ('|', '1:05')]
        t.deep_equal(frames, expected)
        t.end()


@test('view: the scan footer shows what is found inside the current path')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scan(_session(Path(name)), 1)
        session.live(0.5, 2 * 1024**3, 12_298)
        view = render(session, 0)
        expected = ('█' * 9 + '░' * 15 + '  38%', 'Found: 2.0G, 12.3k files   0:00')
        t.deep_equal((view.footer[0], view.footer[2]), expected)
        t.end()


@test('view: a long title is cut, so the scan footer stays three lines')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        config = Config(targets=(Target(id='a', title='Long ' * 20, paths=('$ROOT/a',)),))
        session = Session(config, 'x', System(env={'ROOT': name}), clock=Clock())
        view = render(_scan(session, 0), 0)
        result = (len(view.footer), len(view.footer[1]), view.footer[1][-1])
        expected = (3, INNER, '…')
        t.deep_equal(result, expected)
        t.end()


WIDE = 98


def _all_phases(root):
    session = _session(root)
    yield session
    _scan(session, 1)
    yield session
    session.stop()
    yield session
    session.resume()
    _scan(session)
    yield session
    session.begin_clean()
    session.step()
    yield session
    while session.phase == CLEANING:
        session.step()

    yield session


@test('view: on a wide screen every line takes the whole width, in every phase')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        widths = {
            len(line)
            for session in _all_phases(Path(name))
            for line in render(session, 0, WIDE).body
        }
        t.deep_equal(widths, {WIDE})
        t.end()


@test('view: a wide screen draws the progress bar across the width')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_scan(_session(Path(name)), 1), 0, WIDE)
        result = len(view.footer[0])
        t.equal(result, WIDE - 9)
        t.end()


@test('view: scanning shows the bar from 0 percent and counts the paths')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        view = render(_scan(_session(Path(name)), 0), 0)
        expected = ('░' * 24 + '   0%', '| Checking 1 of 4: Bun cache', 'Found: 0B, 0 files   0:00')
        t.deep_equal(view.footer, expected)
        t.end()


@test('view: the scan bar moves a quarter for each of four paths and ends at 100')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        marks = []

        for _ in range(3):
            session.step()
            marks.append(render(session, 0).footer[0][-4:])
        expected = [' 25%', ' 50%', ' 75%']

        t.deep_equal(marks, expected)
        t.end()


def _many(root, count, **kwargs):
    targets = tuple(
        Target(id=f't{i}', title=f'Cache {i}', paths=(f'$ROOT/{i}',), **kwargs)
        for i in range(count)
    )

    return Session(
        Config(targets=targets),
        'disk-clean.toml',
        System(env={'ROOT': str(root)}, home=root, variables={}, free=_nothing),
        clock=Clock(),
    )


@test('view: start lists the paths it will check, then what happens next')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        body = [line.rstrip() for line in render(_session(Path(name)), 0).body]
        expected = [
            '  Bun cache',
            '  Old Node',
            '  Gone',
            '  Root',
            '',
            'Press Scan to look for files.',
            'Nothing is deleted until you confirm.',
        ]
        t.deep_equal(body[3:], expected)
        t.end()


@test('view: start lists six paths and counts the rest')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        body = [line.rstrip() for line in render(_many(Path(name), 9), 0).body]
        listed = [line for line in body if line.startswith('  Cache')]
        expected = (6, True)
        t.deep_equal((len(listed), '  +3 more' in body), expected)
        t.end()


@test('view: start lists all paths when there are exactly six')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        body = [line.rstrip() for line in render(_many(Path(name), 6), 0).body]
        expected = (6, False)
        t.deep_equal(
            (
                len([line for line in body if line.startswith('  Cache')]),
                any('more' in line for line in body),
            ),
            expected,
        )
        t.end()


@test('view: a wide start screen adds the description of each path')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        wide = render(_many(Path(name), 1, description='Files that come back.'), 0, WIDE).body
        narrow = render(_many(Path(name), 1, description='Files that come back.'), 0).body
        expected = (True, False)
        t.deep_equal(
            (
                any('Files that come back.' in line for line in wide),
                any('Files' in line for line in narrow),
            ),
            expected,
        )
        t.end()


@test('view: a wide start screen has no description line when a path has none')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        body = render(_many(Path(name), 1), 0, WIDE).body
        t.ok(any(line.rstrip() == '  Cache 0' for line in body))
        t.end()


@test('view: exit asks if the program should close')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        result = exit_lines(_session(Path(name)))
        expected = ('Exit Disk Cleaner?',)
        t.deep_equal(result, expected)
        t.end()


@test('view: exit says that a running scan stops')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        expected = ('Exit Disk Cleaner?', '', 'The scan stops.')
        result = exit_lines(_scan(_session(Path(name)), 1))
        t.deep_equal(result, expected)
        t.end()


@test('view: exit says that a running cleanup stops')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        expected = ('Exit Disk Cleaner?', '', 'The cleanup stops.')
        result = exit_lines(_clean(Path(name), 1))
        t.deep_equal(result, expected)
        t.end()
