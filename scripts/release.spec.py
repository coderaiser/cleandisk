import sys
import tempfile
from pathlib import Path

from tapify import test

from scripts import release


def _error(function, *args):
    try:
        function(*args)
    except (ValueError, RuntimeError) as error:
        return str(error)

    return ''


class FakeRunner:
    def __init__(self, outputs=None):
        self.calls = []
        self.outputs = outputs or {}

    def __call__(self, command):
        self.calls.append(command)

        return self.outputs.get(' '.join(command), '')


def _release(kind, outputs, old_changelog=None):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'disc_cleaner').mkdir(parents=True)
        (root / 'pyproject.toml').write_text('name = "disc-cleaner"\nversion = "0.1.0"\n')
        (root / 'disc_cleaner/__init__.py').write_text('__version__ = "0.1.0"\n')

        if old_changelog:
            (root / 'CHANGELOG.md').write_text(old_changelog)

        runner = FakeRunner(outputs)
        version = release.run_release(kind, runner=runner, root=root, today='2026-12-16')

        return {
            'version': version,
            'calls': runner.calls,
            'pyproject': (root / 'pyproject.toml').read_text(),
            'init': (root / 'disc_cleaner/__init__.py').read_text(),
            'changelog': (root / 'CHANGELOG.md').read_text(),
        }


PATCH = {
    'git describe --tags --abbrev=0': 'v0.1.0\n',
    'git log v0.1.0..HEAD --format=%s': 'fix: parser: empty input\n',
}


@test('release: bump: patch')
def _(t):
    result = release.bump('1.4.2', 'patch')
    t.equal(result, '1.4.3')
    t.end()


@test('release: bump: minor resets patch')
def _(t):
    result = release.bump('1.4.2', 'minor')
    t.equal(result, '1.5.0')
    t.end()


@test('release: bump: major resets minor and patch')
def _(t):
    result = release.bump('1.4.2', 'major')
    t.equal(result, '2.0.0')
    t.end()


@test('release: bump: invalid version')
def _(t):
    t.match(_error(release.bump, '1.4', 'patch'), 'invalid version')
    t.end()


@test('release: bump: invalid kind')
def _(t):
    t.match(_error(release.bump, '1.4.2', 'huge'), 'invalid kind')
    t.end()


@test('release: parse_commit: type, scope, message')
def _(t):
    result = release.parse_commit('fix: parser: handle empty input')
    expected = ('fix', 'parser', 'handle empty input')
    t.deep_equal(result, expected)
    t.end()


@test('release: parse_commit: nested scope stays in the scope')
def _(t):
    result = release.parse_commit('fix: tapify: operators: not_match')
    expected = ('fix', 'tapify: operators', 'not_match')
    t.deep_equal(result, expected)
    t.end()


@test('release: parse_commit: no scope')
def _(t):
    result = release.parse_commit('fix: parse_args')
    expected = ('fix', '', 'parse_args')
    t.deep_equal(result, expected)
    t.end()


@test('release: parse_commit: unknown type')
def _(t):
    t.not_ok(release.parse_commit('docs: badges'))
    t.end()


@test('release: parse_commit: no type')
def _(t):
    t.not_ok(release.parse_commit('no type'))
    t.end()


@test('release: render_changelog: groups by type')
def _(t):
    subjects = [
        'chore: release: v0.1.0',
        'fix: parser: handle empty input',
        'feature: api: add user authentication',
        'chore: deps: update dependencies',
        'unknown subject',
    ]
    expected = (
        '## 0.2.0 - 2026-12-16\n\n'
        '### Features\n\n- api: add user authentication\n\n'
        '### Bug Fixes\n\n- parser: handle empty input\n\n'
        '### Maintenance\n\n- deps: update dependencies\n'
    )
    result = release.render_changelog('0.2.0', '2026-12-16', subjects)
    t.equal(result, expected)
    t.end()


@test('release: render_changelog: no scope')
def _(t):
    result = release.render_changelog('0.1.1', '2026-12-16', ['fix: parse_args'])
    t.match(result, '- parse_args')
    t.end()


@test('release: render_changelog: no commits')
def _(t):
    result = release.render_changelog('0.1.1', '2026-12-16', [])
    t.equal(result, '## 0.1.1 - 2026-12-16\n')
    t.end()


@test('release: add_to_changelog: new file')
def _(t):
    result = release.add_to_changelog('', '## 0.1.1 - 2026-12-16\n')
    t.equal(result, '# Changelog\n\n## 0.1.1 - 2026-12-16\n')
    t.end()


@test('release: add_to_changelog: newest section goes first')
def _(t):
    old = '# Changelog\n\n## 0.1.0 - 2026-12-01\n'
    expected = '# Changelog\n\n## 0.1.1 - 2026-12-16\n\n## 0.1.0 - 2026-12-01\n'
    result = release.add_to_changelog(old, '## 0.1.1 - 2026-12-16\n')
    t.equal(result, expected)
    t.end()


CHANGELOG = '# Changelog\n\n## 0.1.1 - 2026-12-16\n\n- a\n\n## 0.1.0 - 2026-12-01\n\n- b\n'


@test('release: extract_notes: newest version')
def _(t):
    result = release.extract_notes(CHANGELOG, '0.1.1')
    t.equal(result, '- a\n')
    t.end()


@test('release: extract_notes: last version')
def _(t):
    result = release.extract_notes(CHANGELOG, '0.1.0')
    t.equal(result, '- b\n')
    t.end()


@test('release: extract_notes: missing version')
def _(t):
    t.match(_error(release.extract_notes, '# Changelog\n', '9.9.9'), 'no changelog entry')
    t.end()


@test('release: set_version: pyproject')
def _(t):
    result = release.set_version('name = "a"\nversion = "0.1.0"\n', '0.1.1')
    t.equal(result, 'name = "a"\nversion = "0.1.1"\n')
    t.end()


@test('release: set_version: python file')
def _(t):
    result = release.set_version('__version__ = "0.1.0"\n', '0.1.1')
    t.equal(result, '__version__ = "0.1.1"\n')
    t.end()


@test('release: read_version')
def _(t):
    result = release.read_version('name = "a"\nversion = "0.1.0"\n')
    t.equal(result, '0.1.0')
    t.end()


@test('release: read_version: missing')
def _(t):
    t.match(_error(release.read_version, "name = 'a'\n"), 'version not found')
    t.end()


@test('release: run: stops when the working tree is dirty')
def _(t):
    runner = FakeRunner({'git status --porcelain': ' M file.py\n'})
    error = _error(
        lambda: release.run_release('patch', runner=runner, root=None, today='2026-12-16')
    )
    t.match(error, 'working tree is not clean')
    t.end()


@test('release: run: dirty tree runs no other command')
def _(t):
    runner = FakeRunner({'git status --porcelain': ' M file.py\n'})
    _error(lambda: release.run_release('patch', runner=runner, root=None, today='2026-12-16'))
    expected = [['git', 'status', '--porcelain']]
    t.deep_equal(runner.calls, expected)
    t.end()


@test('release: run: patch returns the new version')
def _(t):
    t.equal(_release('patch', PATCH)['version'], '0.1.1')
    t.end()


@test('release: run: patch updates pyproject')
def _(t):
    t.match(_release('patch', PATCH)['pyproject'], 'version = "0.1.1"')
    t.end()


@test('release: run: patch updates __version__')
def _(t):
    t.match(_release('patch', PATCH)['init'], '"0.1.1"')
    t.end()


@test('release: run: patch writes the changelog')
def _(t):
    t.match(_release('patch', PATCH)['changelog'], '## 0.1.1 - 2026-12-16\n\n### Bug Fixes')
    t.end()


@test('release: run: patch runs commands in order')
def _(t):
    expected = [
        ['git', 'status', '--porcelain'],
        ['git', 'describe', '--tags', '--abbrev=0'],
        ['git', 'log', 'v0.1.0..HEAD', '--format=%s'],
        ['uv', 'lock'],
        ['uv', 'build'],
        ['git', 'add', '-A'],
        ['git', 'commit', '-m', 'chore: release: v0.1.1'],
        ['git', 'tag', 'v0.1.1'],
        ['git', 'push'],
        ['git', 'push', 'origin', 'v0.1.1'],
    ]
    t.deep_equal(_release('patch', PATCH)['calls'], expected)
    t.end()


def _no_tag_release():
    class NoTag(FakeRunner):
        def __call__(self, command):
            if command[:2] == ['git', 'describe']:
                raise RuntimeError('no tags')

            return super().__call__(command)

    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'disc_cleaner').mkdir(parents=True)
        (root / 'pyproject.toml').write_text('version = "0.1.0"\n')
        (root / 'disc_cleaner/__init__.py').write_text('__version__ = "0.1.0"\n')
        (root / 'CHANGELOG.md').write_text('# Changelog\n\n## 0.1.0 - 2026-12-01\n')
        runner = NoTag({'git log --format=%s': 'feature: api: add\n'})
        version = release.run_release('minor', runner=runner, root=root, today='2026-12-16')

        return version, runner.calls, (root / 'CHANGELOG.md').read_text()


@test('release: run: first release returns the new version')
def _(t):
    t.equal(_no_tag_release()[0], '0.2.0')
    t.end()


@test('release: run: first release reads the whole history')
def _(t):
    t.ok(['git', 'log', '--format=%s'] in _no_tag_release()[1])
    t.end()


@test('release: run: first release keeps the old changelog entries')
def _(t):
    t.match(_no_tag_release()[2], '## 0.1.0 - 2026-12-01')
    t.end()


@test('release: main: notes exit code')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        path = Path(name) / 'CHANGELOG.md'
        path.write_text('# Changelog\n\n## 0.1.1 - 2026-12-16\n\n- a\n')
        code = release.main(['notes', 'v0.1.1'], write=lambda _: None, changelog=str(path))
    t.equal(code, 0)
    t.end()


@test('release: main: notes output')
def _(t):
    out = []

    with tempfile.TemporaryDirectory() as name:
        path = Path(name) / 'CHANGELOG.md'
        path.write_text('# Changelog\n\n## 0.1.1 - 2026-12-16\n\n- a\n')
        release.main(['notes', 'v0.1.1'], write=out.append, changelog=str(path))
    expected = ['- a\n']
    t.deep_equal(out, expected)
    t.end()


@test('release: main: no arguments')
def _(t):
    result = release.main([], write=lambda _: None)
    t.equal(result, 2)
    t.end()


@test('release: main: unknown kind prints usage')
def _(t):
    out = []
    release.main(['huge'], write=out.append)
    t.match(out[0], 'usage')
    t.end()


@test('release: main: release prints the version')
def _(t):
    out = []
    release.main(['minor'], write=out.append, run=lambda _: '1.2.3')
    expected = ['released v1.2.3\n']
    t.deep_equal(out, expected)
    t.end()


@test('release: main: release passes the kind')
def _(t):
    calls = []
    code = release.main(['minor'], write=lambda _: None, run=lambda kind: calls.append(kind) or '1')
    expected = [0, ['minor']]
    t.deep_equal([code, calls], expected)
    t.end()


@test('release: shell: returns the output of a command')
def _(t):
    result = release.shell([sys.executable, '-c', "print('ok')"]).strip()
    t.equal(result, 'ok')
    t.end()
