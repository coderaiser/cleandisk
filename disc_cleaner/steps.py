import shutil
import subprocess

from disc_cleaner.sizes import human, path_size
from disc_cleaner.ui import short


def clear_entries(entries, ui, *, dry):
    """Delete every entry with a progress bar. Return the bytes freed."""
    sizes = {entry: path_size(entry) for entry in entries}
    total = sum(sizes.values())
    done = 0

    for entry in entries:
        ui.bar(done / total if total else 1, entry.name)

        if not dry:
            _remove(entry)

        done += sizes[entry]

    ui.bar(1, 'done')
    ui.end_bar()

    return total


def _remove(path):
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, ignore_errors=True)

        return

    path.unlink(missing_ok=True)


def _verb(dry):
    return 'would free' if dry else 'freed'


def _skip(ui):
    ui.write(ui.yellow('   ⚠️  not found, skipping'))

    return 0


def _clear_directory(directory, ui, *, dry):
    ui.write(ui.dim(f'   {short(directory, ui.columns() - 4)}'))
    freed = clear_entries(sorted(directory.iterdir()), ui, dry=dry)
    ui.write(f'   {ui.green("✅")} {_verb(dry)} {ui.bold(human(freed))}')

    return freed


def step_bun(locations, ui, *, dry):
    ui.header('🍞', 'Step 1/3  Bun cache')

    if not locations.bun_cache.is_dir():
        return _skip(ui)

    return _clear_directory(locations.bun_cache, ui, dry=dry)


def step_node(locations, ui, current, *, dry):
    ui.header('🟢', 'Step 2/3  Old Node versions')

    if not locations.node_versions.is_dir():
        return _skip(ui)

    ui.write(f'   {ui.cyan("📌")} keeping current: {ui.bold(current)}')
    old = sorted(
        path for path in locations.node_versions.iterdir() if path.is_dir() and path.name != current
    )

    if not old:
        ui.write(f'   {ui.green("✨ nothing to remove")}')

        return 0

    for path in old:
        ui.write(f'   {ui.red("🗑️ ")} {path.name:<12} {ui.dim(human(path_size(path)))}')

    freed = clear_entries(old, ui, dry=dry)
    ui.write(
        f'   {ui.green("✅")} {_verb(dry)} {ui.bold(human(freed))} from {len(old)} versions',
    )

    return freed


def step_nvm_cache(locations, ui, *, dry):
    ui.header('📦', 'Step 3/3  nvm cache')

    if not locations.nvm_cache.is_dir():
        return _skip(ui)

    return _clear_directory(locations.nvm_cache, ui, dry=dry)


def run_node_version(command=('node', '-v')):
    """Output of `node -v`, empty when node cannot be run."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return ''

    return result.stdout.strip()


def current_node_version(node_versions, run=run_node_version):
    """The active Node version when nvm manages it, otherwise None."""
    version = run()

    return version if version and (node_versions / version).is_dir() else None
