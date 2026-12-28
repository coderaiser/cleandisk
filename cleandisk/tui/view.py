"""Turn a session into what the screen shows: a title, 38 column lines and buttons.

Pure functions. No UI toolkit: the toolkit only draws a `View`.
"""

import textwrap
from dataclasses import dataclass, replace

from cleandisk.core.scan import BLOCKED, MISSING
from cleandisk.tui.format import (
    INNER,
    compact_count,
    compact_size,
    elapsed_text,
    fit,
    precise_size,
    progress_line,
    row,
)
from cleandisk.tui.state import (
    ACTIVE,
    CHECKED,
    CHECKING,
    CLEANING,
    DONE,
    FAILED,
    QUEUED,
    RESULT,
    SCANNING,
    START,
    STOPPED,
)

NOTE_INDENT = 4
INTRO = (
    'Frees disk space: removes caches and',
    'old versions of developer tools.',
    '',
    'They come back when you need them.',
    '',
)
STEPS = (
    'Press Scan to begin.',
    'Nothing is deleted until you confirm.',
)


@dataclass(frozen=True)
class Button:
    key: str
    label: str
    enabled: bool = True


@dataclass(frozen=True)
class View:
    title: str
    body: tuple
    footer: tuple = ()
    buttons: tuple = ()
    cursor: int | None = None
    follow: int | None = None


def _view(title, lines, footer=(), buttons=(), **marks):
    """`follow` is the body line that has to stay on screen."""
    return View(title, tuple(lines), tuple(footer), tuple(buttons), **marks)


def _menu_buttons(*first):
    return (*first, Button('exit', 'Exit'))


def _size_count(item):
    return f'{compact_size(item.size):>4} {compact_count(item.count):>5}'


def _scan_lines(session, inner):
    lines = []

    for title, state, item in session.scan_rows:
        if state == CHECKING:
            lines.append(row('[*]', title, 'checking...', inner))
        elif state != CHECKED:
            continue
        elif item.ok and item.entries:
            lines.append(row('[+]', title, _size_count(item), inner))
        else:
            lines.append(row('[-]', title, _why_not(item), inner))

    return lines


def _why_not(item):
    if item.status == MISSING:
        return 'not found'

    return 'blocked' if item.status == BLOCKED else 'empty'


CLEAN_MARK = {DONE: '[v]', ACTIVE: '[*]', QUEUED: '[ ]', FAILED: '[!]'}
CLEAN_WORD = {DONE: ' done', ACTIVE: '...', QUEUED: '', FAILED: ' failed'}


def _clean_lines(session, inner):
    return [
        row(CLEAN_MARK[state], title, f'{compact_size(item.size)}{CLEAN_WORD[state]}', inner)
        for title, state, item in session.clean_rows
    ]


def _start(session, _cursor, _inner):
    lines = [
        *INTRO,
        *STEPS,
        *(['Dry run: nothing is deleted.'] if session.dry else []),
    ]

    title = f'CLEANDISK {session.version}'.rstrip()

    return _view(title, lines, buttons=_menu_buttons(Button('scan', 'Scan')))


def _checking_line(session, inner):
    """One line always: a long title is cut, so the lines below it do not move."""
    done = min(len(session.scans) + 1, session.paths)
    title = session.config.targets[done - 1].title

    return fit(f'{session.spinner} Checking {done} of {session.paths}: {title}', inner).rstrip()


def _seen_line(session):
    size = compact_size(session.seen_size)
    count = compact_count(session.seen_count)

    return f'Found: {size}, {count} files   {elapsed_text(session.elapsed)}'


def _scanning(session, _cursor, inner):
    lines = _scan_lines(session, inner)

    return _view(
        'SCANNING...',
        lines,
        footer=(
            progress_line(session.progress, inner),
            _checking_line(session, inner),
            _seen_line(session),
        ),
        buttons=(Button('stop', 'Stop'),),
        follow=len(lines) - 1 if lines else None,
    )


def _notes(session, inner):
    notes = []

    if session.blocked:
        notes.append(
            'Blocked: ' + ', '.join(f'{title} ({reason})' for title, reason in session.blocked)
        )

    lines = []

    for note in notes:
        lines += [' ' * NOTE_INDENT + part for part in textwrap.wrap(note, inner - NOTE_INDENT)]

    return lines


def _result(session, cursor, inner):
    found = session.found
    lines = [
        row(
            '[X]' if item.target.id in session.selected else '[ ]',
            item.target.title,
            _size_count(item),
            inner,
        )
        for item in found
    ] or [' ' * NOTE_INDENT + 'Nothing to clean.']
    notes = _notes(session, inner)
    cursor = min(cursor, len(found) - 1) if found else None

    return _view(
        'SCAN RESULT',
        [*lines, *([''] if notes else []), *notes],
        footer=(
            f'Sel: {session.selected_count}   Will free: {compact_size(session.selected_size)}',
        ),
        buttons=_menu_buttons(
            Button('clean', 'Clean', session.can_clean),
            Button('rescan', 'Rescan'),
        ),
        cursor=cursor,
        follow=cursor,
    )


def _freed_line(session):
    return f'Freed: {compact_size(session.freed)} / {compact_size(session.total_size)}'


def _cleaning(session, _cursor, inner):
    states = [state for _title, state, _item in session.clean_rows]

    return _view(
        'CLEANING...',
        _clean_lines(session, inner),
        footer=(
            progress_line(session.progress, inner),
            f'{_freed_line(session)}   Elapsed:{elapsed_text(session.elapsed)}',
        ),
        buttons=(Button('stop', 'Stop'),),
        follow=states.index(ACTIVE) if ACTIVE in states else None,
    )


def _done(session, _cursor, inner):
    footer = [
        progress_line(session.progress, inner),
        f'Freed: {compact_size(session.freed)}   '
        f'Free: {precise_size(session.free_before)}->{precise_size(session.free_after)}',
    ]

    if session.failed_count:
        noun = 'entry' if session.failed_count == 1 else 'entries'
        footer.append(f'Failed: {session.failed_count} {noun}')

    return _view(
        'DONE', _clean_lines(session, inner), footer, _menu_buttons(Button('scan', 'Scan again'))
    )


def _stopped(session, _cursor, inner):
    scanning = session.kind == SCANNING
    lines = [
        'Scan stopped by user' if scanning else 'Cleanup stopped by user',
        f'Completed: {session.completed} of {session.total} {"paths" if scanning else "items"}',
    ]

    if not scanning:
        lines.append(_freed_line(session))

    lines += ['', *(_scan_lines(session, inner) if scanning else _clean_lines(session, inner))]

    return _view('STOPPED', lines, buttons=_menu_buttons(Button('resume', 'Resume')))


RENDERERS = {
    START: _start,
    SCANNING: _scanning,
    RESULT: _result,
    CLEANING: _cleaning,
    DONE: _done,
    STOPPED: _stopped,
}


def render(session, cursor, inner=INNER):
    """What to show for `inner` columns. Every body line is exactly that wide."""
    view = RENDERERS[session.phase](session, cursor, inner)

    return replace(view, body=tuple(fit(line, inner) for line in view.body))


def confirm_lines(session):
    count = session.selected_count
    noun = 'item' if count == 1 else 'items'
    last = 'Dry run: nothing is deleted.' if session.dry else 'This cannot be undone.'

    return (
        f'Remove {count} selected {noun}?',
        f'This will free about {compact_size(session.selected_size)}.',
        '',
        last,
    )


STOPS = {SCANNING: 'The scan stops.', CLEANING: 'The cleanup stops.'}


def exit_lines(session):
    lines = ('Exit Cleandisk?',)

    if session.phase in STOPS:
        return (*lines, '', STOPS[session.phase])

    return lines
