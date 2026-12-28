from tapify import test

from cleandisk.tui.format import (
    INNER,
    WIDTH,
    bar,
    compact_count,
    compact_size,
    elapsed_text,
    fit,
    precise_size,
    progress_line,
    row,
)


@test('format: the screen is 40 columns, 38 inside the frame')
def _(t):
    expected = (40, 38)
    t.deep_equal((WIDTH, INNER), expected)
    t.end()


@test('format: compact_size: bytes')
def _(t):
    expected = ['0B', '512B']
    t.deep_equal([compact_size(0), compact_size(512)], expected)
    t.end()


@test('format: compact_size: one decimal below 10')
def _(t):
    expected = ['1.5K', '9.5M']
    t.deep_equal([compact_size(1536), compact_size(int(9.5 * 1024**2))], expected)
    t.end()


@test('format: compact_size: whole number from 10')
def _(t):
    expected = ['842M', '10M']
    t.deep_equal([compact_size(842 * 1024**2), compact_size(10 * 1024**2)], expected)
    t.end()


@test('format: compact_size: gigabytes')
def _(t):
    result = compact_size(int(1.2 * 1024**3))
    expected = '1.2G'
    t.equal(result, expected)
    t.end()


@test('format: compact_size: terabytes are the largest unit')
def _(t):
    result = compact_size(2048 * 1024**4)
    expected = '2048T'
    t.equal(result, expected)
    t.end()


@test('format: compact_count: small numbers')
def _(t):
    expected = ['4', '88', '999']
    t.deep_equal([compact_count(4), compact_count(88), compact_count(999)], expected)
    t.end()


@test('format: compact_count: thousands')
def _(t):
    expected = ['1.0k', '9.1k', '12.3k']
    t.deep_equal([compact_count(1000), compact_count(9123), compact_count(12_300)], expected)
    t.end()


@test('format: compact_count: millions')
def _(t):
    result = compact_count(1_500_000)
    expected = '1.5M'
    t.equal(result, expected)
    t.end()


@test('format: fit: pads')
def _(t):
    result = fit('ab', 5)
    expected = 'ab   '
    t.equal(result, expected)
    t.end()


@test('format: fit: cuts with an ellipsis')
def _(t):
    result = fit('abcdefgh', 5)
    expected = 'abcd…'
    t.equal(result, expected)
    t.end()


@test('format: row: exactly as wide as the frame')
def _(t):
    result = len(row('[+]', 'Bun cache', '842M 12.3k'))
    t.equal(result, INNER)
    t.end()


@test('format: row: mark, label, then the right text at the right edge')
def _(t):
    line = row('[+]', 'Bun cache', '842M 12.3k')
    expected = (True, True)
    t.deep_equal((line.startswith('[+] Bun cache '), line.endswith(' 842M 12.3k')), expected)
    t.end()


@test('format: row: a long label is cut, the right text stays')
def _(t):
    line = row('[+]', 'x' * 60, '842M 12.3k')
    expected = (INNER, True, True)
    t.deep_equal((len(line), '…' in line, line.endswith('842M 12.3k')), expected)
    t.end()


@test('format: bar: filled and empty parts')
def _(t):
    result = bar(0.5, 24)
    t.equal(result, '█' * 12 + '░' * 12)
    t.end()


@test('format: bar: empty')
def _(t):
    result = bar(0, 4)
    expected = '░░░░'
    t.equal(result, expected)
    t.end()


@test('format: bar: full, and never past full')
def _(t):
    expected = ['████', '████']
    t.deep_equal([bar(1, 4), bar(2, 4)], expected)
    t.end()


@test('format: progress_line: bar and percent')
def _(t):
    result = progress_line(0.33)
    t.equal(result, '█' * 7 + '░' * 17 + '  33%')
    t.end()


@test('format: progress_line: 100 percent')
def _(t):
    result = progress_line(1)
    t.equal(result, '█' * 24 + ' 100%')
    t.end()


@test('format: elapsed_text: minutes and seconds')
def _(t):
    expected = ['0:04', '1:05', '60:00']
    t.deep_equal([elapsed_text(4), elapsed_text(65), elapsed_text(3600)], expected)
    t.end()


@test('format: precise_size: always one decimal, for free space')
def _(t):
    expected = ['12.3G', '842.5M', '512B']
    t.deep_equal(
        [precise_size(int(12.3 * 1024**3)), precise_size(int(842.5 * 1024**2)), precise_size(512)],
        expected,
    )
    t.end()


@test('format: progress_line: the bar takes the width that is left')
def _(t):
    line = progress_line(0.5, 98)
    expected = (89, 42, 42)
    t.deep_equal((len(line), line.count('█'), line.count('░')), expected)
    t.end()


@test('format: progress_line: the default width is the 40 column screen')
def _(t):
    result = progress_line(0.5)
    t.equal(result, progress_line(0.5, INNER))
    t.end()
