import io

from tapify import test

from cleandisk.cli.console import Ui, bar_line, columns, short, short_left, tilde, use_color


def _ui(*, color=False, columns=80):
    stream = io.StringIO()

    return Ui(stream, color=color, columns=lambda: columns), stream


@test('ui: short: fits')
def _(t):
    result = short('abc', 10)
    expected = 'abc'
    t.equal(result, expected)
    t.end()


@test('ui: short: middle ellipsis')
def _(t):
    result = short('abcdefghij', 6)
    expected = 'ab…hij'
    t.equal(result, expected)
    t.end()


@test('ui: short: tiny room cuts')
def _(t):
    result = short('abcdefghij', 3)
    expected = 'abc'
    t.equal(result, expected)
    t.end()


@test('ui: short_left: fits')
def _(t):
    result = short_left('abc', 10)
    expected = 'abc'
    t.equal(result, expected)
    t.end()


@test('ui: short_left: keeps the end and cuts the start')
def _(t):
    result = short_left('abcdefghij', 6)
    expected = '…fghij'
    t.equal(result, expected)
    t.end()


@test('ui: short_left: tiny room keeps the end')
def _(t):
    result = short_left('abcdefghij', 3)
    expected = 'hij'
    t.equal(result, expected)
    t.end()


@test('ui: short_left: no room gives nothing')
def _(t):
    t.not_ok(short_left('abc', 0))
    t.end()


@test('ui: tilde: the home directory is ~')
def _(t):
    result = tilde('/home/me', '/home/me')
    expected = '~'
    t.equal(result, expected)
    t.end()


@test('ui: tilde: a path inside home starts with ~/')
def _(t):
    result = tilde('/home/me/.bun/cache', '/home/me')
    expected = '~/.bun/cache'
    t.equal(result, expected)
    t.end()


@test('ui: tilde: a root home changes nothing')
def _(t):
    result = tilde('/usr/lib', '/')
    expected = '/usr/lib'
    t.equal(result, expected)
    t.end()


@test('ui: tilde: a sibling of home is not changed')
def _(t):
    result = tilde('/home/me2/x', '/home/me')
    expected = '/home/me2/x'
    t.equal(result, expected)
    t.end()


@test('ui: bar_line: full bar with label')
def _(t):
    line = bar_line(1, 'done', 80)
    t.equal(line, '   ' + '█' * 28 + ' 100.0%  done')
    t.end()


@test('ui: bar_line: empty bar')
def _(t):
    t.match(bar_line(0, '', 80), '░' * 28 + '   0.0%')
    t.end()


@test('ui: bar_line: narrow terminal drops the label and fits')
def _(t):
    line = bar_line(0.5, 'some-long-label', 30)
    t.ok(len(line) <= 29 and 'some' not in line)
    t.end()


@test('ui: paint: plain without color')
def _(t):
    ui, _ = _ui()
    result = ui.paint('32', 'x')
    expected = 'x'
    t.equal(result, expected)
    t.end()


@test('ui: paint: ansi with color')
def _(t):
    ui, _ = _ui(color=True)
    result = ui.paint('32', 'x')
    expected = '\033[32mx\033[0m'
    t.equal(result, expected)
    t.end()


@test('ui: write: appends newline')
def _(t):
    ui, stream = _ui()
    ui.write('hi')
    result = stream.getvalue()
    expected = 'hi\n'
    t.equal(result, expected)
    t.end()


@test('ui: bar: plain output prints nothing')
def _(t):
    ui, stream = _ui()
    ui.bar(0.01, 'a')
    ui.bar(0.5, 'b')
    ui.end_bar()
    t.not_ok(stream.getvalue())
    t.end()


@test('ui: bar: tty redraws one line')
def _(t):
    ui, stream = _ui(color=True)
    ui.bar(0.5, 'a')
    t.ok('\r\033[2K' in stream.getvalue())
    t.end()


@test('ui: end_bar: tty clears the line, the next row takes its place')
def _(t):
    ui, stream = _ui(color=True)
    ui.end_bar()
    result = stream.getvalue()
    expected = '\r\033[2K'
    t.equal(result, expected)
    t.end()


class _Tty(io.StringIO):
    def isatty(self):
        return True


@test('ui: use_color: tty')
def _(t):
    t.ok(use_color(_Tty(), {}))
    t.end()


@test('ui: use_color: not a tty')
def _(t):
    t.not_ok(use_color(io.StringIO(), {}))
    t.end()


@test('ui: use_color: NO_COLOR wins')
def _(t):
    t.not_ok(use_color(_Tty(), {'NO_COLOR': '1'}))
    t.end()


@test('ui: columns: at least 20')
def _(t):
    t.ok(columns() >= 20)
    t.end()


@test('ui: color helpers wrap with ansi codes')
def _(t):
    ui, _stream = _ui(color=True)
    codes = [
        (ui.bold, '1'),
        (ui.dim, '2'),
        (ui.green, '32'),
        (ui.yellow, '33'),
        (ui.red, '31'),
        (ui.cyan, '36'),
    ]
    t.deep_equal(
        [helper('x') for helper, _ in codes], [f'\033[{code}mx\033[0m' for _, code in codes]
    )
    t.end()
