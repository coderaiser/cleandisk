import functools
import stat
import tempfile
from pathlib import Path
from unittest import mock

from tapify import test as _tapify_test

from cleandisk.core.config import Config, Target
from cleandisk.system import System
from cleandisk.tui.state import (
    ACTIVE,
    CHECKED,
    CHECKING,
    CLEANING,
    DONE,
    FAILED,
    PENDING,
    QUEUED,
    RESULT,
    SCANNING,
    START,
    STOPPED,
    Session,
)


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
            with mock.patch('cleandisk.core.sizes._blocks', _content_size):
                return function(t)

        return register(run)

    return decorate


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now


class Free:
    """Free space: 100 the first time, 250 after that."""

    def __init__(self):
        self.calls = 0

    def __call__(self, _path):
        self.calls += 1

        return 100 if self.calls == 1 else 250


def _nothing(_path):
    return None


def _build(root):
    for name, size in {'a/x': 10, 'a/y': 5, 'b/keep': 7, 'b/n1': 20}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(b'x' * size)

    (root / 'd').mkdir()

    return Config(
        targets=(
            Target(id='a', title='Bun', paths=('$ROOT/a',)),
            Target(id='b', title='Node', paths=('$ROOT/b',), keep=('keep',)),
            Target(id='c', title='Gone', paths=('$ROOT/c',)),
            Target(id='d', title='Empty', paths=('$ROOT/d',)),
            Target(id='e', title='Root', paths=('/',)),
        ),
    )


def _session(root, *, dry=False, remove=None, clock=None, config=None):
    config = config or _build(root)
    options = {'env': {'ROOT': str(root)}, 'home': root / 'home', 'variables': {}, 'free': Free()}

    if remove:
        options['remove'] = remove

    return Session(config, 'cfg.toml', System(**options), dry=dry, clock=clock or Clock())


def _scanned(root, **kwargs):
    session = _session(root, **kwargs)
    session.start_scan()

    while session.phase == SCANNING:
        session.step()

    return session


def _cleaning(root, **kwargs):
    session = _scanned(root, **kwargs)
    session.begin_clean()

    return session


def _finish(session):
    while session.phase == CLEANING:
        session.step()

    return session


def _states(rows):
    return [state for _title, state, _item in rows]


@test('state: a new session waits at start')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        expected = (START, 5, 'cfg.toml')
        t.deep_equal((session.phase, session.paths, session.source), expected)
        t.end()


@test('state: step does nothing before a scan')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        t.not_ok(_session(Path(name)).step())
        t.end()


@test('state: start_scan checks the first path and queues the rest')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        expected = (SCANNING, [CHECKING, PENDING, PENDING, PENDING, PENDING])
        t.deep_equal(
            (session.phase, _states(session.scan_rows)),
            expected,
        )
        t.end()


@test('state: one step scans one path')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        busy = session.step()
        expected = (True, [CHECKED, CHECKING, PENDING, PENDING, PENDING])
        t.deep_equal(
            (busy, _states(session.scan_rows)),
            expected,
        )
        t.end()


@test('state: scan progress is the share of paths checked')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        session.step()
        session.step()
        expected = (0.4, 2, 5)
        t.deep_equal((session.progress, session.completed, session.total), expected)
        t.end()


@test('state: a finished scan lists what was found')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scanned(Path(name))
        expected = (RESULT, ['Bun', 'Node'], [('Root', 'protected path')])
        t.deep_equal(
            (
                session.phase,
                [item.target.title for item in session.found],
                session.blocked,
            ),
            expected,
        )
        t.end()


@test('state: every found item starts selected')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scanned(Path(name))
        expected = (2, 35, True)
        t.deep_equal(
            (session.selected_count, session.selected_size, session.can_clean),
            expected,
        )
        t.end()


@test('state: toggle clears and sets an item')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scanned(Path(name))
        session.toggle(0)
        cleared = (session.selected_count, session.selected_size)
        session.toggle(0)
        expected = ((1, 20), 2)
        t.deep_equal((cleared, session.selected_count), expected)
        t.end()


@test('state: toggle outside the list is ignored')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scanned(Path(name))
        session.toggle(9)
        session.toggle(-1)
        result = session.selected_count
        t.equal(result, 2)
        t.end()


@test('state: nothing selected means nothing to clean')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _scanned(Path(name))
        session.toggle(0)
        session.toggle(1)
        session.begin_clean()
        expected = (False, RESULT)
        t.deep_equal((session.can_clean, session.phase), expected)
        t.end()


@test('state: begin_clean starts at the first entry')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _cleaning(Path(name))
        expected = (CLEANING, [ACTIVE, QUEUED], 0.0, 100)
        t.deep_equal(
            (session.phase, _states(session.clean_rows), session.progress, session.free_before),
            expected,
        )
        t.end()


@test('state: a clean step removes one entry')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        session = _cleaning(root)
        session.step()
        expected = (10, False, True, 10 / 35)
        t.deep_equal(
            (session.freed, (root / 'a/x').exists(), (root / 'a/y').exists(), session.progress),
            expected,
        )
        t.end()


@test('state: a finished clean frees everything that was selected')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        session = _finish(_cleaning(root))
        expected = (DONE, 35, [DONE, DONE], 1.0, (100, 250), ['keep'])
        t.deep_equal(
            (
                session.phase,
                session.freed,
                _states(session.clean_rows),
                session.progress,
                (session.free_before, session.free_after),
                sorted(path.name for path in (root / 'b').iterdir()),
            ),
            expected,
        )
        t.end()


@test('state: items that were not selected are not touched')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        session = _scanned(root)
        session.toggle(1)
        session.begin_clean()
        _finish(session)
        expected = (True, False, 15)
        t.deep_equal(
            ((root / 'b/n1').exists(), (root / 'a/x').exists(), session.freed),
            expected,
        )
        t.end()


@test('state: a dry run removes nothing and still counts')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        session = _finish(_cleaning(root, dry=True))
        expected = (True, 35, DONE)
        t.deep_equal(((root / 'a/x').exists(), session.freed, session.phase), expected)
        t.end()


@test('state: an entry that stays is marked failed and not counted')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _finish(_cleaning(Path(name), remove=_nothing))
        expected = (0, [FAILED, FAILED], 3, DONE)
        t.deep_equal(
            (session.freed, _states(session.clean_rows), session.failed_count, session.phase),
            expected,
        )
        t.end()


@test('state: a clean of empty files uses the entry count for progress')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'z').mkdir()
        (root / 'z/one').write_bytes(b'')
        (root / 'z/two').write_bytes(b'')
        config = Config(targets=(Target(id='z', title='Zero', paths=('$ROOT/z',)),))
        session = _scanned(root, config=config)
        session.begin_clean()
        session.step()
        expected = (0, 0.5)
        t.deep_equal((session.total_size, session.progress), expected)
        t.end()


@test('state: stop during a scan, then resume where it stopped')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        session.step()
        session.step()
        session.stop()
        stopped = (session.phase, session.step(), _states(session.scan_rows), session.completed)
        session.resume()

        while session.phase == SCANNING:
            session.step()
        expected = ((STOPPED, False, [CHECKED, CHECKED, PENDING, PENDING, PENDING], 2), RESULT, 5)

        t.deep_equal(
            (stopped, session.phase, len(session.scans)),
            expected,
        )
        t.end()


@test('state: stopped progress keeps the scan share')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        session.step()
        session.stop()
        expected = (0.2, SCANNING)
        t.deep_equal((session.progress, session.stopped_from), expected)
        t.end()


@test('state: stop during a clean, then resume from the first unfinished entry')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        session = _cleaning(root)
        session.step()
        session.stop()
        stopped = (session.phase, _states(session.clean_rows), session.freed, session.completed)
        session.resume()
        _finish(session)
        expected = ((STOPPED, [ACTIVE, QUEUED], 10, 0), DONE, 35)
        t.deep_equal(
            (stopped, session.phase, session.freed),
            expected,
        )
        t.end()


@test('state: stopped progress keeps the clean share')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _cleaning(Path(name))
        session.step()
        session.stop()
        result = session.progress
        t.equal(result, 10 / 35)
        t.end()


@test('state: stop and resume do nothing when no work runs')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.stop()
        session.resume()
        expected = (START, None)
        t.deep_equal((session.phase, session.stopped_from), expected)
        t.end()


@test('state: progress is zero at the start')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        expected = (0.0, 0)
        t.deep_equal((session.progress, session.elapsed), expected)
        t.end()


@test('state: progress is zero while the user looks at the result')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        result = _scanned(Path(name)).progress
        t.equal(result, 0.0)
        t.end()


@test('state: elapsed time stops when the work ends')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        clock = Clock()
        session = _scanned(Path(name), clock=clock)
        clock.now = 10
        session.begin_clean()
        clock.now = 14
        mid = session.elapsed
        _finish(session)
        clock.now = 99
        expected = (4, 4)
        t.deep_equal((mid, session.elapsed), expected)
        t.end()


@test('state: elapsed time does not count the pause')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        clock = Clock()
        session = _scanned(Path(name), clock=clock)
        clock.now = 10
        session.begin_clean()
        clock.now = 12
        session.stop()
        clock.now = 50
        session.resume()
        clock.now = 53
        result = session.elapsed
        t.equal(result, 5)
        t.end()


@test('state: scan again starts from nothing')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _finish(_cleaning(Path(name)))
        session.start_scan()
        expected = (SCANNING, [], 0, 0)
        t.deep_equal(
            (session.phase, session.found, session.freed, session.selected_count), expected
        )
        t.end()


@test('state: counts of finished clean items')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _cleaning(Path(name))
        for _ in range(2):
            session.step()
        expected = (1, 2)
        t.deep_equal((session.completed, session.total), expected)
        t.end()


@test('state: total bytes to free')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        result = _cleaning(Path(name)).total_size
        t.equal(result, 35)
        t.end()


@test('state: accept ignores a result that came after Stop')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        target, result = session.probe()
        session.stop()
        session.accept(target, result)
        expected = (STOPPED, 0)
        t.deep_equal((session.phase, len(session.scans)), expected)
        t.end()


@test('state: accept ignores a result for a path that is not the next one')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        target, result = session.probe()
        session.step()
        session.accept(target, result)
        t.equal(len(session.scans), 1)
        t.end()


@test('state: clean_probe removes the entry at the position, without touching the session')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        session = _cleaning(root)
        _entry, gone = session.clean_probe()
        expected = (True, 0, 0, 0, False)
        t.deep_equal(
            (gone, session.position, session.freed, session.done_bytes, (root / 'a/x').exists()),
            expected,
        )
        t.end()


@test('state: clean_accept takes the result of clean_probe and moves on')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        session = _cleaning(root)
        entry, gone = session.clean_probe()
        session.clean_accept(entry, gone)
        expected = (1, 10, True)
        t.deep_equal(
            (session.position, session.freed, (root / 'a/y').exists()),
            expected,
        )
        t.end()


@test('state: clean_accept ignores a result that came after Stop')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _cleaning(Path(name))
        entry, gone = session.clean_probe()
        session.stop()
        session.clean_accept(entry, gone)
        expected = (STOPPED, 0, 0)
        t.deep_equal((session.phase, session.position, session.freed), expected)
        t.end()


@test('state: clean_accept ignores a result for an entry that is not the next one')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _cleaning(Path(name))
        entry, gone = session.clean_probe()
        session.step()
        session.clean_accept(entry, gone)
        expected = (1, 10)
        t.deep_equal((session.position, session.freed), expected)
        t.end()


@test('state: clean_probe then clean_accept finishes a clean, entry by entry')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        session = _cleaning(root)

        while session.phase == CLEANING:
            session.clean_accept(*session.clean_probe())

        expected = (DONE, 35, [DONE, DONE])
        t.deep_equal(
            (session.phase, session.freed, _states(session.clean_rows)),
            expected,
        )
        t.end()


@test('state: progress moves inside the path that is being checked')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        session.step()
        session.live(0.5, 100, 7)
        expected = (0.3, 115, 9)
        t.deep_equal((session.progress, session.seen_size, session.seen_count), expected)
        t.end()


@test('state: probe reports what it sees, accept does not count it twice')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        found = session.probe()
        before = (session.progress, session.seen_size, session.seen_count)
        session.accept(*found)
        after = (session.progress, session.seen_size, session.seen_count)
        expected = ((0.2, 15, 2), (0.2, 15, 2))
        t.deep_equal((before, after), expected)
        t.end()


@test('state: a late probe cannot report to a newer scan')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        session = _session(Path(name))
        session.start_scan()
        session.probe()
        late = session.live
        session.start_scan()
        late(0.9, 100, 7)
        expected = (0.0, 0)
        t.deep_equal((session.progress, session.seen_size), expected)
        t.end()
