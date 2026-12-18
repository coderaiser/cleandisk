import tempfile
from pathlib import Path

from tapify import test

from disc_cleaner.locations import find_locations


@test('locations: NVM_DIR wins')
def _(t):
    found = find_locations({'NVM_DIR': '/x/nvm'}, Path('/h'))
    expected = (Path('/x/nvm/.cache'), Path('/x/nvm/versions/node'))
    t.deep_equal(
        (found.nvm_cache, found.node_versions),
        expected,
    )
    t.end()


@test('locations: nvm defaults to ~/.nvm')
def _(t):
    found = find_locations({}, Path('/h'))
    t.equal(found.node_versions, Path('/h/.nvm/versions/node'))
    t.end()


@test('locations: BUN_INSTALL_CACHE_DIR wins')
def _(t):
    found = find_locations({'BUN_INSTALL_CACHE_DIR': '/c', 'BUN_INSTALL': '/b'}, Path('/h'))
    t.equal(found.bun_cache, Path('/c'))
    t.end()


@test('locations: BUN_INSTALL points to install/cache')
def _(t):
    found = find_locations({'BUN_INSTALL': '/b'}, Path('/h'))
    t.equal(found.bun_cache, Path('/b/install/cache'))
    t.end()


@test('locations: bun falls back to ~/.bun when nothing exists')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        found = find_locations({}, Path(name))
        t.equal(found.bun_cache, Path(name) / '.bun/install/cache')
    t.end()


@test('locations: bun picks the existing XDG-style directory')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        cache = Path(name) / '.local/share/bun/install/cache'
        cache.mkdir(parents=True)
        t.equal(find_locations({}, Path(name)).bun_cache, cache)
    t.end()
