import functools
import stat
import tempfile
from pathlib import Path
from unittest import mock

from tapify import test as _tapify_test

from cleandisk.core.config import Config, Target
from cleandisk.core.scan import BLOCKED, MISSING, OK, scan, scan_target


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


def _has(text, *needles):
    return all(needle in text for needle in needles)


def _tree(root, files):
    for name, size in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'x' * size)


def _scan(target, root, *, variables=None, home=None, env=None):
    environment = {'ROOT': str(root)} if env is None else env

    return scan_target(target, environment, home or root / 'home', variables or {})


def _target(*, target_id='t', paths=('$ROOT/dir',), keep=()):
    return Target(id=target_id, title='T', paths=paths, keep=keep)


@test('scan: lists entries with sizes, sorted by name')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/b': 20, 'dir/a/file': 10})
        result = _scan(_target(), root)
        names = [(entry.path.name, entry.size) for entry in result.entries]
        expected = (OK, [('a', 10), ('b', 20)], 30)
        t.deep_equal((result.status, names, result.size), expected)
        t.end()


@test('scan: ok result has no reason and the path')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/a': 1})
        result = _scan(_target(), root)
        expected = ('', root / 'dir', True)
        t.deep_equal((result.reason, result.path, result.ok), expected)
        t.end()


@test('scan: an empty directory is ok and has no size')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'dir').mkdir()
        result = _scan(_target(), root)
        expected = (OK, (), 0)
        t.deep_equal((result.status, result.entries, result.size), expected)
        t.end()


@test('scan: literal keep names are excluded')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/a': 1, 'dir/keep': 5})
        result = _scan(_target(keep=('keep', 'absent')), root)
        expected = (['a'], ('keep', 'absent'))
        t.deep_equal(
            ([entry.path.name for entry in result.entries], result.kept),
            expected,
        )
        t.end()


@test('scan: a variable in keep is resolved and must exist in the directory')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/v1/f': 1, 'dir/v2/f': 1})
        result = _scan(_target(keep=('{current}',)), root, variables={'current': lambda: 'v2'})
        expected = (['v1'], ('v2',))
        t.deep_equal(
            ([entry.path.name for entry in result.entries], result.kept),
            expected,
        )
        t.end()


@test('scan: a variable that is not in the directory blocks the target')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/v1/f': 1})
        result = _scan(_target(keep=('{current}',)), root, variables={'current': lambda: 'v9'})
        expected = (BLOCKED, (), True)
        t.deep_equal(
            (result.status, result.entries, _has(result.reason, 'v9', 'not in')),
            expected,
        )
        t.end()


@test('scan: a variable with an empty value blocks the target')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/v1/f': 1})
        result = _scan(_target(keep=('{current}',)), root, variables={'current': lambda: ''})
        expected = (BLOCKED, True)
        t.deep_equal((result.status, _has(result.reason, '{current}')), expected)
        t.end()


@test('scan: an unknown variable blocks the target')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/v1/f': 1})
        result = _scan(_target(keep=('{nope}',)), root)
        expected = (BLOCKED, True)
        t.deep_equal((result.status, _has(result.reason, '{nope}')), expected)
        t.end()


@test('scan: a variable is not evaluated for a missing directory')
def _(t):
    calls = []

    def current():
        calls.append(1)

        return 'v1'

    with tempfile.TemporaryDirectory() as name:
        result = _scan(_target(keep=('{current}',)), Path(name), variables={'current': current})
        expected = (MISSING, [])
        t.deep_equal((result.status, calls), expected)
        t.end()


@test('scan: missing directory')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        result = _scan(_target(), root)
        expected = (MISSING, 'not found', root / 'dir', False, 0)
        t.deep_equal(
            (result.status, result.reason, result.path, result.ok, result.size),
            expected,
        )
        t.end()


@test('scan: a path that cannot be resolved is missing')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        result = _scan(_target(), Path(name), env={})
        expected = (MISSING, None)
        t.deep_equal((result.status, result.path), expected)
        t.end()


@test('scan: the first existing candidate wins')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'second/a': 1})
        target = _target(paths=('$ROOT/first', '$UNSET/x', '$ROOT/second'))
        result = _scan(target, root).path
        t.deep_equal(result, root / 'second')
        t.end()


@test('scan: with no existing candidate the first resolvable one is reported')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        target = _target(paths=('$UNSET/x', '$ROOT/first', '$ROOT/second'))
        result = _scan(target, root).path
        t.deep_equal(result, root / 'first')
        t.end()


@test('scan: the filesystem root is protected')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        result = _scan(_target(paths=('/',)), Path(name))
        expected = (BLOCKED, True)
        t.deep_equal((result.status, _has(result.reason, 'protected')), expected)
        t.end()


@test('scan: the home directory is protected')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'home').mkdir()
        result = _scan(_target(paths=('~',)), root, home=root / 'home', env={})
        expected = (BLOCKED, True)
        t.deep_equal((result.status, _has(result.reason, 'protected')), expected)
        t.end()


@test('scan: a parent of the home directory is protected')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'home').mkdir()
        result = _scan(_target(), root, home=root / 'dir/home')
        expected = (BLOCKED, True)
        t.deep_equal((result.status, _has(result.reason, 'protected')), expected)
        t.end()


@test('scan: a directory inside the home directory is allowed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'home/cache').mkdir(parents=True)
        result = _scan(_target(paths=('~/cache',)), root, home=root / 'home', env={})
        t.equal(result.status, OK)
        t.end()


@test('scan: scan walks every target in order and totals only the ok ones')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/a': 7})
        config = Config(
            targets=(_target(target_id='one'), _target(target_id='two', paths=('$ROOT/none',)))
        )
        result = scan(config, {'ROOT': str(root)}, root / 'home', {})
        expected = (['one', 'two'], 7, ())
        t.deep_equal(
            ([item.target.id for item in result.targets], result.size, result.blocked),
            expected,
        )
        t.end()


@test('scan: blocked lists the blocked targets')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        config = Config(targets=(_target(paths=('/',)),))
        result = scan(config, {}, root, {})
        expected = ['t']
        t.deep_equal([item.target.id for item in result.blocked], expected)
        t.end()


@test('scan: entries and the target carry the number of files')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/a/one': 1, 'dir/a/two': 1, 'dir/b': 1})
        result = _scan(_target(), root)
        expected = ([2, 1], 3)
        t.deep_equal(([entry.count for entry in result.entries], result.count), expected)
        t.end()


@test('scan: progress grows inside an entry and after each entry, kept names are left out')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        _tree(root, {'dir/a': 1, 'dir/b/one': 2, 'dir/b/in/two': 3, 'dir/keep': 9})
        calls = []

        def progress(*args):
            calls.append(args)

        scan_target(_target(keep=('keep',)), {'ROOT': name}, root / 'home', {}, progress)
        expected = [(0.5, 1, 1), (0.5, 3, 2), (0.5, 6, 3), (1.0, 6, 3)]
        t.deep_equal(calls, expected)
        t.end()
