import io

from tapify import test

from disc_cleaner.cli.console import Ui, bar_line, columns, short, use_color


def _ui(*, color=False, columns=80):
    stream = io.StringIO()

    return Ui(stream, color=color, columns=lambda: columns), stream


@test('ui: short: fits')
def _(t):
    result = short('abc', 10)
    t.equal(result, 'abc')
    t.end()


@test('ui: short: middle ellipsis')
def _(t):
    result = short('abcdefghij', 6)
    t.equal(result, 'ab…hij')
    t.end()


@test('ui: short: tiny room cuts')
def _(t):
    result = short('abcdefghij', 3)
    t.equal(result, 'abc')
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
    t.equal(result, 'x')
    t.end()


@test('ui: paint: ansi with color')
def _(t):
    ui, _ = _ui(color=True)
    result = ui.paint('32', 'x')
    t.equal(result, '\033[32mx\033[0m')
    t.end()


@test('ui: write: appends newline')
def _(t):
    ui, stream = _ui()
    ui.write('hi')
    result = stream.getvalue()
    t.equal(result, 'hi\n')
    t.end()


@test('ui: header: emoji, title and rule')
def _(t):
    ui, stream = _ui(columns=40)
    ui.header('🍞', 'Step')
    result = stream.getvalue()
    t.equal(result, f'\n🍞  Step\n   {"─" * 36}\n')
    t.end()


@test('ui: bar: plain output prints a line per 10 percent')
def _(t):
    ui, stream = _ui()
    ui.bar(0.01, 'a')
    ui.bar(0.05, 'b')
    ui.bar(0.5, 'c')
    result = len(stream.getvalue().splitlines())
    t.equal(result, 2)
    t.end()


@test('ui: bar: tty redraws one line')
def _(t):
    ui, stream = _ui(color=True)
    ui.bar(0.5, 'a')
    t.ok('\r\033[2K' in stream.getvalue())
    t.end()


@test('ui: end_bar: tty adds a newline and resets')
def _(t):
    ui, stream = _ui(color=True)
    ui.end_bar()
    result = stream.getvalue()
    t.equal(result, '\n')
    t.end()


@test('ui: end_bar: plain only resets the step counter')
def _(t):
    ui, stream = _ui()
    ui.bar(0.5, 'a')
    ui.end_bar()
    ui.bar(0.5, 'a')
    result = len(stream.getvalue().splitlines())
    t.equal(result, 2)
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
