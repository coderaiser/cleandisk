from tapify import test

from cleandisk.tui.texts import MENU


@test('texts: menu lists scan, config, exit')
def _(t):
    expected = ['scan', 'config', 'exit']
    t.deep_equal([key for key, _label in MENU], expected)
    t.end()
