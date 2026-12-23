import tempfile
from importlib.metadata import PackageNotFoundError
from pathlib import Path

from tapify import test

from cleandisk._version import read_version


def _missing(name):
    raise PackageNotFoundError(name)


@test('cleandisk: _version: read_version: metadata')
def _(t):
    result = read_version('hello', get=lambda name: f'{name}-1.2.3')
    expected = 'hello-1.2.3'
    t.equal(result, expected)
    t.end()


@test('cleandisk: _version: read_version: no metadata, pyproject.toml')
def _(t):
    with tempfile.TemporaryDirectory() as directory:
        pyproject = Path(directory) / 'pyproject.toml'
        pyproject.write_text('[project]\nname = "hello"\nversion = "4.5.6"\n', encoding='utf-8')
        result = read_version('hello', get=_missing, pyproject=pyproject)
    expected = '4.5.6'

    t.equal(result, expected)
    t.end()


@test('cleandisk: _version: read_version: default pyproject.toml')
def _(t):
    result = read_version('cleandisk-not-installed', get=_missing)
    t.ok(result.count('.') == 2)
    t.end()
