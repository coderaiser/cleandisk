import os
import shutil
import stat
from pathlib import Path

UNITS = ('B', 'K', 'M', 'G')
KILO = 1024
BLOCK = 512  # st_blocks is counted in units of 512 bytes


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


def measure(path, progress=_ignore, links=None):
    """Return (bytes, files) a file, a symlink or a directory tree takes on the disk.

    Bytes are the allocated blocks, not the length of the content, so a sparse file
    counts for what it holds and a small file counts for its whole block.
    A directory counts too: removing it gives its block back.
    A hard link frees its blocks only with the last link, so `links` remembers how many
    links of each file were seen. Pass the same dict for the entries of one target:
    the blocks go to the entry that holds the last link. A file that has a link outside
    the measured paths frees nothing and counts for 0.
    A symlink counts as one file and is not followed.
    `progress(size, count)` runs after each directory of the tree, with the sums so far.
    """
    path = Path(path)
    links = {} if links is None else links

    if path.is_symlink() or path.is_file():
        return _blocks(path, links) or 0, 1

    size = _blocks(path, links) or 0
    count = 0

    for root, dirs, files in os.walk(path):
        for name in dirs:
            size += _blocks(Path(root) / name, links) or 0

        for name in files:
            blocks = _blocks(Path(root) / name, links)

            if blocks is not None:
                size += blocks
                count += 1

        progress(size, count)

    return size, count


def _blocks(path, links):
    """Return the bytes the path gives back when removed, or None when it is unreadable."""
    try:
        info = path.lstat()
    except OSError:
        return None

    if info.st_nlink > 1 and not stat.S_ISDIR(info.st_mode):
        key = (info.st_dev, info.st_ino)
        links[key] = links.get(key, 0) + 1

        if links[key] < info.st_nlink:
            return 0

    return info.st_blocks * BLOCK


def disk_free(path):
    return shutil.disk_usage(path).free
