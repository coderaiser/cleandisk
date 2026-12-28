import tempfile
from pathlib import Path

from tapify import test

from cleandisk.core.config import (
    DEFAULT_NAME,
    ConfigError,
    Target,
    default_config_text,
    load_config,
    parse_config,
    read_config,
)

MINIMAL = """
[[target]]
id = "a"
title = "A"
path = "/a"
"""


def _error(text):
    try:
        parse_config(text)
    except ConfigError as error:
        return str(error)

    return ''


def _has(text, *needles):
    return all(needle in text for needle in needles)


@test('config: parse: defaults')
def _(t):
    expected = Target(id='a', title='A', paths=('/a',), keep=(), icon='📁', description='')
    result = parse_config(MINIMAL).targets
    t.deep_equal(result, (expected,))
    t.end()


@test('config: parse: every field')
def _(t):
    text = """
[[target]]
id = "a"
title = "A"
icon = "🍞"
description = "d"
path = ["/a", "/b"]
keep = ["x", "{v}"]
"""
    expected = Target(
        id='a',
        title='A',
        paths=('/a', '/b'),
        keep=('x', '{v}'),
        icon='🍞',
        description='d',
    )
    result = parse_config(text).targets
    t.deep_equal(result, (expected,))
    t.end()


@test('config: parse: targets keep their order')
def _(t):
    text = MINIMAL + '\n[[target]]\nid = "b"\ntitle = "B"\npath = "/b"\n'
    expected = ['a', 'b']
    t.deep_equal([target.id for target in parse_config(text).targets], expected)
    t.end()


@test('config: parse: invalid TOML')
def _(t):
    t.ok(_has(_error('[[target'), 'invalid TOML'))
    t.end()


@test('config: parse: no targets')
def _(t):
    t.ok(_has(_error(''), 'no [[target]]'))
    t.end()


@test('config: parse: unknown top-level key')
def _(t):
    t.ok(_has(_error(MINIMAL + '\nfoo = 1\n'), 'unknown key', 'foo'))
    t.end()


@test('config: parse: target must be a table')
def _(t):
    t.ok(_has(_error('target = [1]'), 'target #1', 'table'))
    t.end()


@test('config: parse: target is not a list')
def _(t):
    t.ok(_has(_error('[target]\nid = "a"'), 'no [[target]]'))
    t.end()


@test('config: parse: missing id')
def _(t):
    t.ok(_has(_error('[[target]]\ntitle = "A"\npath = "/a"'), 'target #1', '"id"'))
    t.end()


@test('config: parse: id must be a string')
def _(t):
    t.ok(_has(_error('[[target]]\nid = 1\ntitle = "A"\npath = "/a"'), '"id"', 'string'))
    t.end()


@test('config: parse: missing title')
def _(t):
    t.ok(_has(_error('[[target]]\nid = "a"\npath = "/a"'), 'target a', '"title"'))
    t.end()


@test('config: parse: missing path')
def _(t):
    t.ok(_has(_error('[[target]]\nid = "a"\ntitle = "A"'), '"path"'))
    t.end()


@test('config: parse: path must be a string or a list of strings')
def _(t):
    text = '[[target]]\nid = "a"\ntitle = "A"\npath = 1'
    t.ok(_has(_error(text), '"path"', 'string'))
    t.end()


@test('config: parse: path list must hold strings')
def _(t):
    text = '[[target]]\nid = "a"\ntitle = "A"\npath = ["/a", 1]'
    t.ok(_has(_error(text), '"path"'))
    t.end()


@test('config: parse: path list must not be empty')
def _(t):
    text = '[[target]]\nid = "a"\ntitle = "A"\npath = []'
    t.ok(_has(_error(text), '"path"', 'empty'))
    t.end()


@test('config: parse: keep must be a list of strings')
def _(t):
    text = MINIMAL + 'keep = "x"\n'
    t.ok(_has(_error(text), '"keep"', 'list'))
    t.end()


@test('config: parse: keep list must hold strings')
def _(t):
    text = MINIMAL + 'keep = [1]\n'
    t.ok(_has(_error(text), '"keep"', 'list'))
    t.end()


@test('config: parse: icon must be a string')
def _(t):
    t.ok(_has(_error(MINIMAL + 'icon = 1\n'), '"icon"', 'string'))
    t.end()


@test('config: parse: description must be a string')
def _(t):
    t.ok(_has(_error(MINIMAL + 'description = 1\n'), '"description"', 'string'))
    t.end()


@test('config: parse: a typo in a key is an error, not ignored')
def _(t):
    t.ok(_has(_error(MINIMAL + 'keeps = ["x"]\n'), 'unknown key', 'keeps'))
    t.end()


@test('config: parse: duplicate id')
def _(t):
    text = MINIMAL + MINIMAL
    t.ok(_has(_error(text), 'duplicate', '"a"'))
    t.end()


@test('config: default_config_text: the built-in config is valid')
def _(t):
    ids = [target.id for target in parse_config(default_config_text()).targets]
    expected = [
        'bun-cache',
        'node-versions',
        'nvm-cache',
        'npm-cache',
        'pip-cache',
        'uv-cache',
        'go-build',
        'playwright',
        'npx-cache',
        'yarn-cache',
        'pnpm-cache',
        'node-gyp',
        'puppeteer',
        'electron',
        'pre-commit',
        'cargo-registry',
        'homebrew-cache',
        'node-llama-cpp',
        'jetbrains-cache',
        'slack-service-worker',
        'slack-cache',
        'chrome-cache',
        'vscode-cached-data',
        'vscode-cache',
    ]
    t.deep_equal(ids, expected)
    t.end()


@test('config: default_config_text: old node versions keep the current one')
def _(t):
    targets = parse_config(default_config_text()).targets
    node = next(target for target in targets if target.id == 'node-versions')
    expected = ('{node_version}',)
    result = node.keep
    t.deep_equal(result, expected)
    t.end()


def _read(explicit, env, home):
    return read_config(explicit, env, home)


@test('config: read_config: explicit file wins')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        file = Path(name) / 'mine.toml'
        file.write_text(MINIMAL)
        text, source = _read(str(file), {}, Path(name))
        expected = (MINIMAL, str(file))
        t.deep_equal((text, source), expected)
        t.end()


@test('config: read_config: explicit file is missing')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        missing = str(Path(name) / 'nope.toml')
        try:
            _read(missing, {}, Path(name))
        except ConfigError as error:
            t.ok(_has(str(error), 'cannot read', missing))
        else:
            t.fail('no error')
        t.end()


@test('config: read_config: user config in ~/.config')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        home = Path(name)
        file = home / '.config/cleandisk' / DEFAULT_NAME
        file.parent.mkdir(parents=True)
        file.write_text(MINIMAL)
        result = _read(None, {}, home)
        expected = (MINIMAL, str(file))
        t.deep_equal(result, expected)
        t.end()


@test('config: read_config: user config in XDG_CONFIG_HOME')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        xdg = Path(name) / 'xdg'
        file = xdg / 'cleandisk' / DEFAULT_NAME
        file.parent.mkdir(parents=True)
        file.write_text(MINIMAL)
        result = _read(None, {'XDG_CONFIG_HOME': str(xdg)}, Path(name))
        expected = (MINIMAL, str(file))
        t.deep_equal(result, expected)
        t.end()


@test('config: read_config: falls back to the built-in config')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        result = _read(None, {}, Path(name))
        expected = (default_config_text(), 'built-in defaults')
        t.deep_equal(result, expected)
        t.end()


@test('config: read_config: a config in the current directory is never used')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        (Path(name) / DEFAULT_NAME).write_text(MINIMAL)
        result = _read(None, {}, Path(name))[1]
        expected = 'built-in defaults'
        t.equal(result, expected)
        t.end()


@test('config: load_config: parsed config and its source')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        file = Path(name) / 'mine.toml'
        file.write_text(MINIMAL)
        config, source = load_config(str(file), {}, Path(name))
        expected = (['a'], str(file))
        t.deep_equal(([target.id for target in config.targets], source), expected)
        t.end()


@test('config: load_config: an invalid config names its source')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        file = Path(name) / 'bad.toml'
        file.write_text('foo = 1')
        try:
            load_config(str(file), {}, Path(name))
        except ConfigError as error:
            t.ok(_has(str(error), str(file), 'unknown key'))
        else:
            t.fail('no error')
        t.end()
