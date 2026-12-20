"""Text helpers for a screen of 40 columns or more. Pure: no UI toolkit."""

WIDTH = 40
INNER = WIDTH - 2
BAR_WIDTH = 24
BAR_ROOM = 14
UNITS = 'BKMGT'
KILO = 1024
THOUSAND = 1000
MILLION = 1_000_000
TEN = 10
SECONDS = 60


def compact_size(size):
    """`842M`, `1.2G`, `54M`: three digits at most."""
    value = float(size)
    unit = 0

    while value >= KILO and unit < len(UNITS) - 1:
        value /= KILO
        unit += 1

    if unit == 0:
        return f'{int(value)}B'

    return f'{value:.1f}{UNITS[unit]}' if value < TEN else f'{value:.0f}{UNITS[unit]}'


def precise_size(size):
    """`12.3G`: always one decimal. For free space, where the digits matter."""
    value = float(size)
    unit = 0

    while value >= KILO and unit < len(UNITS) - 1:
        value /= KILO
        unit += 1

    return f'{int(value)}B' if unit == 0 else f'{value:.1f}{UNITS[unit]}'


def compact_count(count):
    """`4`, `88`, `12.3k`, `1.5M`."""
    if count < THOUSAND:
        return str(count)

    if count < MILLION:
        return f'{count / THOUSAND:.1f}k'

    return f'{count / MILLION:.1f}M'


def fit(text, width):
    """Pad `text` to `width`, or cut it with an ellipsis."""
    if len(text) > width:
        return text[: width - 1] + '…'

    return text.ljust(width)


def row(mark, label, right, width=INNER):
    """`[+] label ........ right`, exactly `width` columns."""
    room = width - len(mark) - 1 - 1 - len(right)

    return f'{mark} {fit(label, room)} {right}'


def bar(ratio, width=BAR_WIDTH):
    filled = int(width * min(max(ratio, 0), 1))

    return '█' * filled + '░' * (width - filled)


def progress_line(ratio, width=INNER):
    """The bar takes the width that the percent does not."""
    return f'{bar(ratio, width - BAR_ROOM)} {round(ratio * 100):>3}%'


def elapsed_text(seconds):
    whole = int(seconds)

    return f'{whole // SECONDS}:{whole % SECONDS:02d}'
