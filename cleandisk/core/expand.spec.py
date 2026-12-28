from pathlib import Path

from tapify import test

from cleandisk.core.expand import expand_path

HOME = Path('/home/me')


@test('expand: ~ is the home directory')
def _(t):
    result = expand_path('~', {}, HOME)
    t.deep_equal(result, HOME)
    t.end()


@test('expand: ~/ prefix is the home directory')
def _(t):
    result = expand_path('~/.cache/x', {}, HOME)
    t.deep_equal(result, Path('/home/me/.cache/x'))
    t.end()


@test('expand: ~user is not supported')
def _(t):
    t.not_ok(expand_path('~other/x', {}, HOME))
    t.end()


@test('expand: $VAR')
def _(t):
    result = expand_path('$ROOT/a', {'ROOT': '/r'}, HOME)
    t.deep_equal(result, Path('/r/a'))
    t.end()


@test('expand: ${VAR}')
def _(t):
    result = expand_path('${ROOT}/a', {'ROOT': '/r'}, HOME)
    t.deep_equal(result, Path('/r/a'))
    t.end()


@test('expand: unset variable')
def _(t):
    t.not_ok(expand_path('$ROOT/a', {}, HOME))
    t.end()


@test('expand: empty variable')
def _(t):
    t.not_ok(expand_path('$ROOT/a', {'ROOT': ''}, HOME))
    t.end()


@test('expand: relative path is refused')
def _(t):
    t.not_ok(expand_path('a/b', {}, HOME))
    t.end()


@test('expand: dots are normalized')
def _(t):
    result = expand_path('/a/b/../c', {}, HOME)
    t.deep_equal(result, Path('/a/c'))
    t.end()


@test('expand: cannot climb above the root')
def _(t):
    result = expand_path('/a/../..', {}, HOME)
    t.deep_equal(result, Path('/'))
    t.end()
