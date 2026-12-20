import functools
import stat
import tempfile
from pathlib import Path
from unittest import mock

from tapify import test as _tapify_test

from disc_cleaner.core.clean import clean, remove_path
from disc_cleaner.core.config import Config, Target
from disc_cleaner.core.scan import scan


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


def _build(root, spec):
    """spec: {id: {name: size}}; every id becomes a target at root/id."""
    targets = []

    for target_id, files in spec.items():
        (root / target_id).mkdir()

        for name, size in files.items():
            (root / target_id / name).write_bytes(b'x' * size)

        targets.append(Target(id=target_id, title=target_id, paths=(f'$ROOT/{target_id}',)))

    return scan(Config(targets=tuple(targets)), {'ROOT': str(root)}, root / 'home', {})


def _names(root, target_id):
    return sorted(path.name for path in (root / target_id).iterdir())


def _nothing(_path):
    return None


@test('clean: removes every entry and reports the bytes freed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        result = clean(_build(root, {'a': {'x': 10, 'y': 5}}))
        expected = ([], 15, ())
        t.deep_equal((_names(root, 'a'), result.freed, result.failed), expected)
        t.end()


@test('clean: dry run removes nothing and reports what would be freed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        result = clean(_build(root, {'a': {'x': 10}}), dry=True)
        expected = (['x'], 10)
        t.deep_equal((_names(root, 'a'), result.freed), expected)
        t.end()


@test('clean: ids select the targets')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        result = clean(_build(root, {'a': {'x': 1}, 'b': {'y': 2}}), ids={'b'})
        expected = (['x'], [], ['b'])
        t.deep_equal(
            (
                _names(root, 'a'),
                _names(root, 'b'),
                [item.scan.target.id for item in result.targets],
            ),
            expected,
        )
        t.end()


@test('clean: targets that are not ok are skipped')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        config = Config(targets=(Target(id='gone', title='G', paths=('$ROOT/gone',)),))
        result = clean(scan(config, {'ROOT': str(root)}, root / 'home', {}))
        expected = ((), 0)
        t.deep_equal((result.targets, result.freed), expected)
        t.end()


@test('clean: an entry that is still there is reported as failed and not counted')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        result = clean(_build(root, {'a': {'x': 10}}), remove=_nothing)
        expected = (0, ['x'])
        t.deep_equal(
            (result.freed, [entry.path.name for entry in result.failed]),
            expected,
        )
        t.end()


@test('clean: a dangling symlink that survives counts as failed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        built = _build(root, {'a': {}})
        (root / 'a/link').symlink_to(root / 'nowhere')
        result = clean(
            scan(
                Config(targets=(built.targets[0].target,)), {'ROOT': str(root)}, root / 'home', {}
            ),
            remove=_nothing,
        )
        t.equal(len(result.failed), 1)
        t.end()


@test('clean: progress is reported before each entry and once at the end')
def _(t):
    events = []

    def progress(target_scan, entry, done, total):
        events.append((target_scan.target.id, entry.path.name if entry else None, done, total))

    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        clean(_build(root, {'a': {'x': 10, 'y': 5}}), progress=progress)
        expected = [('a', 'x', 0, 15), ('a', 'y', 10, 15), ('a', None, 15, 15)]
        t.deep_equal(events, expected)
        t.end()


@test('clean: result totals are summed over targets')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        result = clean(_build(root, {'a': {'x': 1}, 'b': {'y': 2}}))
        expected = (3, 2)
        t.deep_equal((result.freed, result.targets[1].freed), expected)
        t.end()


@test('clean: remove_path: file')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        file = Path(name) / 'f'
        file.write_text('x')
        remove_path(file)
        t.not_ok(file.exists())
        t.end()


@test('clean: remove_path: directory tree')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        directory = Path(name) / 'd'
        (directory / 'sub').mkdir(parents=True)
        (directory / 'sub/f').write_text('x')
        remove_path(directory)
        t.not_ok(directory.exists())
        t.end()


@test('clean: remove_path: a symlink to a directory is removed, not followed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'real').mkdir()
        (root / 'real/f').write_text('x')
        (root / 'link').symlink_to(root / 'real')
        remove_path(root / 'link')
        t.not_ok((root / 'link').exists())
        t.end()


@test('clean: remove_path: the target of a symlink is kept')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'real').mkdir()
        (root / 'real/f').write_text('x')
        (root / 'link').symlink_to(root / 'real')
        remove_path(root / 'link')
        t.ok((root / 'real/f').exists())
        t.end()


@test('clean: remove_path: a missing path is fine')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        remove_path(Path(name) / 'nope')
        t.pass_('no error')
        t.end()


class _Locked:
    def is_dir(self):
        return False

    def is_symlink(self):
        return False

    def unlink(self, missing_ok=False):
        raise PermissionError('locked')


@test('clean: remove_path: an OS error does not crash')
def _(t):
    remove_path(_Locked())
    t.pass_('no error')
    t.end()
