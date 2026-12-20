import functools
import io
import json
import stat
import tempfile
from pathlib import Path
from unittest import mock

from tapify import test as _tapify_test

from disc_cleaner.cli.console import Ui
from disc_cleaner.cli.report import Look, show_clean, show_scan, show_scan_json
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


def _has(text, *needles):
    return all(needle in text for needle in needles)


def _ui(columns=80, *, color=False):
    stream = io.StringIO()

    return Ui(stream, color=color, columns=lambda: columns), stream


def _result(root, *, current='v2'):
    """Targets: ok `cache` (2 files), ok `node` (keeps v2), missing, blocked."""
    (root / 'cache').mkdir()
    (root / 'cache/a').write_bytes(b'x' * 10)
    (root / 'cache/b').write_bytes(b'x' * 5)

    for version in ('v1', 'v2'):
        (root / 'node' / version).mkdir(parents=True)
        (root / 'node' / version / 'f').write_bytes(b'x' * 100)

    config = Config(
        targets=(
            Target(id='cache', title='Cache', paths=('$ROOT/cache',), icon='C'),
            Target(
                id='node', title='Node', paths=('$ROOT/node',), keep=('{node_version}',), icon='N'
            ),
            Target(id='gone', title='Gone', paths=('$ROOT/gone',)),
            Target(id='root', title='Root', paths=('/',)),
        ),
    )

    return scan(config, {'ROOT': str(root)}, root / 'home', {'node_version': lambda: current})


def _nothing(_path):
    return None


def _lines(stream):
    return stream.getvalue().splitlines()


@test('report: show_scan: one line per target, the total at the end')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_scan(ui, _result(Path(name)), 'my.toml', Look(Path(name)))
        expected = [
            'Cache      15B',
            'Node      100B',
            'Root   blocked  protected path',
            'total     115B  3 files',
        ]
        result = _lines(stream)
        t.deep_equal(result, expected)
        t.end()


@test('report: show_scan: no icons, no rules, no config line')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_scan(ui, _result(Path(name)), 'my.toml', Look(Path(name)))
        out = stream.getvalue()
        marks = ('─', '🔍', '💾', 'C ', 'my.toml', str(Path(name) / 'cache'))
        t.not_ok(any(mark in out for mark in marks))
        t.end()


@test('report: show_scan: a missing target is hidden, a blocked one is not')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_scan(ui, _result(Path(name)), 'x', Look(Path(name)))
        out = stream.getvalue()
        expected = (False, True)
        t.deep_equal((_has(out, 'Gone'), _has(out, 'Root', 'protected path')), expected)
        t.end()


@test('report: show_scan: a target with nothing in it is hidden')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'empty').mkdir()
        config = Config(targets=(Target(id='e', title='E', paths=('$ROOT/empty',)),))
        ui, stream = _ui()
        show_scan(ui, scan(config, {'ROOT': name}, root / 'h', {}), 'x', Look(root))
        result = _lines(stream)
        expected = ['total  0B  0 files']
        t.deep_equal(result, expected)
        t.end()


@test('report: show_scan: --all lists the empty and the missing ones too')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_scan(ui, _result(Path(name)), 'x', Look(Path(name), show_all=True))
        expected = [
            'Cache      15B',
            'Node      100B',
            'Gone   missing  not found',
            'Root   blocked  protected path',
            'total     115B  3 files',
        ]
        result = _lines(stream)
        t.deep_equal(result, expected)
        t.end()


@test('report: show_scan: --all says why a path cannot be resolved')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        config = Config(targets=(Target(id='x', title='X', paths=('$NOPE/x',)),))
        ui, stream = _ui()
        show_scan(ui, scan(config, {}, Path(name), {}), 'x', Look(Path(name), show_all=True))
        t.ok(_has(stream.getvalue(), 'cannot be resolved'))
        t.end()


@test('report: show_scan: -v adds paths with ~, what is kept and the config')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_scan(ui, _result(Path(name)), 'my.toml', Look(Path(name), verbose=True))
        expected = [
            'Cache      15B  ~/cache',
            'Node      100B  ~/node  keep v2',
            'Root   blocked  protected path  /',
            'total     115B  3 files',
            'config: my.toml',
        ]
        result = _lines(stream)
        t.deep_equal(result, expected)
        t.end()


@test('report: show_scan: -v cuts a long path at the start, never in the middle')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui(30)
        show_scan(ui, _result(Path(name)), 'x', Look(Path(name) / 'elsewhere', verbose=True))
        line = _lines(stream)[0]
        t.ok(_has(line, 'Cache', '…') and line.endswith('/cache') and len(line) <= 29)
        t.end()


@test('report: show_scan: fits a 30 column terminal')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui(30)
        source = 'a-very-long-config-file-name-that-goes-on.toml'
        show_scan(ui, _result(Path(name)), source, Look(Path(name), verbose=True, show_all=True))
        t.ok(all(len(line) <= 29 for line in _lines(stream)))
        t.end()


@test('report: show_scan: a long title is cut to fit')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'd').mkdir()
        (root / 'd/f').write_bytes(b'x')
        title = 'A title that is much too long for this terminal'
        config = Config(targets=(Target(id='d', title=title, paths=('$ROOT/d',)),))
        ui, stream = _ui(30)
        show_scan(ui, scan(config, {'ROOT': name}, root / 'h', {}), 'x', Look(root))
        t.ok(all(len(line) <= 29 for line in _lines(stream)) and '…' in stream.getvalue())
        t.end()


@test('report: show_scan: one file is not "1 files"')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'd').mkdir()
        (root / 'd/f').write_bytes(b'x')
        config = Config(targets=(Target(id='d', title='D', paths=('$ROOT/d',)),))
        ui, stream = _ui()
        show_scan(ui, scan(config, {'ROOT': name}, root / 'h', {}), 'x', Look(root))
        t.ok(_lines(stream)[-1].endswith('1 file'))
        t.end()


@test('report: show_scan: colors do not change the layout')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        plain, plain_stream = _ui()
        painted, painted_stream = _ui(color=True)
        result = _result(Path(name))
        show_scan(plain, result, 'x', Look(Path(name), verbose=True))
        show_scan(painted, result, 'x', Look(Path(name), verbose=True))
        stripped = painted_stream.getvalue()

        for code in ('1', '2', '31'):
            stripped = stripped.replace(f'\033[{code}m', '')

        t.equal(stripped.replace('\033[0m', ''), plain_stream.getvalue())
        t.end()


@test('report: show_scan_json: the whole scan as data')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        ui, stream = _ui()
        show_scan_json(ui, _result(root), 'my.toml')
        data = json.loads(stream.getvalue())
        cache, node, gone, protected = data['targets']
        expected = (
            'my.toml',
            115,
            3,
            {
                'id': 'cache',
                'title': 'Cache',
                'status': 'ok',
                'reason': '',
                'path': str(root / 'cache'),
                'size': 15,
                'count': 2,
                'kept': [],
            },
            ['v2'],
            ('missing', str(root / 'gone'), 'not found'),
            'blocked',
        )
        t.deep_equal(
            (
                data['config'],
                data['size'],
                data['count'],
                cache,
                node['kept'],
                (gone['status'], gone['path'], gone['reason']),
                protected['status'],
            ),
            expected,
        )
        t.end()


@test('report: show_scan_json: a path that cannot be resolved is null')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        config = Config(targets=(Target(id='x', title='X', paths=('$NOPE/x',)),))
        ui, stream = _ui()
        show_scan_json(ui, scan(config, {}, Path(name), {}), 'x')
        t.not_ok(json.loads(stream.getvalue())['targets'][0]['path'])
        t.end()


@test('report: show_clean: removes what the scan found and returns the totals')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        ui, _stream = _ui()
        freed, failed = show_clean(ui, _result(root), Look(root), dry=False)
        expected = (115, [], [], ['v2'])
        t.deep_equal(
            (
                freed,
                failed,
                sorted(p.name for p in (root / 'cache').iterdir()),
                sorted(p.name for p in (root / 'node').iterdir()),
            ),
            expected,
        )
        t.end()


@test('report: show_clean: one line per target and the total')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_clean(ui, _result(Path(name)), Look(Path(name)), dry=False)
        expected = [
            'Cache      15B  freed',
            'Node      100B  freed',
            'Root   blocked  protected path',
            'freed     115B',
        ]
        result = _lines(stream)
        t.deep_equal(result, expected)
        t.end()


@test('report: show_clean: dry run changes nothing and says "would free"')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        ui, stream = _ui()
        freed, _failed = show_clean(ui, _result(root), Look(root), dry=True)
        expected = (115, ['a', 'b'], True)
        t.deep_equal(
            (
                freed,
                sorted(p.name for p in (root / 'cache').iterdir()),
                _has(stream.getvalue(), 'would free  ', '115B')
                and 'freed' not in stream.getvalue(),
            ),
            expected,
        )
        t.end()


@test('report: show_clean: a blocked target says why and is skipped, a missing one is silent')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_clean(ui, _result(Path(name)), Look(Path(name)), dry=True)
        out = stream.getvalue()
        expected = (True, False)
        t.deep_equal((_has(out, 'Root', 'protected path'), 'Gone' in out), expected)
        t.end()


@test('report: show_clean: --all also lists the missing and the empty ones')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_clean(ui, _result(Path(name)), Look(Path(name), show_all=True), dry=True)
        t.ok(_has(stream.getvalue(), 'Gone', 'missing', 'not found'))
        t.end()


@test('report: show_clean: an entry that stays is reported')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        freed, failed = show_clean(
            ui, _result(Path(name)), Look(Path(name)), dry=False, remove=_nothing
        )
        expected = (0, 3, True)
        t.deep_equal(
            (
                freed,
                len(failed),
                _has(stream.getvalue(), 'Cache: could not remove a', 'could not remove b'),
            ),
            expected,
        )
        t.end()


@test('report: show_clean: an empty target is silent, the total is still printed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'empty').mkdir()
        (root / 'empty/zero').write_bytes(b'')
        config = Config(targets=(Target(id='e', title='E', paths=('$ROOT/empty',)),))
        ui, stream = _ui()
        show_clean(ui, scan(config, {'ROOT': name}, root / 'h', {}), Look(root), dry=False)
        result = _lines(stream)
        expected = ['freed  0B']
        t.deep_equal(result, expected)
        t.end()


@test('report: show_clean: -v adds the paths')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_clean(ui, _result(Path(name)), Look(Path(name), verbose=True), dry=False)
        t.ok(_has(stream.getvalue(), 'freed  ~/cache', 'freed  ~/node  keep v2'))
        t.end()


@test('report: show_clean: on a terminal the progress line is replaced by the result')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui(color=True)
        show_clean(ui, _result(Path(name)), Look(Path(name)), dry=False)
        out = stream.getvalue()
        t.ok(_has(out, '\r\033[2K', '100.0%') and '\n\n' not in out)
        t.end()


@test('report: show_clean: without a terminal there is no progress output at all')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_clean(ui, _result(Path(name)), Look(Path(name)), dry=False)
        t.ok('%' not in stream.getvalue() and '\r' not in stream.getvalue())
        t.end()
