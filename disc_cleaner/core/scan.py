import re
from dataclasses import dataclass

from disc_cleaner.core.expand import expand_path
from disc_cleaner.core.sizes import measure

OK = 'ok'
MISSING = 'missing'
BLOCKED = 'blocked'
PLACEHOLDER = re.compile(r'\{(\w+)\}')


@dataclass(frozen=True)
class Entry:
    """One thing inside a target directory: a file, a link or a directory."""

    path: object
    size: int
    count: int


@dataclass(frozen=True)
class TargetScan:
    target: object
    path: object
    status: str
    reason: str = ''
    entries: tuple = ()
    kept: tuple = ()

    @property
    def ok(self):
        return self.status == OK

    @property
    def size(self):
        return sum(entry.size for entry in self.entries)

    @property
    def count(self):
        return sum(entry.count for entry in self.entries)


def _ignore(*_args):
    """Nobody listens to the progress."""


@dataclass(frozen=True)
class ScanResult:
    targets: tuple

    @property
    def size(self):
        return sum(item.size for item in self.targets)

    @property
    def count(self):
        return sum(item.count for item in self.targets)

    @property
    def blocked(self):
        return tuple(item for item in self.targets if item.status == BLOCKED)


def scan(config, env, home, variables):
    """Look at every target. Nothing is changed on disk."""
    return ScanResult(
        targets=tuple(scan_target(target, env, home, variables) for target in config.targets),
    )


def scan_target(target, env, home, variables, progress=_ignore):
    """Look at one target.

    `progress(share, size, count)` runs while its entries are measured: the share
    of entries done, from 0 to 1, and the bytes and files seen so far.
    """
    candidates = [path for raw in target.paths if (path := expand_path(raw, env, home))]

    if not candidates:
        return TargetScan(target, None, MISSING, 'path cannot be resolved')

    path = next((candidate for candidate in candidates if candidate.is_dir()), candidates[0])

    if _is_protected(path, home):
        return TargetScan(target, path, BLOCKED, 'protected path')

    if not path.is_dir():
        return TargetScan(target, path, MISSING, 'not found')

    kept, reason = _resolve_keep(target.keep, path, variables)

    if reason:
        return TargetScan(target, path, BLOCKED, reason)

    children = [child for child in sorted(path.iterdir()) if child.name not in kept]

    return TargetScan(target, path, OK, entries=_entries(children, progress), kept=kept)


def _entries(children, progress):
    entries = []
    links = {}
    size = 0
    count = 0

    for done, child in enumerate(children):
        report = _inside(progress, done / len(children), size, count)
        entry = Entry(child, *measure(child, report, links))
        entries.append(entry)
        size += entry.size
        count += entry.count
        progress((done + 1) / len(children), size, count)

    return tuple(entries)


def _inside(progress, share, size, count):
    """Report what is seen inside an entry on top of the sums of the entries before it."""

    def report(more_size, more_count):
        progress(share, size + more_size, count + more_count)

    return report


def _is_protected(path, home):
    return path == home or path == type(path)(path.anchor) or path in home.parents


def _resolve_keep(keep, path, variables):
    """Return (names to keep, reason). A reason means the target must not be cleaned."""
    names = []

    for raw in keep:
        match = PLACEHOLDER.fullmatch(raw)

        if not match:
            names.append(raw)
            continue

        value = variables.get(match.group(1), lambda: '')()

        if not value:
            return (), f'cannot resolve {raw}'

        if not (path / value).exists():
            return (), f'{value} is not in {path}'

        names.append(value)

    return tuple(names), ''
