import io
import sys
import tempfile
from pathlib import Path

from tapify import test

from disc_cleaner import __version__, exit_codes
from disc_cleaner.__main__ import main
from disc_cleaner.system import System


def _setup(root):
    bun = root / 'bun'
    nvm = root / 'nvm'
    bun.mkdir()
    (bun / 'pkg').write_bytes(b'x' * 100)
    (nvm / '.cache').mkdir(parents=True)
    (nvm / '.cache/tar').write_bytes(b'x' * 100)

    for version in ('v1.0.0', 'v2.0.0'):
        (nvm / 'versions/node' / version).mkdir(parents=True)
        (nvm / 'versions/node' / version / 'node').write_bytes(b'x' * 100)

    return {'NVM_DIR': str(nvm), 'BUN_INSTALL_CACHE_DIR': str(bun)}


def _free(_path):
    return 1024**3


def _has(text, *needles):
    return all(needle in text for needle in needles)


def _run(argv, *, current='v2.0.0', answer='y', inject=None):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        env = _setup(root)
        stream = io.StringIO()
        options = {
            'env': env,
            'home': root,
            'stream': stream,
            'ask': lambda _prompt: answer,
            'node_version': lambda _path: current,
            'free': _free,
        }
        options.update(inject or {})
        code = main(argv, system=System(**options))
        versions = Path(env['NVM_DIR']) / 'versions/node'

        return {
            'code': code,
            'out': stream.getvalue(),
            'versions': sorted(path.name for path in versions.iterdir()),
            'bun': sorted(path.name for path in Path(env['BUN_INSTALL_CACHE_DIR']).iterdir()),
            'nvm': sorted(path.name for path in (Path(env['NVM_DIR']) / '.cache').iterdir()),
        }


def _raise(error):
    def ask(_prompt):
        raise error

    return ask


@test('main: --help prints usage')
def _(t):
    result = _run(['--help'])
    expected = (exit_codes.OK, True)
    t.deep_equal((result['code'], _has(result['out'], 'usage: disc-cleaner')), expected)
    t.end()


@test('main: -h prints usage')
def _(t):
    t.ok(_has(_run(['-h'])['out'], '--dry-run'))
    t.end()


@test('main: --version prints the version')
def _(t):
    result = _run(['--version'])
    expected = (exit_codes.OK, f'v{__version__}\n')
    t.deep_equal((result['code'], result['out']), expected)
    t.end()


@test('main: -c prints the version')
def _(t):
    t.equal(_run(['-c'])['out'], f'v{__version__}\n')
    t.end()


@test('main: reads sys.argv when argv is not passed')
def _(t):
    argv = sys.argv
    sys.argv = ['disc-cleaner', '--version']
    stream = io.StringIO()

    try:
        code = main(system=System(stream=stream))
    finally:
        sys.argv = argv
    expected = (exit_codes.OK, f'v{__version__}\n')

    t.deep_equal((code, stream.getvalue()), expected)
    t.end()


@test('main: unknown option is an error')
def _(t):
    result = _run(['--nope'])
    expected = (exit_codes.INVALID_OPTION, True)
    t.deep_equal(
        (result['code'], _has(result['out'], 'unknown option: --nope', 'usage:')),
        expected,
    )
    t.end()


@test('main: --dry-run deletes nothing')
def _(t):
    result = _run(['--dry-run'])
    expected = (exit_codes.OK, ['v1.0.0', 'v2.0.0'], ['pkg'], ['tar'], True)
    t.deep_equal(
        (
            result['code'],
            result['versions'],
            result['bun'],
            result['nvm'],
            _has(result['out'], 'dry run', 'Would free: 300B'),
        ),
        expected,
    )
    t.end()


@test('main: --yes cleans without asking')
def _(t):
    result = _run(['--yes'], inject={'ask': _raise(AssertionError('asked'))})
    expected = (exit_codes.OK, ['v2.0.0'], [], [], True)
    t.deep_equal(
        (
            result['code'],
            result['versions'],
            result['bun'],
            result['nvm'],
            _has(result['out'], 'Freed: 300B', 'Free space: 1.0G'),
        ),
        expected,
    )
    t.end()


@test('main: answer y cleans')
def _(t):
    expected = ['v2.0.0']
    t.deep_equal(_run([], answer=' Y ')['versions'], expected)
    t.end()


@test('main: any other answer cancels')
def _(t):
    result = _run([], answer='n')
    expected = (exit_codes.OK, ['v1.0.0', 'v2.0.0'], True)
    t.deep_equal(
        (result['code'], result['versions'], _has(result['out'], 'cancelled')),
        expected,
    )
    t.end()


@test('main: closed stdin cancels')
def _(t):
    result = _run([], inject={'ask': _raise(EOFError())})
    expected = (['v1.0.0', 'v2.0.0'], True)
    t.deep_equal(
        (result['versions'], _has(result['out'], 'cancelled')),
        expected,
    )
    t.end()


@test('main: Ctrl+C exits with 130')
def _(t):
    result = _run([], inject={'ask': _raise(KeyboardInterrupt())})
    expected = (exit_codes.INTERRUPTED, True)
    t.deep_equal(
        (result['code'], _has(result['out'], 'interrupted')),
        expected,
    )
    t.end()


@test('main: unknown current node version aborts and deletes nothing')
def _(t):
    result = _run(['--yes'], current=None)
    expected = (exit_codes.FAIL, ['v1.0.0', 'v2.0.0'], ['pkg'], True)
    t.deep_equal(
        (
            result['code'],
            result['versions'],
            result['bun'],
            _has(result['out'], 'Cannot detect the current nvm Node version'),
        ),
        expected,
    )
    t.end()


@test('main: nvm without versions skips the node step')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        stream = io.StringIO()
        env = {'NVM_DIR': str(Path(name) / 'none'), 'BUN_INSTALL_CACHE_DIR': str(Path(name) / 'b')}
        system = System(env=env, home=Path(name), stream=stream, free=_free)
        code = main(['--yes'], system=system)
        expected = (exit_codes.OK, True)
        t.deep_equal((code, _has(stream.getvalue(), 'not found, skipping')), expected)
    t.end()
