import io
import sys
import tempfile
from pathlib import Path

from tapify import test

from disc_cleaner.locations import Locations
from disc_cleaner.steps import (
    clear_entries,
    current_node_version,
    run_node_version,
    step_bun,
    step_node,
    step_nvm_cache,
)
from disc_cleaner.ui import Ui


def _ui():
    stream = io.StringIO()

    return Ui(stream, color=False, columns=lambda: 80), stream


def _fixture(root):
    """Build fake bun cache, nvm cache and three node versions, 100 bytes each."""
    bun = root / 'bun'
    nvm = root / 'nvm'
    (bun / 'pkg').mkdir(parents=True)
    (bun / 'pkg/file').write_bytes(b'x' * 100)
    (bun / 'single').write_bytes(b'x' * 100)
    (nvm / '.cache/bin').mkdir(parents=True)
    (nvm / '.cache/bin/tar').write_bytes(b'x' * 100)

    for version in ('v1.0.0', 'v2.0.0', 'v3.0.0'):
        (nvm / 'versions/node' / version).mkdir(parents=True)
        (nvm / 'versions/node' / version / 'node').write_bytes(b'x' * 100)

    return Locations(bun, nvm / '.cache', nvm / 'versions/node')


def _has(text, *needles):
    return all(needle in text for needle in needles)


def _run(function, *args, **kwargs):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        locations = _fixture(root)
        ui, stream = _ui()
        result = function(locations, ui, *args, **kwargs)
        names = sorted(path.name for path in locations.node_versions.iterdir())

        return {
            'result': result,
            'out': stream.getvalue(),
            'bun': sorted(path.name for path in locations.bun_cache.iterdir()),
            'nvm': sorted(path.name for path in locations.nvm_cache.iterdir()),
            'versions': names,
        }


@test('steps: clear_entries: removes files, directories and symlinks')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'dir').mkdir()
        (root / 'dir/a').write_bytes(b'x' * 10)
        (root / 'file').write_bytes(b'x' * 5)
        (root / 'link').symlink_to(root / 'dir')
        ui, _ = _ui()
        entries = [root / 'dir', root / 'file', root / 'link']
        freed = clear_entries(entries, ui, dry=False)
        expected = ([], True)
        t.deep_equal((sorted(path.name for path in root.iterdir()), freed >= 15), expected)
    t.end()


@test('steps: clear_entries: dry run keeps everything')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'file').write_bytes(b'x' * 5)
        ui, _ = _ui()
        freed = clear_entries([root / 'file'], ui, dry=True)
        expected = (True, 5)
        t.deep_equal(((root / 'file').exists(), freed), expected)
    t.end()


@test('steps: clear_entries: nothing to clear')
def _(t):
    ui, stream = _ui()
    freed = clear_entries([], ui, dry=False)
    expected = (0, True)
    t.deep_equal((freed, _has(stream.getvalue(), '100.0%')), expected)
    t.end()


@test('steps: step_bun: clears the cache')
def _(t):
    result = _run(step_bun, dry=False)
    expected = ([], 200, True)
    t.deep_equal(
        (result['bun'], result['result'], _has(result['out'], 'freed 200B')),
        expected,
    )
    t.end()


@test('steps: step_bun: dry run')
def _(t):
    result = _run(step_bun, dry=True)
    expected = (['pkg', 'single'], True)
    t.deep_equal(
        (result['bun'], _has(result['out'], 'would free 200B')),
        expected,
    )
    t.end()


@test('steps: step_bun: missing directory is skipped')
def _(t):
    ui, stream = _ui()
    locations = Locations(Path('/nope/bun'), Path('/nope/nvm'), Path('/nope/node'))
    freed = step_bun(locations, ui, dry=False)
    expected = (0, True)
    t.deep_equal((freed, _has(stream.getvalue(), 'not found, skipping')), expected)
    t.end()


@test('steps: step_nvm_cache: clears the cache')
def _(t):
    result = _run(step_nvm_cache, dry=False)
    expected = ([], 100)
    t.deep_equal((result['nvm'], result['result']), expected)
    t.end()


@test('steps: step_nvm_cache: missing directory is skipped')
def _(t):
    ui, stream = _ui()
    locations = Locations(Path('/nope/bun'), Path('/nope/nvm'), Path('/nope/node'))
    freed = step_nvm_cache(locations, ui, dry=False)
    expected = (0, True)
    t.deep_equal((freed, _has(stream.getvalue(), 'not found, skipping')), expected)
    t.end()


@test('steps: step_node: removes every version except the current one')
def _(t):
    result = _run(step_node, 'v2.0.0', dry=False)
    expected = (['v2.0.0'], 200, True)
    t.deep_equal(
        (
            result['versions'],
            result['result'],
            _has(result['out'], 'keeping current: v2.0.0', 'freed 200B from 2 versions'),
        ),
        expected,
    )
    t.end()


@test('steps: step_node: dry run keeps every version')
def _(t):
    result = _run(step_node, 'v2.0.0', dry=True)
    expected = (['v1.0.0', 'v2.0.0', 'v3.0.0'], True)
    t.deep_equal(
        (result['versions'], _has(result['out'], 'would free 200B from 2 versions')),
        expected,
    )
    t.end()


@test('steps: step_node: nothing to remove')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        locations = _fixture(Path(name))

        for version in ('v1.0.0', 'v3.0.0'):
            (locations.node_versions / version / 'node').unlink()
            (locations.node_versions / version).rmdir()

        ui, stream = _ui()
        freed = step_node(locations, ui, 'v2.0.0', dry=False)
        expected = (0, True)
        t.deep_equal((freed, _has(stream.getvalue(), 'nothing to remove')), expected)
    t.end()


@test('steps: step_node: missing directory is skipped')
def _(t):
    ui, stream = _ui()
    locations = Locations(Path('/nope/bun'), Path('/nope/nvm'), Path('/nope/node'))
    freed = step_node(locations, ui, None, dry=False)
    expected = (0, True)
    t.deep_equal((freed, _has(stream.getvalue(), 'not found, skipping')), expected)
    t.end()


@test('steps: run_node_version: output of the command')
def _(t):
    command = [sys.executable, '-c', 'print("v1.2.3")']
    result = run_node_version(command)
    t.equal(result, 'v1.2.3')
    t.end()


@test('steps: run_node_version: missing command is empty')
def _(t):
    t.not_ok(run_node_version(['definitely-not-a-command-xyz']))
    t.end()


@test('steps: current_node_version: installed version')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        locations = _fixture(Path(name))
        result = current_node_version(locations.node_versions, lambda: 'v3.0.0')
        t.equal(result, 'v3.0.0')
    t.end()


@test('steps: current_node_version: version outside nvm is unknown')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        locations = _fixture(Path(name))
        t.not_ok(current_node_version(locations.node_versions, lambda: 'v9.9.9'))
    t.end()


@test('steps: current_node_version: node is not installed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        locations = _fixture(Path(name))
        t.not_ok(current_node_version(locations.node_versions, lambda: ''))
    t.end()
