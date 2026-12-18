import contextlib
import shutil
from dataclasses import dataclass


@dataclass(frozen=True)
class TargetClean:
    scan: object
    freed: int
    failed: tuple


@dataclass(frozen=True)
class CleanResult:
    targets: tuple

    @property
    def freed(self):
        return sum(item.freed for item in self.targets)

    @property
    def failed(self):
        return tuple(entry for item in self.targets for entry in item.failed)


def remove_path(path):
    """Delete a file, a link or a directory tree. A link is removed, never followed."""
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, ignore_errors=True)

        return

    with contextlib.suppress(OSError):
        path.unlink(missing_ok=True)


def remove_entry(entry, *, dry=False, remove=remove_path):
    """Remove one entry. Return True when it is gone, or would be gone in a dry run."""
    if dry:
        return True

    remove(entry.path)

    return not (entry.path.exists() or entry.path.is_symlink())


def _ignore(_target_scan, _entry, _done, _total):
    return None


def clean(scan_result, *, ids=None, dry=False, remove=remove_path, progress=_ignore):
    """Remove the entries of the ok targets, or of the targets named in `ids`.

    `progress(target_scan, entry, done, total)` runs before each entry, and
    once more with `entry=None` when the target is done.
    """
    selected = [
        item for item in scan_result.targets if item.ok and (ids is None or item.target.id in ids)
    ]

    return CleanResult(
        targets=tuple(_clean_target(item, dry, remove, progress) for item in selected),
    )


def _clean_target(target_scan, dry, remove, progress):
    total = target_scan.size
    done = 0
    freed = 0
    failed = []

    for entry in target_scan.entries:
        progress(target_scan, entry, done, total)

        if remove_entry(entry, dry=dry, remove=remove):
            freed += entry.size
        else:
            failed.append(entry)

        done += entry.size

    progress(target_scan, None, total, total)

    return TargetClean(target_scan, freed, tuple(failed))
