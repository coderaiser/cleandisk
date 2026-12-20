import contextlib
import os
import shutil
from pathlib import Path

UNITS = ('B', 'K', 'M', 'G')
KILO = 1024


def human(size):
    """Format bytes: `512B`, `2.0K`, `3.0G`. Terabytes are the largest unit."""
    value = float(size)

    for unit in UNITS:
        if value < KILO:
            return f'{value:.0f}{unit}' if unit == 'B' else f'{value:.1f}{unit}'

        value /= KILO

    return f'{value:.1f}T'


def _ignore(*_args):
    """Nobody listens to the progress."""


def measure(path, progress=_ignore):
    """Return (bytes, files) of a file, a symlink or a directory tree.

    A symlink counts as one file and is not followed.
    `progress(size, count)` runs after each directory of the tree, with the sums so far.
    """
    path = Path(path)

    if path.is_symlink() or path.is_file():
        return path.lstat().st_size, 1

    size = 0
    count = 0

    for root, _dirs, files in os.walk(path):
        for name in files:
            with contextlib.suppress(OSError):
                size += (Path(root) / name).lstat().st_size
                count += 1

        progress(size, count)

    return size, count


def disk_free(path):
    return shutil.disk_usage(path).free
