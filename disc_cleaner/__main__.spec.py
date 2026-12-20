import functools
import io
import json
import stat
import sys
import tempfile
from pathlib import Path
from unittest import mock

from tapify import test as _tapify_test

from disc_cleaner import __version__, exit_codes
from disc_cleaner.__main__ import main
from disc_cleaner.system import System

CONFIG = """
[[target]]
id = "bun"
title = "Bun cache"
path = "$BUN"

[[target]]
id = "node"
title = "Old Node"
path = "$NVM/versions/node"
keep = ["{node_version}"]

[[target]]
id = "nvm"
title = "nvm cache"
path = "$NVM/.cache"
"""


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

    (root / 'mine.toml').write_text(CONFIG)

    return {'BUN': str(bun), 'NVM': str(nvm)}


def _free(_path):
    return 1024**3


def _eighty():
    return 80


def _has(text, *needles):
    return all(needle in text for needle in needles)


def _run(argv, *, current='v2.0.0', answer='y', inject=None, config=True):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        env = _setup(root)
        stream = io.StringIO()
        options = {
            'env': env,
            'home': root,
            'stream': stream,
            'ask': lambda _prompt: answer,
            'variables': {'node_version': lambda: current},
            'free': _free,
            'interactive': False,
            'columns': _eighty,
        }
        options.update(inject or {})
        arguments = [*argv, '--config', str(root / 'mine.toml')] if config else argv
        code = main(arguments, system=System(**options))
        versions = Path(env['NVM']) / 'versions/node'

        return {
            'code': code,
            'out': stream.getvalue(),
            'versions': sorted(path.name for path in versions.iterdir()),
            'bun': sorted(path.name for path in Path(env['BUN']).iterdir()),
            'nvm': sorted(path.name for path in (Path(env['NVM']) / '.cache').iterdir()),
        }


def _raise(error):
    def ask(_prompt):
        raise error

    return ask


@test('main: --help prints usage')
def _(t):
    result = _run(['--help'], config=False)
    expected = (exit_codes.OK, True)
    t.deep_equal((result['code'], _has(result['out'], 'usage: disc-cleaner')), expected)
    t.end()


@test('main: -h prints usage')
def _(t):
    t.ok(_has(_run(['-h'], config=False)['out'], '--dry-run'))
    t.end()


@test('main: --version prints the version')
def _(t):
    result = _run(['--version'], config=False)
    expected = (exit_codes.OK, f'v{__version__}\n')
    t.deep_equal((result['code'], result['out']), expected)
    t.end()


@test('main: -c prints the version')
def _(t):
    t.equal(_run(['-c'], config=False)['out'], f'v{__version__}\n')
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
    result = _run(['--nope'], config=False)
    expected = (exit_codes.INVALID_OPTION, True)
    t.deep_equal(
        (result['code'], _has(result['out'], 'unknown option: --nope', 'usage:')),
        expected,
    )
    t.end()


@test('main: scan lists the targets and deletes nothing')
def _(t):
    result = _run(['scan'])
    expected = (exit_codes.OK, ['v1.0.0', 'v2.0.0'], ['pkg'], ['tar'], True)
    t.deep_equal(
        (
            result['code'],
            result['versions'],
            result['bun'],
            result['nvm'],
            _has(result['out'], 'Bun cache', 'Old Node', 'total', '300B  3 files'),
        ),
        expected,
    )
    t.end()


@test('main: scan reports a blocked target with exit code 1')
def _(t):
    result = _run(['scan'], current='v9.9.9')
    expected = (exit_codes.FAIL, True)
    t.deep_equal((result['code'], _has(result['out'], 'v9.9.9 is not in')), expected)
    t.end()


@test('main: scan prints one line per target and the total, nothing else')
def _(t):
    out = _run(['scan'])['out']
    lines = out.splitlines()
    expected = (4, 'total      300B  3 files', False)
    t.deep_equal(
        (len(lines), lines[-1], '🔍' in out or '─' in out),
        expected,
    )
    t.end()


@test('main: scan -v shows the config and the paths')
def _(t):
    result = _run(['scan', '-v'])
    t.ok(_has(result['out'], 'config: ', 'mine.toml', 'keep v2.0.0', '/nvm/versions/node'))
    t.end()


@test('main: scan --json is data only')
def _(t):
    result = _run(['scan', '--json'])
    data = json.loads(result['out'])
    expected = (exit_codes.OK, 300, 3, ['bun', 'node', 'nvm'])
    t.deep_equal(
        (result['code'], data['size'], data['count'], [item['id'] for item in data['targets']]),
        expected,
    )
    t.end()


@test('main: scan --all lists the targets with nothing to free')
def _(t):
    with_all = _run(['scan', '--all'], current='v1.0.0')
    t.ok(_has(with_all['out'], 'Old Node', '100B'))
    t.end()


@test('main: --json without scan is an error')
def _(t):
    result = _run(['clean', '--json'])
    expected = (exit_codes.INVALID_OPTION, ['v1.0.0', 'v2.0.0'], True)
    t.deep_equal(
        (result['code'], result['versions'], _has(result['out'], '--json works only with scan')),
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
            _has(result['out'], 'would free', '300B') and 'dry run' not in result['out'],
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
            _has(result['out'], 'freed', '300B') and 'Free space' not in result['out'],
        ),
        expected,
    )
    t.end()


@test('main: the question is one line with the size')
def _(t):
    prompts = []

    def ask(prompt):
        prompts.append(prompt)

        return 'n'

    result = _run([], inject={'ask': ask})
    expected = (['Free 300B? [y/N] '], True)
    t.deep_equal(
        (prompts, _has(result['out'], 'Bun cache', 'nvm cache') and 'total' not in result['out']),
        expected,
    )
    t.end()


@test('main: --yes prints the freed lines and the total only')
def _(t):
    out = _run(['--yes'])['out']
    result = out.splitlines()
    expected = [
        'Bun cache  100B  freed',
        'Old Node   100B  freed',
        'nvm cache  100B  freed',
        'freed      300B',
    ]
    t.deep_equal(
        result,
        expected,
    )
    t.end()


@test('main: -v adds the time and the free space')
def _(t):
    result = _run(['--yes', '-v'])
    t.ok(_has(result['out'], 'done in ', 'free space  1.0G → 1.0G'))
    t.end()


@test('main: nothing to free does not ask')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'empty').mkdir()
        (root / 'c.toml').write_text('[[target]]\nid = "e"\ntitle = "E"\npath = "$E"\n')
        stream = io.StringIO()
        system = System(
            env={'E': str(root / 'empty')},
            home=root,
            stream=stream,
            ask=_raise(AssertionError('asked')),
            variables={},
            free=_free,
            interactive=False,
        )
        code = main(['clean', '--config', str(root / 'c.toml')], system=system)
        expected = (exit_codes.OK, 'total  0B  0 files\n')
        t.deep_equal((code, stream.getvalue()), expected)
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
    t.deep_equal((result['versions'], _has(result['out'], 'cancelled')), expected)
    t.end()


@test('main: Ctrl+C exits with 130')
def _(t):
    result = _run([], inject={'ask': _raise(KeyboardInterrupt())})
    expected = (exit_codes.INTERRUPTED, True)
    t.deep_equal((result['code'], _has(result['out'], 'interrupted')), expected)
    t.end()


@test('main: a blocked target is skipped, the others are cleaned, exit code is 1')
def _(t):
    result = _run(['--yes'], current='v9.9.9')
    expected = (exit_codes.FAIL, ['v1.0.0', 'v2.0.0'], [], [])
    t.deep_equal(
        (result['code'], result['versions'], result['bun'], result['nvm']),
        expected,
    )
    t.end()


def _keep_everything(_path):
    return None


@test('main: an entry that cannot be removed gives exit code 1')
def _(t):
    result = _run(['--yes'], inject={'remove': _keep_everything})
    expected = (exit_codes.FAIL, ['pkg'], True)
    t.deep_equal(
        (result['code'], result['bun'], _has(result['out'], 'could not remove pkg')),
        expected,
    )
    t.end()


@test('main: a missing config file is an error')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        stream = io.StringIO()
        code = main(
            ['scan', '--config', str(Path(name) / 'no.toml')],
            system=System(stream=stream, home=Path(name)),
        )
        expected = (exit_codes.CONFIG, True)
        t.deep_equal((code, _has(stream.getvalue(), 'cannot read')), expected)
        t.end()


@test('main: an invalid config is an error')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        bad = Path(name) / 'bad.toml'
        bad.write_text('foo = 1')
        stream = io.StringIO()
        code = main(['scan', '--config', str(bad)], system=System(stream=stream, home=Path(name)))
        expected = (exit_codes.CONFIG, True)
        t.deep_equal((code, _has(stream.getvalue(), 'unknown key')), expected)
        t.end()


@test('main: without --config the built-in config is used')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        env = _setup(root)
        env.update(
            {'BUN_INSTALL_CACHE_DIR': env['BUN'], 'NVM_DIR': env['NVM'], 'XDG_CONFIG_HOME': name}
        )
        stream = io.StringIO()
        system = System(
            env=env,
            home=root,
            stream=stream,
            variables={'node_version': lambda: 'v2.0.0'},
            free=_free,
            columns=_eighty,
        )
        code = main(['scan', '-v'], system=system)
        expected = (exit_codes.OK, True)
        t.deep_equal(
            (code, _has(stream.getvalue(), 'built-in defaults', 'Bun cache', 'Old Node versions')),
            expected,
        )
        t.end()


class _Apps:
    """Stands in for `app.run()`: remembers the app and does not open a screen."""

    def __init__(self):
        self.apps = []

    def __call__(self, app):
        self.apps.append(app)


def _ui_run(argv, *, interactive):
    apps = _Apps()
    result = _run(argv, inject={'interactive': interactive, 'run_app': apps})

    return result, apps.apps


@test('main: ui opens the full screen app with the config and its source')
def _(t):
    result, apps = _ui_run(['ui'], interactive=False)
    session = apps[0].session
    expected = (exit_codes.OK, 1, 3, True, False)
    t.deep_equal(
        (
            result['code'],
            len(apps),
            session.paths,
            session.source.endswith('mine.toml'),
            session.dry,
        ),
        expected,
    )
    t.end()


@test('main: ui with --dry-run opens a dry run session')
def _(t):
    _result, apps = _ui_run(['ui', '--dry-run'], interactive=False)
    t.ok(apps[0].session.dry)
    t.end()


@test('main: no command on an interactive terminal opens the full screen app')
def _(t):
    _result, apps = _ui_run([], interactive=True)
    result = len(apps)
    t.equal(result, 1)
    t.end()


@test('main: no command in a pipe cleans in plain text')
def _(t):
    result, apps = _ui_run(['--dry-run'], interactive=False)
    expected = (0, True)
    t.deep_equal((len(apps), _has(result['out'], 'would free')), expected)
    t.end()


@test('main: an explicit command wins on an interactive terminal')
def _(t):
    result, apps = _ui_run(['scan'], interactive=True)
    expected = (0, True)
    t.deep_equal((len(apps), _has(result['out'], 'total')), expected)
    t.end()


@test('main: ui without Textual says how to install it')
def _(t):
    with mock.patch.dict(sys.modules, {'disc_cleaner.tui.app': None}):
        result, apps = _ui_run(['ui'], interactive=False)

    expected = (exit_codes.FAIL, 0, True)
    actual = (result['code'], len(apps), _has(result['out'], 'needs Textual', 'disc-cleaner[tui]'))
    t.deep_equal(actual, expected)
    t.end()
