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


def path_size(path):
    """Bytes used by a file, a symlink or a directory tree. Symlinks are not followed."""
    path = Path(path)

    if path.is_symlink() or path.is_file():
        return path.lstat().st_size

    total = 0

    for root, _dirs, files in os.walk(path):
        for name in files:
            with contextlib.suppress(OSError):
                total += (Path(root) / name).lstat().st_size

    return total


def disk_free(path):
    return shutil.disk_usage(path).free
