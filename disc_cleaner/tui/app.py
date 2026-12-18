"""The full screen view, drawn with Textual.

This is the only module that imports Textual. It asks `view.render` what to show
and tells the `Session` what the user did. It decides nothing about cleaning.
"""

from typing import ClassVar

from rich.text import Text
from textual.app import App
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, OptionList, Static

from disc_cleaner import __version__
from disc_cleaner.tui.format import INNER
from disc_cleaner.tui.state import CLEANING, RESULT, SCANNING, STOPPED
from disc_cleaner.tui.texts import HELP, MENU, about_lines
from disc_cleaner.tui.view import confirm_lines, render

BUSY = (SCANNING, CLEANING)
RULE = '─' * INNER
OWN_ACTIONS = {
    'scan',
    'clean',
    'stop',
    'resume',
    'cursor',
    'cursor_to',
    'select_row',
    'menu',
    'help',
    'about',
    'config',
    'exit',
}


def _caption(label):
    return Text(f'[ {label} ]')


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
            text.append(line, style='reverse' if index == cursor else '')
            text.append('\n' if index < len(lines) - 1 else '')

        self.update(text)

    def on_mouse_down(self, event):
        self.post_message(self.RowClicked(event.y))


class Window(ModalScreen):
    """A window. Textual keeps the app's keys out of it, so the focus keys live here too."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding('h', 'move_focus(-1)'),
        Binding('left', 'move_focus(-1)'),
        Binding('l', 'move_focus(1)'),
        Binding('right', 'move_focus(1)'),
    ]

    def action_move_focus(self, step):
        move_focus(self, step)


def move_focus(screen, step):
    move = screen.focus_next if step > 0 else screen.focus_previous
    move()


class InfoModal(Window):
    """A window with a title, some text and a Close button."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding('escape', 'close', 'Close')]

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
        self.dismiss(None)

    def action_close(self):
        self.dismiss(None)


class ConfirmModal(Window):
    BINDINGS: ClassVar[list[BindingType]] = [Binding('escape', 'cancel', 'Cancel')]

    def __init__(self, lines):
        super().__init__()
        self.lines = lines

    def compose(self):
        with Vertical(classes='window'):
            yield Static(Text('CONFIRM CLEANUP'), id='modal-title')
            yield Static(RULE, classes='rule')
            yield Static(Text('\n'.join(self.lines)), id='confirm-text')
            yield Static(RULE, classes='rule')
            with Horizontal(classes='actions'):
                yield _button('Yes, clean', 'yes')
                yield _button('Cancel', 'cancel')

    def on_button_pressed(self, event):
        event.stop()
        self.dismiss(event.button.id == 'yes')

    def action_cancel(self):
        self.dismiss(False)


class MenuModal(Window):
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding('escape', 'close', 'Close'),
        Binding('j', 'step(1)'),
        Binding('k', 'step(-1)'),
    ]

    def compose(self):
        with Vertical(classes='window'):
            yield Static(Text('MENU'), id='modal-title')
            yield Static(RULE, classes='rule')
            yield TapOptionList(*[Text(label) for _key, label in MENU], id='menu')

    def on_mount(self):
        self.query_one('#menu', OptionList).highlighted = 0

    def on_option_list_option_selected(self, event):
        self.dismiss(MENU[event.option_index][0])

    def action_step(self, delta):
        menu = self.query_one('#menu', OptionList)
        menu.action_cursor_down() if delta > 0 else menu.action_cursor_up()

    def action_close(self):
        self.dismiss(None)


class DiskCleanerApp(App):
    CSS_PATH = 'app.tcss'
    ENABLE_COMMAND_PALETTE = False
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding('s', 'scan'),
        Binding('c', 'clean'),
        Binding('m', 'menu'),
        Binding('q', 'exit'),
        Binding('f10', 'exit'),
        Binding('f1', 'help'),
        Binding('f2', 'about'),
        Binding('escape', 'stop'),
        Binding('r', 'resume'),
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
        Binding('question_mark', 'help'),
    ]

    def __init__(self, session, *, interval=0.02, version=__version__):
        super().__init__()
        self.session = session
        self.interval = interval
        self.version = version
        self.cursor = 0
        self.current = None

    def compose(self):
        with Vertical(id='frame'):
            with Horizontal(id='top'):
                yield Static(id='title')
                yield _button('Help', 'help')
                yield _button('About', 'about')

            yield Static(RULE, classes='rule')
            yield Body(id='body')
            yield Static(RULE, classes='rule', id='footer-rule')
            yield Static(id='footer')
            yield Static(RULE, classes='rule')

            with Horizontal(id='buttons'):
                for key in ('clean', 'scan', 'stop', 'resume', 'menu', 'exit'):
                    yield _button(key.capitalize(), key)

    def on_mount(self):
        self.refresh_view()
        self.set_interval(self.interval, self.tick)

    def refresh_view(self):
        found = len(self.session.found)
        self.cursor = max(0, min(self.cursor, found - 1))
        view = render(self.session, self.cursor)
        self.current = view
        self.query_one('#title', Static).update(Text(view.title))
        self.query_one('#body', Body).show(view.body, view.cursor)
        self.query_one('#footer', Static).update(Text('\n'.join(view.footer)))
        self.query_one('#footer', Static).display = bool(view.footer)
        self.query_one('#footer-rule').display = bool(view.footer)
        wanted = {button.key: button for button in view.buttons}

        for button in self.query('#buttons Button').results(Button):
            spec = wanted.get(button.id)
            button.display = spec is not None

            if spec:
                _fit_label(button, _caption(spec.label))
                button.disabled = not spec.enabled

    def tick(self):
        """Do one piece of the running work. A timer calls this."""
        if self.session.phase in BUSY:
            self.session.step()
            self.refresh_view()

    def check_action(self, action, parameters):  # noqa: ARG002 - Textual's signature
        if action not in OWN_ACTIONS:
            return True

        if len(self.screen_stack) > 1:
            return False

        phase = self.session.phase
        rules = {
            'scan': phase not in BUSY,
            'clean': phase == RESULT and self.session.can_clean,
            'stop': phase in BUSY,
            'resume': phase == STOPPED,
            'cursor': phase == RESULT,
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

    def action_help(self):
        self.push_screen(InfoModal('HELP', HELP))

    def action_about(self):
        self.push_screen(InfoModal('ABOUT', about_lines(self.version)))

    def action_config(self):
        lines = [
            self.session.source,
            f'{self.session.paths} paths loaded',
            '',
            'Edit this file by hand.',
        ]
        self.push_screen(InfoModal('CONFIG', lines))

    def action_exit(self):
        self.exit()
