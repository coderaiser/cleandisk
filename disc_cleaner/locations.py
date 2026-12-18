from pathlib import Path
from typing import NamedTuple


class Locations(NamedTuple):
    bun_cache: Path
    nvm_cache: Path
    node_versions: Path


def find_locations(env, home):
    nvm_dir = Path(env['NVM_DIR']) if 'NVM_DIR' in env else home / '.nvm'

    return Locations(
        bun_cache=_find_bun_cache(env, home),
        nvm_cache=nvm_dir / '.cache',
        node_versions=nvm_dir / 'versions/node',
    )


def _find_bun_cache(env, home):
    if 'BUN_INSTALL_CACHE_DIR' in env:
        return Path(env['BUN_INSTALL_CACHE_DIR'])

    if 'BUN_INSTALL' in env:
        return Path(env['BUN_INSTALL']) / 'install/cache'

    default = home / '.bun/install/cache'
    xdg = home / '.local/share/bun/install/cache'

    return xdg if xdg.is_dir() and not default.is_dir() else default
