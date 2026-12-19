"""Plain text report of a scan and of a clean. A view: it only prints core results.

One line per target: name, size, then details. Nothing decorative.
"""

import json
from collections.abc import Callable
from typing import NamedTuple

from disc_cleaner.cli.console import short, short_left, tilde
from disc_cleaner.core.clean import clean, remove_path
from disc_cleaner.core.scan import BLOCKED
from disc_cleaner.core.sizes import human

GAP = '  '
MIN_NAME = 8
MIN_PATH = 8


class Look(NamedTuple):
    """How to show a result: where home is (for `~`), and the two switches of the command line."""

    home: object
    verbose: bool = False
    show_all: bool = False


class Row(NamedTuple):
    """One output line. `detail` gets the room left on the line and returns the text for it."""

    name: str
    size: str
    detail: Callable
    tone: str = 'ok'


def _plural(count, word):
    return f'{count} {word}' if count == 1 else f'{count} {word}s'


def _visible(item, look):
    """Empty and missing targets are noise, --all shows them. A blocked one is never hidden."""
    return look.show_all or item.status == BLOCKED or (item.ok and item.size > 0)


def _detail(item, room, look, lead=()):
    """Reason or `lead`, then (with -v) the path and what stays. The path loses its start first."""
    head = [] if item.ok else [item.reason]
    head += lead
    tail = [f'keep {", ".join(item.kept)}'] if look.verbose and item.kept else []
    path = tilde(item.path, look.home) if look.verbose and item.path else ''
    path_room = room - len(GAP.join(head + tail)) - len(GAP) * bool(head or tail)
    path = short_left(path, path_room) if path_room >= MIN_PATH else ''

    return short(GAP.join(part for part in [*head, path, *tail] if part), room)


def _scan_row(item, look):
    return Row(
        item.target.title,
        human(item.size) if item.ok else item.status,
        lambda room: _detail(item, room, look),
        'ok' if item.ok else item.status,
    )


def _rows(result, look):
    return [_scan_row(item, look) for item in result.targets if _visible(item, look)]


def _total_row(label, size, detail=''):
    return Row(label, human(size), lambda room: short(detail, room), 'total')


def _widths(ui, rows):
    size = max(len(row.size) for row in rows)
    name = min(
        max(len(row.name) for row in rows), max(MIN_NAME, ui.columns() - 1 - len(GAP) - size)
    )

    return name, size


def _line(ui, row, widths):
    name, size = widths
    head = f'{short(row.name, name).ljust(name)}{GAP}{row.size.rjust(size)}'
    room = ui.columns() - 1 - len(head) - len(GAP)
    detail = row.detail(room) if room > 0 else ''

    if row.tone == 'ok':
        return head + (GAP + ui.dim(detail) if detail else '')

    paint = {'blocked': ui.red, 'missing': ui.yellow, 'total': ui.bold}[row.tone]

    return paint(head + (GAP + detail if detail else ''))


def _write(ui, rows, widths):
    for row in rows:
        ui.write(_line(ui, row, widths))


def show_scan(ui, result, source, look):
    rows = [*_rows(result, look), _total_row('total', result.size, _plural(result.count, 'file'))]
    _write(ui, rows, _widths(ui, rows))

    if look.verbose:
        ui.write(ui.dim(f'config: {short_left(tilde(source, look.home), ui.columns() - 9)}'))


def show_list(ui, result, look):
    """The rows of a scan without the total: the question that follows carries it.

    Call it only when there is something to free: then at least one row is visible.
    """
    rows = _rows(result, look)
    _write(ui, rows, _widths(ui, rows))


def show_scan_json(ui, result, source):
    data = {
        'config': str(source),
        'size': result.size,
        'count': result.count,
        'targets': [
            {
                'id': item.target.id,
                'title': item.target.title,
                'status': item.status,
                'reason': item.reason,
                'path': str(item.path) if item.path else None,
                'size': item.size,
                'count': item.count,
                'kept': list(item.kept),
            }
            for item in result.targets
        ],
    }
    ui.write(json.dumps(data, ensure_ascii=False, indent=2))


def _progress(ui):
    def progress(_target_scan, entry, done, total):
        if entry is None:
            ui.bar(1, 'done')
            ui.end_bar()

            return

        ui.bar(done / total if total else 1, entry.path.name)

    return progress


def show_clean(ui, result, look, *, dry, remove=remove_path):
    """Clean every ok target. Return (bytes freed, failed entries).

    The live progress line of a target is replaced by its result line.
    """
    verb = 'would free' if dry else 'freed'
    widths = _widths(ui, [*_rows(result, look), _total_row(verb, result.size)])
    freed = 0
    failed = []

    for item in result.targets:
        shown = _visible(item, look)

        if not item.ok:
            if shown:
                _write(ui, [_scan_row(item, look)], widths)

            continue

        outcome = clean(
            result, ids={item.target.id}, dry=dry, remove=remove, progress=_progress(ui)
        )
        freed += outcome.freed
        failed += outcome.failed

        if shown:
            row = Row(
                item.target.title,
                human(outcome.freed),
                lambda room, item=item: _detail(item, room, look, [verb]),
            )
            _write(ui, [row], widths)

        for entry in outcome.failed:
            ui.write(ui.red(f'{item.target.title}: could not remove {entry.path.name}'))

    _write(ui, [_total_row(verb, freed)], widths)

    return freed, failed
