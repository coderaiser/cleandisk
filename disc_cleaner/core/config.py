import tomllib
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

DEFAULT_NAME = 'disk-clean.toml'
BUILT_IN = 'built-in defaults'
TOP_KEYS = {'target'}
TARGET_KEYS = {'id', 'title', 'path', 'keep', 'icon', 'description'}
DEFAULT_ICON = '📁'


class ConfigError(ValueError):
    """The config cannot be read or is not valid."""


@dataclass(frozen=True)
class Target:
    id: str
    title: str
    paths: tuple
    keep: tuple = ()
    icon: str = DEFAULT_ICON
    description: str = ''


@dataclass(frozen=True)
class Config:
    targets: tuple


def parse_config(text):
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f'invalid TOML: {error}') from error

    _check_keys(data, TOP_KEYS, 'config')
    items = data.get('target')

    if not isinstance(items, list) or not items:
        raise ConfigError('config has no [[target]]')

    targets = tuple(_parse_target(item, number) for number, item in enumerate(items, 1))
    _check_unique(targets)

    return Config(targets=targets)


def default_config_text():
    return resources.files('disc_cleaner.core').joinpath(DEFAULT_NAME).read_text(encoding='utf-8')


def read_config(explicit, env, home):
    """Return (text, source). Order: --config, the user config, the built-in one.

    A file in the current directory is never used: a cleaner must not run
    a list of deletions that came with a project.
    """
    if explicit:
        return _read(Path(explicit)), explicit

    base = Path(env['XDG_CONFIG_HOME']) if env.get('XDG_CONFIG_HOME') else home / '.config'
    user = base / 'disc-cleaner' / DEFAULT_NAME

    if user.is_file():
        return _read(user), str(user)

    return default_config_text(), BUILT_IN


def _read(path):
    try:
        return path.read_text(encoding='utf-8')
    except OSError as error:
        raise ConfigError(f'cannot read {path}: {error.strerror}') from error


def _check_keys(table, allowed, where):
    for key in table:
        if key not in allowed:
            raise ConfigError(f'{where}: unknown key "{key}"')


def _parse_target(item, number):
    where = f'target #{number}'

    if not isinstance(item, dict):
        raise ConfigError(f'{where}: must be a table')

    _check_keys(item, TARGET_KEYS, where)
    target_id = _string(item, 'id', where)
    where = f'target {target_id}'

    return Target(
        id=target_id,
        title=_string(item, 'title', where),
        paths=_strings(item, 'path', where, single=True),
        keep=_strings(item, 'keep', where, required=False),
        icon=_string(item, 'icon', where, default=DEFAULT_ICON),
        description=_string(item, 'description', where, default=''),
    )


def _string(table, key, where, *, default=None):
    value = table.get(key, default)

    if not isinstance(value, str):
        raise ConfigError(f'{where}: "{key}" must be a string')

    return value


def _strings(table, key, where, *, single=False, required=True):
    value = table.get(key, None if required else [])

    if single and isinstance(value, str):
        value = [value]

    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        kind = 'a string or a list of strings' if single else 'a list of strings'
        raise ConfigError(f'{where}: "{key}" must be {kind}')

    if required and not value:
        raise ConfigError(f'{where}: "{key}" must not be empty')

    return tuple(value)


def _check_unique(targets):
    seen = set()

    for target in targets:
        if target.id in seen:
            raise ConfigError(f'duplicate target id "{target.id}"')

        seen.add(target.id)


def load_config(explicit, env, home):
    """Read and parse the config. Return (config, source)."""
    text, source = read_config(explicit, env, home)

    try:
        return parse_config(text), source
    except ConfigError as error:
        raise ConfigError(f'{source}: {error}') from error
