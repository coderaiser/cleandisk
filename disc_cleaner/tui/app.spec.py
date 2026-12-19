import asyncio
import tempfile
from pathlib import Path
from types import SimpleNamespace

from tapify import test
from textual import _wait
from textual.widgets import Button, Static

from disc_cleaner.core.config import Config, Target
from disc_cleaner.system import System
from disc_cleaner.tui.app import DiskCleanerApp
from disc_cleaner.tui.state import CLEANING, DONE, RESULT, SCANNING, START, STOPPED, Session

SIZE = (40, 24)
VERSION = '9.9.9'

_wait.SLEEP_GRANULARITY = 0.002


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

    return Session(config, 'my/disk-clean.toml', system, dry=dry)


def drive(scenario, *, dry=False, interval=60):
    """Run `scenario(app, pilot, root)` against a real Textual app in a 40x24 terminal."""
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        app = DiskCleanerApp(_session(root, dry=dry), interval=interval, version=VERSION)

        async def go():
            async with app.run_test(size=SIZE) as pilot:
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

        return (text(app, '#title'), body(app)[0].rstrip(), shown(app), top, frame)

    expected = (
        'DISK CLEANER',
        'Config: 4 paths loaded',
        ['scan', 'exit'],
        ['help', 'about'],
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

    expected = ('SCAN RESULT', True, 'Sel: 2   Will free: 35B', ['clean', 'scan', 'exit'])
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


@test('app: while it scans the buttons are Stop only and S does not start again')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        app.tick()
        await pilot.press('s')

        return (shown(app), len(app.session.scans), text(app, '#title'))

    result = drive(scenario, interval=60)
    expected = (['stop'], 1, 'SCANNING...')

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
        while phase(app) == CLEANING:
            app.tick()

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


@test('app: Help opens a window that explains how it works and Escape closes it')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.click('#help')
        await pilot.pause()
        opened = (
            len(app.screen_stack),
            'HOW IT WORKS' in text(app, '#modal-text'),
            text(app, '#modal-title'),
        )
        await pilot.press('escape')
        await pilot.pause()

        return opened, len(app.screen_stack)

    result = drive(scenario)
    expected = ((2, True, 'HELP'), 1)

    t.deep_equal(result, expected)
    t.end()


@test('app: F1 opens Help')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('f1')
        await pilot.pause()

        return len(app.screen_stack)

    result = drive(scenario)

    t.equal(result, 2)
    t.end()


@test('app: About shows the version and the Close button closes it')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.click('#about')
        await pilot.pause()
        opened = (text(app, '#modal-title'), f'Version {VERSION}' in text(app, '#modal-text'))
        await pilot.click('#close')
        await pilot.pause()

        return opened, len(app.screen_stack)

    result = drive(scenario)
    expected = (('ABOUT', True), 1)

    t.deep_equal(result, expected)
    t.end()


@test('app: F2 opens About')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('f2')
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)

    t.equal(result, 'ABOUT')
    t.end()


@test('app: a modal window blocks the keys of the screen below')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('f1')
        await pilot.pause()
        await pilot.press('s')
        await pilot.pause()

        return phase(app)

    result = drive(scenario)

    t.equal(result, START)
    t.end()


@test('app: Menu lists Scan, Config, About, Exit')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m')
        await pilot.pause()
        options = [
            str(app.screen.query_one('#menu').get_option_at_index(i).prompt) for i in range(4)
        ]

        return options, text(app, '#modal-title')

    result = drive(scenario)
    expected = (['Scan', 'Config', 'About', 'Exit'], 'MENU')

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


@test('app: Menu, Config shows the config file and the number of paths')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m', 'down', 'enter')
        await pilot.pause()
        await pilot.pause()

        return (
            text(app, '#modal-title'),
            'my/disk-clean.toml' in text(app, '#modal-text'),
            '4 paths' in text(app, '#modal-text'),
        )

    result = drive(scenario)
    expected = ('CONFIG', True, True)

    t.deep_equal(result, expected)
    t.end()


@test('app: Menu, About shows the version')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('m', 'down', 'down', 'enter')
        await pilot.pause()
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)

    t.equal(result, 'ABOUT')
    t.end()


@test('app: Menu, Exit leaves the program')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        await pilot.press('m', 'down', 'down', 'down', 'enter')
        await pilot.pause()
        await pilot.pause()

        return len(exits.calls)

    result = drive(scenario)

    t.equal(result, 1)
    t.end()


@test('app: Q and the Exit button leave the program')
def _(t):
    async def scenario(app, pilot, root):
        exits = Exits(app)
        await pilot.press('q')
        await pilot.click('#exit')

        return len(exits.calls)

    result = drive(scenario)

    t.equal(result, 2)
    t.end()


@test("app: Textual's own actions are left alone")
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('f1')
        await pilot.pause()

        return app.check_action('quit', ())

    t.ok(drive(scenario))
    t.end()


@test('app: check_action refuses the screen actions while a window is open')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('f1')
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


@test('app: the Help window fits a 24 row terminal')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('f1')
        await pilot.pause()
        window = app.screen.query_one('.window')

        return window.outer_size.height <= 24 and window.region.y >= 0

    t.ok(drive(scenario))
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

    t.equal(result, 'about')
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
    expected = ['exit', 'help', 'about', 'scan', 'exit']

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
    expected = ['clean', 'scan', 'exit', 'help']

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


@test('app: Enter on Help opens the Help window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('shift+tab', 'shift+tab', 'enter')
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)

    t.equal(result, 'HELP')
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
    expected = ('exit', 'scan', 'about')

    t.deep_equal(result, expected)
    t.end()


@test('app: ? opens the Help window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('question_mark')
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)

    t.equal(result, 'HELP')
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
        await pilot.press('f1')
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
        await pilot.press('j', 'j', 'j', 'k', 'enter')
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)

    t.equal(result, 'ABOUT')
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


@test('app: a tap on Help opens the Help window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.click('#help')
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)

    t.equal(result, 'HELP')
    t.end()


@test('app: a tap on Close closes a window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.click('#about')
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

    t.equal(result, 'CONFIG')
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
    expected = ('exit', 'scan', 'about')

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
        await pilot.press('down', 'down', 'down', 'up', 'enter')
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)

    t.equal(result, 'ABOUT')
    t.end()


@test('app: a press on Scan, without a release, starts the scan')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.mouse_down('#scan')

        return phase(app)

    result = drive(scenario, interval=60)

    t.equal(result, SCANNING)
    t.end()


@test('app: a press on Help, without a release, opens the Help window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.mouse_down('#help')
        await pilot.pause()

        return text(app, '#modal-title')

    result = drive(scenario)

    t.equal(result, 'HELP')
    t.end()


@test('app: a press on Close, without a release, closes the window')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('f2')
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

    t.equal(result, 'CONFIG')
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

    t.equal(result, 'scan')
    t.end()


@test('app: Stop is focused while a scan runs')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        await pilot.pause()

        return focus(app)

    result = drive(scenario, interval=60)

    t.equal(result, 'stop')
    t.end()


@test('app: Clean is focused when the scan is ready')
def _(t):
    async def scenario(app, pilot, root):
        await scanned(app, pilot)

        return focus(app)

    result = drive(scenario)

    t.equal(result, 'clean')
    t.end()


@test('app: Resume is focused when the work is stopped')
def _(t):
    async def scenario(app, pilot, root):
        await pilot.press('s')
        await pilot.press('escape')
        await pilot.pause()

        return focus(app)

    result = drive(scenario, interval=60)

    t.equal(result, 'resume')
    t.end()


@test('app: Scan is focused again when the work is done')
def _(t):
    async def scenario(app, pilot, root):
        await cleaned(app, pilot)
        await until(app, pilot, lambda: phase(app) == DONE)
        await pilot.pause()

        return focus(app)

    result = drive(scenario)

    t.equal(result, 'scan')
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
