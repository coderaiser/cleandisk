"""Turn a session into what the screen shows: a title, 38 column lines and buttons.

Pure functions. No UI toolkit: the toolkit only draws a `View`.
"""

import textwrap
from dataclasses import dataclass

from disc_cleaner.core.scan import BLOCKED, MISSING
from disc_cleaner.tui.format import (
    INNER,
    compact_count,
    compact_size,
    elapsed_text,
    fit,
    precise_size,
    progress_line,
    row,
)
from disc_cleaner.tui.state import (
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


def _view(title, lines, footer=(), buttons=(), cursor=None):
    return View(
        title, tuple(fit(line, INNER) for line in lines), tuple(footer), tuple(buttons), cursor
    )


def _menu_buttons(*first):
    return (*first, Button('menu', 'Menu'), Button('exit', 'Exit'))


def _size_count(item):
    return f'{compact_size(item.size):>4} {compact_count(item.count):>5}'


def _scan_lines(session):
    lines = []

    for title, state, item in session.scan_rows:
        if state == CHECKING:
            lines.append(row('[ ]', title, 'checking...'))
        elif state != CHECKED:
            lines.append(row('   ', title, 'pending'))
        elif item.ok and item.entries:
            lines.append(row('[+]', title, _size_count(item)))
        else:
            lines.append(row('[-]', title, _why_not(item)))

    return lines


def _why_not(item):
    if item.status == MISSING:
        return 'not found'

    return 'blocked' if item.status == BLOCKED else 'empty'


CLEAN_MARK = {DONE: '[v]', ACTIVE: '[*]', QUEUED: '[ ]', FAILED: '[!]'}
CLEAN_WORD = {DONE: ' done', ACTIVE: '...', QUEUED: '', FAILED: ' failed'}


def _clean_lines(session):
    return [
        row(CLEAN_MARK[state], title, f'{compact_size(item.size)}{CLEAN_WORD[state]}')
        for title, state, item in session.clean_rows
    ]


def _start(session, _cursor):
    source = session.source
    room = INNER

    if len(source) > room:
        source = '…' + source[-(room - 1) :]

    lines = [
        f'Config: {session.paths} paths loaded',
        source,
        '',
        'Press SCAN to check disk',
        'for safe-to-remove files',
    ]

    if session.dry:
        lines += ['', 'Dry run: nothing is deleted.']

    return _view('DISK CLEANER', lines, buttons=_menu_buttons(Button('scan', 'Scan')))


def _scanning(session, _cursor):
    return _view(
        'SCANNING...',
        _scan_lines(session),
        footer=(progress_line(session.progress),),
        buttons=(Button('stop', 'Stop'),),
    )


def _notes(session):
    notes = []

    if session.not_found:
        notes.append('Not found: ' + ', '.join(session.not_found))

    if session.blocked:
        notes.append(
            'Blocked: ' + ', '.join(f'{title} ({reason})' for title, reason in session.blocked)
        )

    lines = []

    for note in notes:
        lines += [' ' * NOTE_INDENT + part for part in textwrap.wrap(note, INNER - NOTE_INDENT)]

    return lines


def _result(session, cursor):
    found = session.found
    lines = [
        row(
            '[X]' if item.target.id in session.selected else '[ ]',
            item.target.title,
            _size_count(item),
        )
        for item in found
    ] or [' ' * NOTE_INDENT + 'Nothing to clean.']
    notes = _notes(session)

    return _view(
        'SCAN RESULT',
        [*lines, *([''] if notes else []), *notes],
        footer=(
            f'Sel: {session.selected_count}   Will free: {compact_size(session.selected_size)}',
        ),
        buttons=_menu_buttons(
            Button('clean', 'Clean', session.can_clean),
            Button('scan', 'Scan'),
        ),
        cursor=min(cursor, len(found) - 1) if found else None,
    )


def _freed_line(session):
    return f'Freed: {compact_size(session.freed)} / {compact_size(session.total_size)}'


def _cleaning(session, _cursor):
    return _view(
        'CLEANING...',
        _clean_lines(session),
        footer=(
            progress_line(session.progress),
            f'{_freed_line(session)}   Elapsed:{elapsed_text(session.elapsed)}',
        ),
        buttons=(Button('stop', 'Stop'),),
    )


def _done(session, _cursor):
    footer = [
        progress_line(session.progress),
        f'Freed: {compact_size(session.freed)}   '
        f'Free: {precise_size(session.free_before)}->{precise_size(session.free_after)}',
    ]

    if session.failed_count:
        noun = 'entry' if session.failed_count == 1 else 'entries'
        footer.append(f'Failed: {session.failed_count} {noun}')

    return _view('DONE', _clean_lines(session), footer, _menu_buttons(Button('scan', 'Scan again')))


def _stopped(session, _cursor):
    scanning = session.kind == SCANNING
    lines = [
        'Scan stopped by user' if scanning else 'Cleanup stopped by user',
        f'Completed: {session.completed} of {session.total} {"paths" if scanning else "items"}',
    ]

    if not scanning:
        lines.append(_freed_line(session))

    lines += ['', *(_scan_lines(session) if scanning else _clean_lines(session))]

    return _view('STOPPED', lines, buttons=_menu_buttons(Button('resume', 'Resume')))


RENDERERS = {
    START: _start,
    SCANNING: _scanning,
    RESULT: _result,
    CLEANING: _cleaning,
    DONE: _done,
    STOPPED: _stopped,
}


def render(session, cursor):
    return RENDERERS[session.phase](session, cursor)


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
