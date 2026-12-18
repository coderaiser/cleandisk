import io
import tempfile
from pathlib import Path

from tapify import test

from disc_cleaner.cli.console import Ui
from disc_cleaner.cli.report import show_clean, show_scan
from disc_cleaner.core.config import Config, Target
from disc_cleaner.core.scan import scan


def _has(text, *needles):
    return all(needle in text for needle in needles)


def _ui(columns=80):
    stream = io.StringIO()

    return Ui(stream, color=False, columns=lambda: columns), stream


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


@test('report: show_scan: an ok target has its title, size and path')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_scan(ui, _result(Path(name)), 'my.toml')
        t.ok(_has(stream.getvalue(), 'C Cache', '15B', str(Path(name) / 'cache')))
        t.end()


@test('report: show_scan: shows the config source and the total')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_scan(ui, _result(Path(name)), 'my.toml')
        t.ok(_has(stream.getvalue(), 'my.toml', 'Can free: 115B in 3 files'))
        t.end()


@test('report: show_scan: names the version that stays')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_scan(ui, _result(Path(name)), 'x')
        t.ok(_has(stream.getvalue(), 'keeping v2'))
        t.end()


@test('report: show_scan: missing and blocked targets say why')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_scan(ui, _result(Path(name)), 'x')
        t.ok(_has(stream.getvalue(), 'Gone', 'not found', 'Root', 'protected path'))
        t.end()


@test('report: show_scan: a target without a resolvable path has no path line')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        config = Config(targets=(Target(id='x', title='X', paths=('$NOPE/x',)),))
        ui, stream = _ui()
        show_scan(ui, scan(config, {}, Path(name), {}), 'x')
        t.ok(_has(stream.getvalue(), 'cannot be resolved'))
        t.end()


@test('report: show_scan: fits a 30 column terminal')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui(30)
        show_scan(ui, _result(Path(name)), 'a-very-long-config-file-name.toml')
        t.ok(all(len(line) <= 30 for line in stream.getvalue().splitlines()))
        t.end()


@test('report: show_clean: removes what the scan found and returns the totals')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        ui, _stream = _ui()
        freed, failed = show_clean(ui, _result(root), dry=False)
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


@test('report: show_clean: steps and freed lines')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_clean(ui, _result(Path(name)), dry=False)
        t.ok(
            _has(
                stream.getvalue(),
                'Step 1/4  Cache',
                'Step 2/4  Node',
                'freed 15B',
                'freed 100B',
                '100.0%',
            )
        )
        t.end()


@test('report: show_clean: dry run changes nothing')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        ui, stream = _ui()
        freed, _failed = show_clean(ui, _result(root), dry=True)
        expected = (115, ['a', 'b'], True)
        t.deep_equal(
            (
                freed,
                sorted(p.name for p in (root / 'cache').iterdir()),
                _has(stream.getvalue(), 'would free 15B'),
            ),
            expected,
        )
        t.end()


@test('report: show_clean: skipped targets say why')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        show_clean(ui, _result(Path(name)), dry=True)
        t.ok(_has(stream.getvalue(), 'not found, skipping', 'protected path, skipping'))
        t.end()


@test('report: show_clean: an entry that stays is reported')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        ui, stream = _ui()
        freed, failed = show_clean(ui, _result(Path(name)), dry=False, remove=_nothing)
        expected = (0, 3, True)
        t.deep_equal(
            (
                freed,
                len(failed),
                _has(stream.getvalue(), 'could not remove a', 'could not remove b'),
            ),
            expected,
        )
        t.end()


@test('report: show_clean: a target with no size shows a full bar')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'empty').mkdir()
        (root / 'empty/zero').write_bytes(b'')
        config = Config(targets=(Target(id='e', title='E', paths=('$ROOT/empty',)),))
        ui, stream = _ui()
        show_clean(ui, scan(config, {'ROOT': name}, root / 'h', {}), dry=False)
        t.ok(_has(stream.getvalue(), '100.0%', 'freed 0B'))
        t.end()
