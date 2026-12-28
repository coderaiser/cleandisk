import asyncio
import functools
import stat
import tempfile
import threading
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tapify import test as _tapify_test
from textual import _wait
from textual.content import Span
from textual.widgets import Button, Static

from cleandisk.core.config import Config, Target
from cleandisk.system import System
from cleandisk.tui.app import CleandiskApp
from cleandisk.tui.state import DONE, RESULT, SCANNING, START, STOPPED, Session

SIZE = (40, 24)

_wait.SLEEP_GRANULARITY = 0.002


def _content_size(path, _links):
    """The size of the content, the same on every file system. Directories weigh nothing."""
    try:
        info = Path(path).lstat()
    except OSError:
        return None

    return 0 if stat.S_ISDIR(info.st_mode) else info.st_size


def test(name):
    """A test on content sizes: the disk blocks differ between file systems, the text does not."""
    register = _tapify_test(name)

    def decorate(function):
        @functools.wraps(function)
        def run(t):
            with mock.patch('cleandisk.core.sizes._blocks', _content_size):
                return function(t)

        return register(run)

    return decorate


def _free(_path):
    return 5 * 1024**3


def _session(root, *, dry=False):
    for name, size in {'a/x': 10, 'a/y': 5, 'b/n1': 20}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(b'x' * size)

    config = Config(
        targets=(
            Target(id='a', title='Bun cache', paths=('$ROOT/a',)),
            Target(id='b', title='Old Node', paths=('$ROOT/b',)),
            Target(id='c', title='Gone', paths=('$ROOT/c',)),
            Target(id='e', title='Root', paths=('/',)),
        ),
    )
    system = System(env={'ROOT': str(root)}, home=root / 'h', variables={}, free=_free)

    return Session(config, 'my/cleandisk.toml', system, dry=dry)


def drive(scenario, *, dry=False, interval=60, size=SIZE):
    """Run `scenario(app, pilot, root)` against a real Textual app in a 40x24 terminal."""
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        app = CleandiskApp(_session(root, dry=dry), interval=interval)

        async def go():
            async with app.run_test(size=size) as pilot:
                return await scenario(app, pilot, root)

        return asyncio.run(go())


async def until(app, pilot, check, tries=400):
    """Wait for `check`. Tick by hand too, so a long timer interval does not matter."""
    for _ in range(tries):
        if check():
            return True

        app.tick()
        await pilot.pause(0.005)

    return False


def _scanned_count(app, count):
    return len(app.session.scans) >= count


def text(app, selector):
    return str(app.screen.query_one(selector, Static).content)


def body(app):
    return text(app, '#body').split('\n')


def shown(app):
    return [button.id for button in app.query('#buttons Button') if button.display]


def phase(app):
    return app.session.phase


async def scanned(app, pilot):
    await pilot.press('s')
    await until(app, pilot, lambda: phase(app) == RESULT)
    await pilot.pause()


async def cleaned(app, pilot):
    await scanned(app, pilot)
    await pilot.press('c')
    await pilot.pause()
    await pilot.click('#yes')
    await until(app, pilot, lambda: phase(app) == DONE)
    await pilot.pause()


class Exits:
    def __init__(self, app):
        self.calls = []
        app.exit = self.record

    def record(self, *args, **kwargs):
        self.calls.append((args, kwargs))


@test('app: the start screen is a 40 column frame with a title, top and bottom buttons')
def _(t):
    async def scenario(app, pilot, root):
        top = [button.id for button in app.query('#top Button')]
        frame = (app.query_one('#frame').outer_size.width, app.query_one('#body').size.width)

        return (text(app, '#title'), shown(app), top, frame)

    expected = (
        'CLEANDISK',
        ['scan', 'exit'],
        [],
        (40, 38),
    )
    result = drive(scenario)
    t.deep_equal(result, expected)
    t.end()


@test('app: a dry run says so on the start screen')
def _(t):
    async def scenario(app, pilot, root):
        return any('Dry run' in line for line in body(app))

    t.ok(drive(scenario, dry=True))
    t.end()


@test('app: idle ticks change nothing')
def _(t):
    async def scenario(app, pilot, root):
        app.tick()

        return phase(app)

    result = drive(scenario, interval=60)

    t.equal(result, START)
    t.end()


@test('app: S scans every path and shows the result')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)

        return (
            text(app, '#title'),
            body(app)[0].startswith('[X] Bun cache'),
            text(app, '#footer'),
            shown(app),
        )

    expected = ('SCAN RESULT', True, 'Sel: 2   Will free: 35B', ['clean', 'rescan', 'exit'])
    result = drive(scenario)
    t.deep_equal(result, expected)
    t.end()


@test('app: the Scan button scans')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.click('#scan')
        await until(app, pilot, lambda: phase(app) == RESULT)

        return phase(app)

    result = drive(scenario)

    t.equal(result, RESULT)
    t.end()


@test('app: while it scans the buttons are Stop only and Scan cannot start again')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        app.tick()

        return (shown(app), app.check_action('scan', ()), text(app, '#title'))

    result = drive(scenario, interval=60)
    expected = (['stop'], False, 'SCANNING...')

    t.deep_equal(result, expected)
    t.end()


@test('app: Escape stops a scan and Resume goes on')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        app.tick()
        await pilot.press('escape')
        stopped = (phase(app), text(app, '#title'), shown(app))
        await pilot.press('r')
        resumed = phase(app)

        return stopped, resumed

    result = drive(scenario, interval=60)
    expected = ((STOPPED, 'STOPPED', ['resume', 'exit']), SCANNING)

    t.deep_equal(result, expected)
    t.end()


@test('app: the Stop and Resume buttons work')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        await pilot.pause()
        await pilot.click('#stop')
        await pilot.pause()
        stopped = phase(app)
        await pilot.click('#resume')
        await pilot.pause()

        return stopped, phase(app)

    result = drive(scenario, interval=60)
    expected = (STOPPED, SCANNING)

    t.deep_equal(result, expected)
    t.end()


@test('app: Escape does nothing when no work runs')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('escape')

        return phase(app)

    result = drive(scenario)

    t.equal(result, START)
    t.end()


@test('app: a click on a row selects or clears it')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.click('#body', offset=(3, 0))

        return (
            app.session.selected_count,
            body(app)[0].startswith('[ ] Bun cache'),
            text(app, '#footer'),
        )

    result = drive(scenario)
    expected = (1, True, 'Sel: 1   Will free: 20B')

    t.deep_equal(result, expected)
    t.end()


@test('app: a click below the list changes nothing')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.click('#body', offset=(3, 6))

        return app.session.selected_count

    result = drive(scenario)

    t.equal(result, 2)
    t.end()


@test('app: a click on the start screen changes nothing')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.click('#body', offset=(3, 0))

        return phase(app)

    result = drive(scenario)

    t.equal(result, START)
    t.end()


@test('app: arrow keys move the cursor and Space selects, the cursor stays in the list')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('up', 'down', 'down', 'down')
        edge = app.cursor
        await pilot.press('space')

        return edge, app.session.selected_count, app.current.cursor

    result = drive(scenario)
    expected = (1, 1, 1)

    t.deep_equal(result, expected)
    t.end()


@test('app: Space and arrows do nothing before a scan')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('down', 'space')

        return (app.cursor, app.session.selected_count)

    result = drive(scenario)
    expected = (0, 0)

    t.deep_equal(result, expected)
    t.end()


@test('app: C asks to confirm, Cancel keeps every file')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        asked = (len(app.screen_stack), text(app, '#confirm-text'))
        await pilot.click('#cancel')
        await pilot.pause()

        return asked, len(app.screen_stack), phase(app), (root / 'a/x').exists()

    expected = (
        (2, 'Remove 2 selected items?\nThis will free about 35B.\n\nThis cannot be undone.'),
        1,
        RESULT,
        True,
    )
    result = drive(scenario)
    t.deep_equal(result, expected)
    t.end()


@test('app: Escape cancels the confirm window')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.press('escape')
        await pilot.pause()

        return len(app.screen_stack), phase(app)

    result = drive(scenario)
    expected = (1, RESULT)

    t.deep_equal(result, expected)
    t.end()


@test('app: Yes, clean removes the selected items and shows Done')
def _(t):
    async def scenario(app, pilot, root):
        await cleaned(app, pilot)

        return (
            text(app, '#title'),
            body(app)[0].startswith('[v] Bun cache'),
            text(app, '#footer').split('\n')[1].startswith('Freed: 35B'),
            shown(app),
            (root / 'a/x').exists(),
            next(button.label.plain for button in app.query('#buttons Button') if button.display),
        )

    expected = ('DONE', True, True, ['scan', 'exit'], False, '[ Scan again ]')
    result = drive(scenario)
    t.deep_equal(result, expected)
    t.end()


@test('app: a dry run removes nothing')
def _(t):
    async def scenario(app, pilot, root):
        await cleaned(app, pilot)

        return (phase(app), (root / 'a/x').exists())

    result = drive(scenario, dry=True)
    expected = (DONE, True)

    t.deep_equal(result, expected)
    t.end()


@test('app: the confirm window of a dry run says nothing is deleted')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()

        return text(app, '#confirm-text').endswith('Dry run: nothing is deleted.')

    t.ok(drive(scenario, dry=True))
    t.end()


@test('app: C is ignored when nothing is selected and Clean is disabled')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('down', 'space', 'up', 'space')
        await pilot.press('c')
        await pilot.pause()

        return (len(app.screen_stack), app.query_one('#clean', Button).disabled)

    result = drive(scenario)
    expected = (1, True)

    t.deep_equal(result, expected)
    t.end()


@test('app: Escape stops a clean, Resume finishes it')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.click('#yes')
        await pilot.pause()
        app.tick()
        await pilot.press('escape')
        stopped = (
            phase(app),
            text(app, '#title'),
            body(app)[0].rstrip().startswith('Cleanup stopped by user'),
        )
        await pilot.press('r')
        await until(app, pilot, lambda: phase(app) == DONE)

        return stopped, phase(app), (root / 'b/n1').exists()

    result = drive(scenario, interval=60)
    expected = ((STOPPED, 'STOPPED', True), DONE, False)

    t.deep_equal(result, expected)
    t.end()


@test('app: Scan again starts over from the Done screen')
def _(t):
    async def scenario(app, pilot, root):
        await cleaned(app, pilot)
        await pilot.press('s')

        return phase(app)

    result = drive(scenario, interval=60)

    t.equal(result, SCANNING)
    t.end()


@test('app: a modal window blocks the keys of the screen below')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        await pilot.press('m')
        await pilot.pause()
        await pilot.press('q')
        await pilot.pause()

        return len(exits.calls), phase(app)

    result = drive(scenario)
    expected = (0, START)

    t.deep_equal(result, expected)
    t.end()


@test('app: Menu lists Scan, Config, Exit')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        options = [
            str(app.screen.query_one('#menu').get_option_at_index(i).prompt) for i in range(3)
        ]

        return options, text(app, '#modal-title')

    result = drive(scenario)
    expected = (['Scan', 'Config', 'Exit'], 'MENU')

    t.deep_equal(result, expected)
    t.end()


@test('app: Escape closes the menu')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        await pilot.press('escape')
        await pilot.pause()

        return len(app.screen_stack)

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: Menu, Scan starts a scan')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        await pilot.press('enter')
        await pilot.pause()

        return phase(app), len(app.screen_stack)

    result = drive(scenario, interval=60)
    expected = (SCANNING, 1)

    t.deep_equal(result, expected)
    t.end()


@test('app: Menu, Config shows the config file and the number of tools')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m', 'down', 'enter')
        await pilot.pause()
        await pilot.pause()

        return (
            text(app, '#modal-title'),
            'my/cleandisk.toml' in text(app, '#modal-text'),
            '4 tools' in text(app, '#modal-text'),
        )

    result = drive(scenario)
    expected = ('CONFIG', True, True)

    t.deep_equal(result, expected)
    t.end()


@test('app: Menu, Exit leaves the program')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        await pilot.press('m', 'down', 'down', 'enter')
        await pilot.pause()
        await pilot.press('y')
        await pilot.pause()

        return len(exits.calls)

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: Q and the Exit button leave the program')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        await pilot.press('q', 'y')
        await pilot.click('#exit')
        await pilot.press('y')

        return len(exits.calls)

    result = drive(scenario)

    t.equal(result, 2)
    t.end()


@test("app: Textual's own actions are left alone")
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()

        return app.check_action('quit', ())

    t.ok(drive(scenario))
    t.end()


@test('app: check_action refuses the screen actions while a window is open')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()

        return app.check_action('scan', ())

    t.not_ok(drive(scenario))
    t.end()


@test('app: the result screen fits 40 columns: three buttons, no scrollbar')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        buttons = [button for button in app.query('#buttons Button') if button.display]
        edge = app.query_one('#buttons').region.right

        return (
            len(buttons),
            max(button.region.right for button in buttons) <= edge,
            app.screen.show_vertical_scrollbar,
        )

    result = drive(scenario)
    expected = (3, True, False)

    t.deep_equal(result, expected)
    t.end()


@test('app: a clean row is not cut at the right edge')
def _(t):
    async def scenario(app, pilot, root):
        await cleaned(app, pilot)
        line = str(app.screen.query_one('#body', Static).content).split('\n')[0]

        return (line.endswith('15B done'), app.query_one('#body').size.width)

    result = drive(scenario)
    expected = (True, 38)

    t.deep_equal(result, expected)
    t.end()


def focus(app):
    return app.focused.id


@test('app: Tab moves the focus to the next button')
def _(t):
    async def scenario(app, pilot, root):
        first = focus(app)
        await pilot.press('tab')

        return (first, focus(app))

    result = drive(scenario)
    expected = ('scan', 'exit')

    t.deep_equal(result, expected)
    t.end()


@test('app: Shift+Tab goes back to the previous button')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('shift+tab')

        return focus(app)

    result = drive(scenario)
    expected = 'exit'

    t.equal(result, expected)
    t.end()


@test('app: Tab skips buttons that are hidden or disabled')
def _(t):
    async def scenario(app, pilot, root):
        order = []

        for _ in range(5):
            await pilot.press('tab')
            order.append(focus(app))

        return order

    result = drive(scenario)
    expected = ['exit', 'scan', 'exit', 'scan', 'exit']

    t.deep_equal(result, expected)
    t.end()


@test('app: Tab on the result screen goes on from Clean')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        order = [focus(app)]

        for _ in range(3):
            await pilot.press('tab')
            order.append(focus(app))

        return order

    result = drive(scenario)
    expected = ['clean', 'rescan', 'exit', 'clean']

    t.deep_equal(result, expected)
    t.end()


@test('app: Enter presses the focused button: Scan')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('enter')

        return phase(app)

    result = drive(scenario, interval=60)

    t.equal(result, SCANNING)
    t.end()


@test('app: Tab and Enter work in the Confirm window: Cancel keeps the files')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.press('tab', 'enter')
        await pilot.pause()

        return (phase(app), len(app.screen_stack), (root / 'a' / 'x').exists())

    result = drive(scenario)
    expected = (RESULT, 1, True)

    t.deep_equal(result, expected)
    t.end()


@test('app: Enter on the default Confirm button cleans')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.press('enter')
        await until(app, pilot, lambda: phase(app) == DONE)

        return (root / 'a' / 'x').exists()

    t.not_ok(drive(scenario))
    t.end()


@test('app: j and k move the cursor down and up')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('j')
        down = app.cursor
        await pilot.press('k')

        return (down, app.cursor)

    result = drive(scenario)
    expected = (1, 0)

    t.deep_equal(result, expected)
    t.end()


@test('app: k at the top and j at the bottom stay on the list')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('k')
        top = app.cursor
        await pilot.press('j', 'j', 'j')

        return (top, app.cursor)

    result = drive(scenario)
    expected = (0, 1)

    t.deep_equal(result, expected)
    t.end()


@test('app: G goes to the last row and g to the first')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('G')
        last = app.cursor
        await pilot.press('g')

        return (last, app.cursor)

    result = drive(scenario)
    expected = (1, 0)

    t.deep_equal(result, expected)
    t.end()


@test('app: x selects and clears the row, as Space does')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('x')
        cleared = app.session.selected_count
        await pilot.press('x')

        return (cleared, app.session.selected_count)

    result = drive(scenario)
    expected = (1, 2)

    t.deep_equal(result, expected)
    t.end()


@test('app: l and h move the focus between buttons')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('l')
        right = focus(app)
        await pilot.press('h')
        left = focus(app)
        await pilot.press('h')

        return (right, left, focus(app))

    result = drive(scenario)
    expected = ('exit', 'scan', 'exit')

    t.deep_equal(result, expected)
    t.end()


@test('app: the vim keys do nothing before a scan')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('j', 'k', 'g', 'G', 'x')

        return (app.cursor, phase(app), len(app.screen_stack))

    result = drive(scenario)
    expected = (0, START, 1)

    t.deep_equal(result, expected)
    t.end()


@test('app: the vim cursor keys do not move the list under a window')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('m')
        await pilot.pause()
        await pilot.press('j', 'G', 'x')

        return (app.cursor, app.session.selected_count)

    result = drive(scenario)
    expected = (0, 2)

    t.deep_equal(result, expected)
    t.end()


@test('app: h and l move the focus inside a window')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.press('l')
        right = focus(app)
        await pilot.press('h')

        return (right, focus(app))

    result = drive(scenario)
    expected = ('cancel', 'yes')

    t.deep_equal(result, expected)
    t.end()


@test('app: j, k and Enter work in the Menu')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        await pilot.press('j', 'j', 'k', 'enter')
        await pilot.pause()
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)
    expected = 'CONFIG'

    t.equal(result, expected)
    t.end()


@test('app: the Menu wraps: k then j is back on Scan')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        await pilot.press('k', 'j', 'enter')
        await pilot.pause()
        await pilot.pause()

        return (len(app.screen_stack), phase(app))

    result = drive(scenario, interval=60)
    expected = (1, SCANNING)

    t.deep_equal(result, expected)
    t.end()


@test('app: a tap on Close closes a window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m', 'down', 'enter')
        await pilot.pause()
        await pilot.click('#close')
        await pilot.pause()

        return len(app.screen_stack)

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: a tap on Cancel keeps the files')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.click('#cancel')
        await pilot.pause()

        return (phase(app), (root / 'a' / 'x').exists())

    result = drive(scenario)
    expected = (RESULT, True)

    t.deep_equal(result, expected)
    t.end()


@test('app: a tap on a Menu item runs it')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        await pilot.click('#menu', offset=(2, 1))
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)
    expected = 'CONFIG'

    t.equal(result, expected)
    t.end()


@test('app: Right and Left move the focus between buttons')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('right')
        right = focus(app)
        await pilot.press('left')
        left = focus(app)
        await pilot.press('left')

        return (right, left, focus(app))

    result = drive(scenario)
    expected = ('exit', 'scan', 'exit')

    t.deep_equal(result, expected)
    t.end()


@test('app: Down and Up move the cursor on the result screen')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('down')
        down = app.cursor
        await pilot.press('up')

        return (down, app.cursor)

    result = drive(scenario)
    expected = (1, 0)

    t.deep_equal(result, expected)
    t.end()


@test('app: Right and Left move the focus inside a window')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.press('right')
        right = focus(app)
        await pilot.press('left')

        return (right, focus(app))

    result = drive(scenario)
    expected = ('cancel', 'yes')

    t.deep_equal(result, expected)
    t.end()


@test('app: Down, Up and Enter work in the Menu')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        await pilot.press('down', 'down', 'up', 'enter')
        await pilot.pause()
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)
    expected = 'CONFIG'

    t.equal(result, expected)
    t.end()


@test('app: a press on Scan, without a release, starts the scan')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.mouse_down('#scan')

        return phase(app)

    result = drive(scenario, interval=60)

    t.equal(result, SCANNING)
    t.end()


@test('app: a press on Close, without a release, closes the window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m', 'down', 'enter')
        await pilot.pause()
        await pilot.mouse_down('#close')
        await pilot.pause()

        return len(app.screen_stack)

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: a press on a row, without a release, selects it')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.mouse_down('#body', offset=(3, 0))

        return app.session.selected_count

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: a press on a Menu item, without a release, runs it')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        await pilot.mouse_down('#menu', offset=(2, 1))
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)
    expected = 'CONFIG'

    t.equal(result, expected)
    t.end()


@test('app: a full click on a row still toggles it once')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.click('#body', offset=(3, 0))

        return app.session.selected_count

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: a full click on Scan presses it once')
def _(t):
    async def scenario(app, pilot, root):
        presses = []
        app.session.start_scan = lambda: presses.append(1)
        await pilot.click('#scan')

        return presses

    result = drive(scenario, interval=60)
    expected = [1]

    t.deep_equal(result, expected)
    t.end()


@test('app: a press that slides off the button before the release still works')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.mouse_down('#scan')
        await pilot.mouse_up('#exit')

        return phase(app)

    result = drive(scenario, interval=60)

    t.equal(result, SCANNING)
    t.end()


@test('app: a press beside the Menu items does nothing')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        await pilot.mouse_down('#menu', offset=(0, 1))
        await pilot.pause()

        return (len(app.screen_stack), phase(app))

    result = drive(scenario)
    expected = (2, START)

    t.deep_equal(result, expected)
    t.end()


@test('app: Scan is focused when the program starts')
def _(t):
    async def scenario(app, pilot, root):
        return focus(app)

    result = drive(scenario)
    expected = 'scan'

    t.equal(result, expected)
    t.end()


@test('app: Stop is focused while a scan runs')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        await pilot.pause()

        return focus(app)

    result = drive(scenario, interval=60)
    expected = 'stop'

    t.equal(result, expected)
    t.end()


@test('app: Clean is focused when the scan is ready')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)

        return focus(app)

    result = drive(scenario)
    expected = 'clean'

    t.equal(result, expected)
    t.end()


@test('app: Resume is focused when the work is stopped')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        await pilot.press('escape')
        await pilot.pause()

        return focus(app)

    result = drive(scenario, interval=60)
    expected = 'resume'

    t.equal(result, expected)
    t.end()


@test('app: Scan is focused again when the work is done')
def _(t):
    async def scenario(app, pilot, root):
        await cleaned(app, pilot)
        await until(app, pilot, lambda: phase(app) == DONE)
        await pilot.pause()

        return focus(app)

    result = drive(scenario)
    expected = 'scan'

    t.equal(result, expected)
    t.end()


@test('app: the Menu button is gone, the M key still opens the Menu')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()

        return (len(app.query('#buttons #menu')), len(app.screen_stack))

    result = drive(scenario)
    expected = (0, 2)

    t.deep_equal(result, expected)
    t.end()


@test('app: a second pick in the Menu is ignored: no crash')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        menu = app.screen
        pick = SimpleNamespace(option_index=0)
        menu.on_option_list_option_selected(pick)
        menu.on_option_list_option_selected(pick)
        await pilot.pause()

        return (len(app.screen_stack), phase(app))

    result = drive(scenario, interval=60)
    expected = (1, SCANNING)

    t.deep_equal(result, expected)
    t.end()


@test('app: Escape closes the Config window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m', 'down', 'enter')
        await pilot.pause()
        await pilot.press('escape')
        await pilot.pause()

        return len(app.screen_stack)

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: a tick while a path is being scanned does not start a second scan')
def _(t):
    async def scenario(app, pilot, root):
        calls = []
        probe = app.session.probe

        def counting():
            calls.append(1)

            return probe()

        app.session.probe = counting
        await pilot.press('s')
        app.tick()
        app.tick()

        for _ in range(400):
            if app.session.scans:
                break

            await pilot.pause(0.005)

        return len(calls), len(app.session.scans)

    result = drive(scenario)
    expected = (1, 1)

    t.deep_equal(result, expected)
    t.end()


@test('app: Stop works while a slow path is being scanned, and its late result is dropped')
def _(t):
    async def scenario(app, pilot, root):
        gate = threading.Event()
        probe = app.session.probe

        def slow():
            gate.wait(5)

            return probe()

        app.session.probe = slow
        await pilot.press('s')
        app.tick()
        await pilot.press('escape')
        stopped = phase(app)
        gate.set()

        for _ in range(400):
            if not app._probing:
                break

            await pilot.pause(0.005)

        return stopped, phase(app), len(app.session.scans)

    result = drive(scenario)
    expected = (STOPPED, STOPPED, 0)

    t.deep_equal(result, expected)
    t.end()


@test('app: a tick while an entry is being removed does not start removing a second one')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.click('#yes')
        await pilot.pause()
        calls = []
        clean_probe = app.session.clean_probe

        def counting():
            calls.append(1)

            return clean_probe()

        app.session.clean_probe = counting
        app.tick()
        app.tick()

        for _ in range(400):
            if app.session.position:
                break

            await pilot.pause(0.005)

        return len(calls), app.session.position

    result = drive(scenario)
    expected = (1, 1)

    t.deep_equal(result, expected)
    t.end()


@test('app: Stop works while a slow entry is being removed, and its late result is dropped')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.click('#yes')
        await pilot.pause()

        gate = threading.Event()
        clean_probe = app.session.clean_probe

        def slow():
            gate.wait(5)

            return clean_probe()

        app.session.clean_probe = slow
        app.tick()
        await pilot.press('escape')
        stopped = phase(app)
        gate.set()

        for _ in range(400):
            if not app._cleaning:
                break

            await pilot.pause(0.005)

        return stopped, phase(app), app.session.position, app.session.freed

    result = drive(scenario)
    expected = (STOPPED, STOPPED, 0, 0)

    t.deep_equal(result, expected)
    t.end()


@test('app: a clean removes one entry after another, without blocking Stop')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.pause()
        await pilot.click('#yes')
        sizes = []

        for done in range(1, 3):
            await until(app, pilot, lambda done=done: app.session.position >= done)
            sizes.append(app.session.freed)

        return sizes

    result = drive(scenario)
    expected = [10, 15]

    t.deep_equal(result, expected)
    t.end()


@test('app: the scan shows a loader, then one path after another')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        first = body(app)[0].startswith('[') and body(app)[0].endswith('checking...')
        shows = []

        for done in range(1, 4):
            await until(app, pilot, partial(_scanned_count, app, done))
            shows.append(len([line for line in body(app) if line.strip()]))

        return first, shows

    result = drive(scenario)
    expected = (True, [2, 3, 4])

    t.deep_equal(result, expected)
    t.end()


WIDE_SIZE = (100, 30)
RED = '#aa0000'


@test('app: E and the Exit button leave the program')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        await pilot.press('e', 'y')

        return len(exits.calls)

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: the first letter of every button is red, as in the Midnight Commander menu')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        buttons = [button for button in app.query('#buttons Button') if button.display]

        return [(button.label.plain[2], button.label.spans) for button in buttons]

    expected = [
        ('C', [Span(2, 3, RED)]),
        ('R', [Span(2, 3, RED)]),
        ('E', [Span(2, 3, RED)]),
    ]
    result = drive(scenario)
    t.deep_equal(result, expected)
    t.end()


@test('app: Scan again keeps a red first letter')
def _(t):
    async def scenario(app, pilot, root):
        await cleaned(app, pilot)

        return app.query_one('#scan').label.spans

    result = drive(scenario)
    expected = [Span(2, 3, RED)]

    t.deep_equal(result, expected)
    t.end()


@test('app: S stops a running scan, so the red S of Stop is a real key')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        await pilot.press('s')

        return phase(app)

    result = drive(scenario)

    t.equal(result, STOPPED)
    t.end()


@test('app: R resumes a stopped scan')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s', 's', 'r')

        return phase(app)

    result = drive(scenario)

    t.equal(result, SCANNING)
    t.end()


@test('app: C and Y in the Confirm window, C cancels and Y cleans')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('c')
        await pilot.press('c')
        cancelled = (phase(app), len(app.screen_stack))
        await pilot.press('c')
        await pilot.press('y')
        await until(app, pilot, lambda: phase(app) == DONE)

        return cancelled, phase(app)

    result = drive(scenario)
    expected = ((RESULT, 1), DONE)

    t.deep_equal(result, expected)
    t.end()


@test('app: C closes the Config window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m', 'down', 'enter')
        await pilot.pause()
        await pilot.press('c')
        await pilot.pause()

        return len(app.screen_stack)

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: S, C and E pick an item in the Menu, the first letter of each')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        await pilot.press('m', 'c')
        await pilot.pause()
        await pilot.pause()
        config = text(app, '#modal-title')
        await pilot.press('escape')
        await pilot.press('m', 'e')
        await pilot.pause()
        await pilot.press('y')
        await pilot.pause()
        await pilot.press('m', 's')
        await pilot.pause()
        await pilot.pause()

        return config, len(exits.calls), phase(app)

    result = drive(scenario)
    expected = ('CONFIG', 1, SCANNING)

    t.deep_equal(result, expected)
    t.end()


@test('app: the Menu shows the first letter of each item in red')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        menu = app.screen.query_one('#menu')

        return [menu.get_option_at_index(i).prompt.spans[0].style for i in range(3)]

    result = drive(scenario)
    expected = [RED, RED, RED]

    t.deep_equal(result, expected)
    t.end()


def _bar_and_path(app):
    """The footer without the spinner frame and the time: they follow the real clock."""
    bar, checking, _seen = text(app, '#footer').split('\n')

    return [bar, checking[2:]]


@test('app: a scan shows the bar at once and moves it by a share of the paths')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        first = _bar_and_path(app)
        await until(app, pilot, lambda: len(app.session.scans) >= 1)
        second = _bar_and_path(app)

        return first, second

    result = drive(scenario)
    expected = (
        ['░' * 24 + '   0%', 'Checking 1 of 4: Bun cache'],
        ['█' * 6 + '░' * 18 + '  25%', 'Checking 2 of 4: Old Node'],
    )
    t.deep_equal(result, expected)
    t.end()


@test('app: the spinner turns and the bar moves while one slow path is being scanned')
def _(t):
    async def scenario(app, pilot, root):
        gate = threading.Event()
        probe = app.session.probe

        def slow():
            app.session.live(0.5, 1024, 7)
            gate.wait(5)

            return probe()

        app.session.probe = slow
        await pilot.press('s')
        frames = set()

        def turned():
            frames.add(text(app, '#footer').split('\n')[1][0])

            return len(frames) == 4

        turns = await until(app, pilot, turned)
        bar, _checking, seen = text(app, '#footer').split('\n')
        result = (turns, len(app.session.scans), bar, seen.startswith('Found: 1.0K, 7 files'))
        gate.set()

        return result

    result = drive(scenario)
    expected = (True, 0, '█' * 3 + '░' * 21 + '  12%', True)

    t.deep_equal(result, expected)
    t.end()


@test('app: on 80 columns or more the frame takes the whole width')
def _(t):
    async def scenario(app, pilot, root):
        frame = app.query_one('#frame').outer_size.width
        lines = {len(line) for line in body(app)}
        rule = app.query('.rule').first().render_line(0).cell_length

        return frame, app.query_one('#body').size.width, lines, rule

    result = drive(scenario, size=WIDE_SIZE)
    expected = (100, 98, {98}, 98)

    t.deep_equal(result, expected)
    t.end()


@test('app: from 80 columns the frame is the screen, below 80 it stays 40')
def _(t):
    async def scenario(app, pilot, root):
        return app.query_one('#frame').outer_size.width

    widths = [drive(scenario, size=(width, 24)) for width in (40, 79, 80, 81)]
    expected = [40, 40, 80, 81]
    t.deep_equal(widths, expected)
    t.end()


@test('app: the progress bar and the result rows fill a wide screen')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        bar = text(app, '#footer').split('\n')[0]
        await until(app, pilot, lambda: phase(app) == RESULT)
        await pilot.pause()

        return len(bar), {len(line) for line in body(app)}

    result = drive(scenario, size=WIDE_SIZE)
    expected = (89, {98})

    t.deep_equal(result, expected)
    t.end()


@test('app: the frame follows the terminal when it is resized')
def _(t):
    async def scenario(app, pilot, root):
        before = app.query_one('#frame').outer_size.width
        await pilot.resize_terminal(120, 30)
        await pilot.pause()
        wide = (app.query_one('#frame').outer_size.width, {len(line) for line in body(app)})
        await pilot.resize_terminal(50, 30)
        await pilot.pause()

        return (
            before,
            wide,
            app.query_one('#frame').outer_size.width,
            {len(line) for line in body(app)},
        )

    result = drive(scenario)
    expected = (40, (120, {118}), 40, {38})

    t.deep_equal(result, expected)
    t.end()


@test('app: a window is 40 columns on a small screen and 60 on a wide one')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        window = app.screen.query_one('.window').outer_size.width
        rule = app.screen.query('.rule').first().render_line(0).cell_length

        return window, rule

    expected = [(40, 38), (60, 58)]

    t.deep_equal([drive(scenario, size=size) for size in ((40, 24), WIDE_SIZE)], expected)
    t.end()


@test('app: a window follows a resize of the terminal')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        await pilot.resize_terminal(100, 30)
        await pilot.pause()

        return app.screen.query_one('.window').outer_size.width

    result = drive(scenario)

    t.equal(result, 60)
    t.end()


@test('app: Exit asks first, and nothing closes until the answer is yes')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        await pilot.press('q')
        await pilot.pause()
        asked = (len(app.screen_stack), text(app, '#modal-title'), len(exits.calls))
        await pilot.press('y')
        await pilot.pause()

        return asked, len(exits.calls)

    result = drive(scenario)
    expected = ((2, 'EXIT', 0), 1)

    t.deep_equal(result, expected)
    t.end()


@test('app: Cancel, C and Escape keep the program open')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        closed = []

        for key in ('c', 'escape'):
            await pilot.press('q', key)
            await pilot.pause()
            closed.append(len(app.screen_stack))

        await pilot.press('q')
        await pilot.pause()
        await pilot.click('#cancel')
        await pilot.pause()
        closed.append(len(app.screen_stack))

        return closed, len(exits.calls)

    result = drive(scenario)
    expected = ([1, 1, 1], 0)

    t.deep_equal(result, expected)
    t.end()


@test('app: F10 and the Exit button ask too')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        await pilot.press('f10')
        await pilot.pause()
        first = len(app.screen_stack)
        await pilot.press('escape')
        await pilot.click('#exit')
        await pilot.pause()

        return first, len(app.screen_stack), len(exits.calls)

    result = drive(scenario)
    expected = (2, 2, 0)

    t.deep_equal(result, expected)
    t.end()


@test('app: Exit says that a running scan stops')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        app.tick()
        await pilot.press('f10')
        await pilot.pause()

        return text(app, '#confirm-text')

    result = drive(scenario)
    expected = 'Exit Cleandisk?\n\nThe scan stops.'

    t.equal(result, expected)
    t.end()


@test('app: Exit while the screen below keeps working is not blocked by it')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        await pilot.press('f10')
        await pilot.pause()
        await pilot.press('s')
        await pilot.pause()

        return phase(app), len(app.screen_stack)

    result = drive(scenario)
    expected = (SCANNING, 2)

    t.deep_equal(result, expected)
    t.end()


@test('app: the result screen has Clean, Rescan and Exit in a row')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)

        return shown(app), app.query_one('#rescan').label.plain

    result = drive(scenario)
    expected = (['clean', 'rescan', 'exit'], '[ Rescan ]')

    t.deep_equal(result, expected)
    t.end()


@test('app: the Rescan button scans again from the start')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.click('#rescan')
        await pilot.pause()

        return phase(app), len(app.session.scans), shown(app)

    result = drive(scenario)
    expected = (SCANNING, 0, ['stop'])

    t.deep_equal(result, expected)
    t.end()


@test('app: R rescans on the result screen, and does nothing on the start screen')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('r')
        before = phase(app)
        await scanned(app, pilot)
        await pilot.press('r')

        return before, phase(app)

    result = drive(scenario)
    expected = (START, SCANNING)

    t.deep_equal(result, expected)
    t.end()


@test('app: Rescan keeps a red first letter, and Rescan is focused when Clean is off')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)
        await pilot.press('x', 'down', 'x')
        await pilot.pause()

        return app.query_one('#rescan').label.spans, app.focused.id

    result = drive(scenario)
    expected = ([Span(2, 3, RED)], 'rescan')

    t.deep_equal(result, expected)
    t.end()


def _heights(app):
    """The frame, the body and the footer: three numbers that must not move."""
    return (
        app.query_one('#frame').outer_size.height,
        app.query_one('#list').size.height,
        app.query_one('#footer').size.height,
    )


@test('app: the frame keeps its size from the start screen to Done, nothing jumps')
def _(t):
    async def scenario(app, pilot, root):
        seen = [_heights(app)]
        await pilot.press('s')
        seen.append(_heights(app))
        await scanned_from_here(app, pilot)
        seen.append(_heights(app))
        await pilot.press('c')
        await pilot.pause()
        await pilot.press('y')
        await until(app, pilot, lambda: phase(app) == DONE)
        await pilot.pause()
        seen.append(_heights(app))

        return seen

    seen = drive(scenario)
    t.deep_equal(seen, [seen[0]] * 4)
    t.end()


async def scanned_from_here(app, pilot):
    await until(app, pilot, lambda: phase(app) == RESULT)
    await pilot.pause()


@test('app: the frame is as tall as the screen, and stays so when it is stopped')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        await pilot.press('escape')
        await pilot.pause()

        return _heights(app)

    result = drive(scenario, size=(100, 30))
    expected = (30, 30 - 10, 3)

    t.deep_equal(result, expected)
    t.end()


@test('app: a short screen keeps the buttons in view')
def _(t):
    async def scenario(app, pilot, root):
        button = app.query_one('#scan')

        return button.region.bottom <= app.query_one('#frame').region.bottom

    t.ok(drive(scenario, size=(40, 16)))
    t.end()


SHORT = (40, 12)
MANY = 30


def drive_long(scenario):
    """Like `drive`, with more targets than a short terminal can show."""
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        targets = []

        for index in range(MANY):
            (root / f't{index}').mkdir()
            (root / f't{index}' / 'x').write_bytes(b'x')
            target = Target(id=f't{index}', title=f'Tool {index}', paths=(f'$ROOT/t{index}',))
            targets.append(target)

        system = System(env={'ROOT': str(root)}, home=root / 'h', variables={}, free=_free)
        session = Session(Config(targets=tuple(targets)), 'my/cleandisk.toml', system, dry=True)
        app = CleandiskApp(session, interval=60)

        async def go():
            async with app.run_test(size=SHORT) as pilot:
                await scanned(app, pilot)

                return await scenario(app, pilot)

        return asyncio.run(go())


def _window(app):
    """The first and the last body line on screen."""
    area = app.query_one('#list')
    top = round(area.scroll_y)

    return top, top + area.size.height - 1


def _visible(app, line):
    first, last = _window(app)

    return first <= line <= last


@test('app: the list scrolls down with the cursor')
def _(t):
    async def scenario(app, pilot):
        await pilot.press('G')
        await pilot.pause(0.05)

        return _window(app)[0] > 0, _visible(app, MANY - 1)

    result = drive_long(scenario)
    expected = (True, True)
    t.deep_equal(result, expected)
    t.end()


@test('app: the list scrolls back up with the cursor')
def _(t):
    async def scenario(app, pilot):
        await pilot.press('G')
        await pilot.pause(0.05)
        await pilot.press('g')
        await pilot.pause(0.05)

        return _window(app)[0]

    result = drive_long(scenario)
    t.equal(result, 0)
    t.end()


@test('app: a click in a scrolled list selects the row under the mouse')
def _(t):
    async def scenario(app, pilot):
        await pilot.press('G')
        await pilot.pause(0.05)
        top = _window(app)[0]
        await pilot.click('#list', offset=(1, 0))
        await pilot.pause(0.05)

        return top > 0, app.cursor == top, f't{top}' in app.session.selected

    result = drive_long(scenario)
    expected = (True, True, False)
    t.deep_equal(result, expected)
    t.end()


@test('app: arrows scroll the list when cleaning is done')
def _(t):
    async def scenario(app, pilot):
        await pilot.press('c')
        await pilot.pause(0.05)
        await pilot.click('#yes')
        await until(app, pilot, lambda: phase(app) == DONE)
        await pilot.pause(0.05)
        before = _window(app)[0]
        await pilot.press('up')
        await pilot.pause(0.05)

        return before - _window(app)[0]

    result = drive_long(scenario)
    t.equal(result, 1)
    t.end()
