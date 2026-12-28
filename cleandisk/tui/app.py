"""The full screen view, drawn with Textual.

This is the only module that imports Textual. It asks `view.render` what to show
and tells the `Session` what the user did. It decides nothing about cleaning.
"""

import asyncio
import contextlib
from typing import ClassVar

from rich.text import Text
from textual.app import App
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.content import Content
from textual.css.query import NoMatches
from textual.drivers.linux_driver import LinuxDriver
from textual.message import Message
from textual.messages import InBandWindowResize
from textual.screen import ModalScreen
from textual.widgets import Button, OptionList, Static

from cleandisk.tui.format import WIDTH
from cleandisk.tui.state import CLEANING, DONE, RESULT, SCANNING, STOPPED
from cleandisk.tui.texts import MENU
from cleandisk.tui.view import confirm_lines, exit_lines, render

BUSY = (SCANNING, CLEANING)
RULE = '─' * 400
WIDE_SCREEN = 80
WINDOW_WIDE = 60
RED = '#aa0000'
CURSOR = 'black on #00aaaa'
BUTTONS = ('clean', 'rescan', 'scan', 'stop', 'resume', 'exit')
FOCUS_ORDER = ('clean', 'resume', 'stop', 'scan', 'rescan', 'exit')
OWN_ACTIONS = {
    'scan',
    'rescan',
    'clean',
    'stop',
    'resume',
    'cursor',
    'cursor_to',
    'select_row',
    'menu',
    'config',
    'exit',
}


def _caption(label):
    """`[ Scan ]` with a red first letter: the key that presses it."""
    return Content.assemble('[ ', (label[0], RED), f'{label[1:]} ]')


def hotkey(label):
    return Text.assemble((label[0], RED), label[1:])


def frame_width(screen):
    """The whole width from 80 columns up, 40 on a phone."""
    return screen if screen >= WIDE_SCREEN else WIDTH


def window_width(screen):
    return WINDOW_WIDE if screen >= WIDE_SCREEN else WIDTH


class CellMouseDriver(LinuxDriver):  # pragma: no cover - needs a real terminal
    """Keep the mouse in cells.

    A terminal like Termius answers the in-band resize query with pixel sizes.
    Textual then reads every mouse position as pixels, but the terminal keeps
    sending cells, so a tap lands near the top left corner. Declining the
    in-band report keeps Textual on cells. The size still comes from SIGWINCH.
    """

    def process_message(self, message):
        if isinstance(message, InBandWindowResize):
            message = InBandWindowResize(supported=False, enabled=False)

        super().process_message(message)


class TapButton(Button):
    """A button that acts on the press. A tap on a phone may never send the release."""

    def on_mouse_down(self, event):
        event.stop()
        self.press()

    def on_click(self, event):
        event.stop()
        event.prevent_default()


class TapOptionList(OptionList):
    """A list that picks the item on the press, for the same reason."""

    def on_mouse_down(self, event):
        event.stop()
        option = event.style.meta.get('option')

        if option is not None:
            self.highlighted = option
            self.action_select()


def _button(label, button_id):
    button = TapButton(_caption(label), id=button_id, compact=True)
    _fit_label(button, button.label)

    return button


def _fit_label(button, caption):
    """Textual adds 2 columns around a label. The label is the whole button here."""
    button.label = caption
    button.styles.line_pad = 0
    button.styles.width = len(caption)


class Body(Static):
    """The list of rows. A click on a row is sent as a message."""

    class RowClicked(Message):
        def __init__(self, row):
            super().__init__()
            self.row = row

    def show(self, lines, cursor):
        text = Text()

        for index, line in enumerate(lines):
            text.append(line, style=CURSOR if index == cursor else '')
            text.append('\n' if index < len(lines) - 1 else '')

        self.update(text)

    def on_mouse_down(self, event):
        self.post_message(self.RowClicked(event.y))


class ListArea(VerticalScroll, can_focus=False):
    """Scrolls the rows. It takes no focus, so the keys stay with the app."""


class Window(ModalScreen):
    """A window. Textual keeps the app's keys out of it, so the focus keys live here too."""

    AUTO_FOCUS = '*'
    finished = False

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding('h', 'move_focus(-1)'),
        Binding('left', 'move_focus(-1)'),
        Binding('l', 'move_focus(1)'),
        Binding('right', 'move_focus(1)'),
    ]

    def action_move_focus(self, step):
        move_focus(self, step)

    def on_mount(self):
        self.fit_window(self.app.size.width)

    def on_resize(self, event):
        self.fit_window(event.size.width)

    def fit_window(self, screen):
        for window in self.query('.window'):
            window.styles.width = window_width(screen)

    def finish(self, result):
        """Close the window once. A tap can arrive as a press and then as a click."""
        if self.finished:
            return

        self.finished = True
        self.dismiss(result)


def move_focus(screen, step):
    move = screen.focus_next if step > 0 else screen.focus_previous
    move()


class InfoModal(Window):
    """A window with a title, some text and a Close button."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding('escape', 'close', 'Close'),
        Binding('c', 'close'),
    ]

    def __init__(self, title, lines):
        super().__init__()
        self.heading = title
        self.lines = lines

    def compose(self):
        with Vertical(classes='window'):
            yield Static(Text(self.heading), id='modal-title')
            yield Static(RULE, classes='rule')
            yield Static(Text('\n'.join(self.lines)), id='modal-text')
            yield Static(RULE, classes='rule')
            with Horizontal(classes='actions'):
                yield _button('Close', 'close')

    def on_button_pressed(self, event):
        event.stop()
        self.finish(None)

    def action_close(self):
        self.finish(None)


class ConfirmModal(Window):
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding('escape', 'cancel', 'Cancel'),
        Binding('c', 'cancel'),
        Binding('y', 'yes'),
    ]

    def __init__(self, lines, title='CONFIRM CLEANUP', yes='Yes, clean'):
        super().__init__()
        self.lines = lines
        self.heading = title
        self.yes = yes

    def compose(self):
        with Vertical(classes='window'):
            yield Static(Text(self.heading), id='modal-title')
            yield Static(RULE, classes='rule')
            yield Static(Text('\n'.join(self.lines)), id='confirm-text')
            yield Static(RULE, classes='rule')
            with Horizontal(classes='actions'):
                yield _button(self.yes, 'yes')
                yield _button('Cancel', 'cancel')

    def on_button_pressed(self, event):
        event.stop()
        self.finish(event.button.id == 'yes')

    def action_cancel(self):
        self.finish(False)

    def action_yes(self):
        self.finish(True)


class MenuModal(Window):
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding('escape', 'close', 'Close'),
        Binding('j', 'step(1)'),
        Binding('k', 'step(-1)'),
        *[Binding(label[0].lower(), f'pick({key!r})') for key, label in MENU],
    ]

    def compose(self):
        with Vertical(classes='window'):
            yield Static(Text('MENU'), id='modal-title')
            yield Static(RULE, classes='rule')
            yield TapOptionList(*[hotkey(label) for _key, label in MENU], id='menu')

    def on_mount(self):
        self.query_one('#menu', OptionList).highlighted = 0

    def on_option_list_option_selected(self, event):
        self.finish(MENU[event.option_index][0])

    def action_step(self, delta):
        menu = self.query_one('#menu', OptionList)
        menu.action_cursor_down() if delta > 0 else menu.action_cursor_up()

    def action_pick(self, key):
        self.finish(key)

    def action_close(self):
        self.finish(None)


class CleandiskApp(App):
    CSS_PATH = 'app.tcss'
    ENABLE_COMMAND_PALETTE = False
    AUTO_FOCUS = '#scan'
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding('s', 'scan'),
        Binding('s', 'stop'),
        Binding('c', 'clean'),
        Binding('m', 'menu'),
        Binding('q', 'exit'),
        Binding('e', 'exit'),
        Binding('f10', 'exit'),
        Binding('escape', 'stop'),
        Binding('r', 'resume'),
        Binding('r', 'rescan'),
        Binding('up', 'cursor(-1)'),
        Binding('down', 'cursor(1)'),
        Binding('space', 'select_row'),
        Binding('x', 'select_row'),
        Binding('j', 'cursor(1)'),
        Binding('k', 'cursor(-1)'),
        Binding('g', 'cursor_to(0)'),
        Binding('G', 'cursor_to(-1)'),
        Binding('h', 'move_focus(-1)'),
        Binding('left', 'move_focus(-1)'),
        Binding('l', 'move_focus(1)'),
        Binding('right', 'move_focus(1)'),
    ]

    def __init__(self, session, *, interval=0.02):
        super().__init__()
        self.session = session
        self.interval = interval
        self.cursor = 0
        self.current = None
        self._followed = (None, None)
        self._probing = False
        self._cleaning = False
        self.inner = WIDTH - 2

    def get_driver_class(self):  # pragma: no cover - a real terminal only
        driver = super().get_driver_class()

        return CellMouseDriver if driver is LinuxDriver else driver

    def compose(self):
        with Vertical(id='frame'):
            with Horizontal(id='top'):
                yield Static(id='title')

            yield Static(RULE, classes='rule')

            with ListArea(id='list'):
                yield Body(id='body')

            yield Static(RULE, classes='rule', id='footer-rule')
            yield Static(id='footer')
            yield Static(RULE, classes='rule')

            with Horizontal(id='buttons'):
                for key in BUTTONS:
                    yield _button(key.capitalize(), key)

    def on_mount(self):
        self.fit_frame(self.size.width)
        self.refresh_view()
        self.set_interval(self.interval, self.tick)

    def on_resize(self, event):
        self.fit_frame(event.size.width)
        self.refresh_view()

    def fit_frame(self, screen):
        width = frame_width(screen)
        self.query_one('#frame').styles.width = width
        self.inner = width - 2

    def refresh_view(self):
        found = len(self.session.found)
        self.cursor = max(0, min(self.cursor, found - 1))
        view = render(self.session, self.cursor, self.inner)
        self.current = view
        self.query_one('#title', Static).update(Text(view.title))
        self.query_one('#body', Body).show(view.body, view.cursor)
        self.query_one('#footer', Static).update(Text('\n'.join(view.footer)))
        wanted = {button.key: button for button in view.buttons}

        for button in self.query('#buttons Button').results(Button):
            spec = wanted.get(button.id)
            button.display = spec is not None

            if spec:
                _fit_label(button, _caption(spec.label))
                button.disabled = not spec.enabled

        self._focus_primary()
        self.call_after_refresh(self._follow)

    def _follow(self):
        """Scroll to the line in use. Only when it moves, so the mouse wheel is not undone."""
        view = self.current

        if view is None:  # pragma: no cover - a view is drawn before this runs
            return

        phase = self.session.phase
        old_phase, old_line = self._followed

        if (phase, view.follow) == (old_phase, old_line):
            return

        self._followed = (phase, view.follow)

        with contextlib.suppress(NoMatches):
            area = self.query_one('#list', ListArea)

            if view.follow is None:
                if phase not in (old_phase, DONE):
                    area.scroll_to(y=0, animate=False, immediate=True)

                return

            height = area.size.height
            top = round(area.scroll_y)
            line = view.follow
            last = line

            if phase == RESULT and line == len(self.session.found) - 1:
                last = min(len(view.body) - 1, line + height - 1)

            if line < top:
                area.scroll_to(y=line, animate=False, immediate=True)
            elif last >= top + height:
                area.scroll_to(y=last - height + 1, animate=False, immediate=True)

    def _focus_primary(self):
        """Keep a button focused: the one to press next. The user's own choice stays."""
        focused = self.focused

        if len(self.screen_stack) > 1 or (focused and focused.display and not focused.disabled):
            return

        buttons = (self.query_one(f'#buttons #{key}', Button) for key in FOCUS_ORDER)
        next(button for button in buttons if button.display and not button.disabled).focus()

    def tick(self):
        """Do one piece of the running work. A timer calls this."""
        phase = self.session.phase

        if phase == SCANNING:
            self._start_probe()
        elif phase == CLEANING:
            self._start_clean()

        if phase in BUSY:
            self.refresh_view()

    def _start_probe(self):
        """Scan the next path in a thread, so the screen and the Stop button stay alive."""
        if not self._probing:
            self._probing = True
            self.run_worker(self._probe())

    async def _probe(self):
        try:
            target, result = await asyncio.to_thread(self.session.probe)
            self.session.accept(target, result)
        finally:
            self._probing = False

        with contextlib.suppress(NoMatches, StopIteration):
            self.refresh_view()

    def _start_clean(self):
        """Remove the next entry in a thread, so the screen and the Stop button stay alive.

        A top-level cache entry can itself be a big directory tree; removing it
        can take a while. Without a thread, one slow entry would freeze the
        whole screen for as long as it takes, and the Stop button with it.
        """
        if not self._cleaning:
            self._cleaning = True
            self.run_worker(self._clean())

    async def _clean(self):
        try:
            entry, gone = await asyncio.to_thread(self.session.clean_probe)
            self.session.clean_accept(entry, gone)
        finally:
            self._cleaning = False

        self.refresh_view()

    def check_action(self, action, parameters):  # noqa: ARG002 - Textual's signature
        if action not in OWN_ACTIONS:
            return True

        if len(self.screen_stack) > 1:
            return False

        phase = self.session.phase
        rules = {
            'scan': phase not in BUSY,
            'rescan': phase == RESULT,
            'clean': phase == RESULT and self.session.can_clean,
            'stop': phase in BUSY,
            'resume': phase == STOPPED,
            'cursor': phase in (RESULT, DONE, STOPPED),
            'cursor_to': phase == RESULT,
            'select_row': phase == RESULT,
        }

        return rules.get(action, True)

    async def on_button_pressed(self, event):
        await self.run_action(event.button.id)

    def on_body_row_clicked(self, message):
        row = message.row

        if self.session.phase != RESULT or row >= len(self.session.found):
            return

        self.cursor = row
        self.session.toggle(row)
        self.refresh_view()

    def action_cursor(self, delta):
        """Move the cursor. A list without one scrolls instead."""
        if self.session.phase != RESULT:
            self.query_one('#list', ListArea).scroll_relative(y=delta, animate=False)

            return

        self.cursor += delta
        self.refresh_view()

    def action_cursor_to(self, index):
        self.cursor = index if index >= 0 else len(self.session.found) + index
        self.refresh_view()

    def action_move_focus(self, step):
        move_focus(self.screen, step)

    def action_select_row(self):
        self.session.toggle(self.cursor)
        self.refresh_view()

    def action_scan(self):
        self.cursor = 0
        self.session.start_scan()
        self.refresh_view()

    def action_stop(self):
        self.session.stop()
        self.refresh_view()

    def action_resume(self):
        self.session.resume()
        self.refresh_view()

    def action_clean(self):
        self.push_screen(ConfirmModal(confirm_lines(self.session)), self._confirmed)

    def _confirmed(self, yes):
        if yes:
            self.session.begin_clean()
            self.refresh_view()

    def action_menu(self):
        self.push_screen(MenuModal(), self._chosen)

    async def _chosen(self, key):
        if key:
            await self.run_action(key)

    def action_config(self):
        lines = [
            self.session.source,
            f'{self.session.paths} tools loaded',
            '',
            'Edit this file by hand.',
        ]
        self.push_screen(InfoModal('CONFIG', lines))

    def action_rescan(self):
        self.action_scan()

    def action_exit(self):
        self.push_screen(ConfirmModal(exit_lines(self.session), 'EXIT', 'Yes, exit'), self._left)

    def _left(self, yes):
        if yes:
            self.exit()
