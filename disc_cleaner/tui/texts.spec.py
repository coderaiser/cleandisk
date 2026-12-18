from tapify import test

from disc_cleaner.tui.format import INNER
from disc_cleaner.tui.texts import ABOUT, HELP, MENU, about_lines


@test('texts: help fits the modal')
def _(t):
    t.ok(all(len(line) <= INNER - 2 for line in HELP))
    t.end()


@test('texts: help names the flow and the keys')
def _(t):
    text = '\n'.join(HELP)
    t.ok(all(word in text for word in ('SCAN', 'CLEAN', 'STOP', 'RESUME', 'Space', 'F1', 'F2')))
    t.end()


@test('texts: about shows the name and the version')
def _(t):
    expected = ['Disk Cleaner', 'Version 1.2.3']
    t.deep_equal(about_lines('1.2.3')[:2], expected)
    t.end()


@test('texts: about fits the modal')
def _(t):
    t.ok(all(len(line) <= INNER - 2 for line in [*ABOUT, *about_lines('10.20.30')]))
    t.end()


@test('texts: menu lists scan, config, about, exit')
def _(t):
    expected = ['scan', 'config', 'about', 'exit']
    t.deep_equal([key for key, _label in MENU], expected)
    t.end()


@test('texts: help names the keyboard: Tab, Enter and the vim keys')
def _(t):
    text = '\n'.join(HELP)
    t.ok(all(word in text for word in ('Tab', 'Enter', 'j k', 'h l', 'g G')))
    t.end()
