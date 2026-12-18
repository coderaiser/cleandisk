import shutil

BAR_WIDTH = 28
MIN_BAR_WIDTH = 8
MIN_COLUMNS = 20
MIN_LABEL_ROOM = 8
MIN_ELLIPSIS_ROOM = 5


def columns():
    """Terminal width (honours $COLUMNS), never below 20."""
    return max(MIN_COLUMNS, shutil.get_terminal_size((80, 24)).columns)


def use_color(stream, env):
    return stream.isatty() and 'NO_COLOR' not in env


def short(text, room):
    """Shorten text to `room` characters with an ellipsis in the middle."""
    text = str(text)

    if len(text) <= room:
        return text

    if room < MIN_ELLIPSIS_ROOM:
        return text[:room]

    keep = room - 1
    head = keep // 2

    return text[:head] + '…' + text[-(keep - head) :]


def bar_line(ratio, label, width, paint=lambda _code, text: text):
    """One progress line that fits `width` terminal columns."""
    avail = width - 1
    size = max(MIN_BAR_WIDTH, min(BAR_WIDTH, avail - 3 - 1 - 6))
    room = avail - (3 + size + 1 + 6 + 2)
    filled = int(size * ratio)
    body = paint('32', '█' * filled) + paint('2', '░' * (size - filled))
    suffix = f'  {short(label, room)}' if label and room >= MIN_LABEL_ROOM else ''

    return f'   {body} {ratio * 100:5.1f}%{suffix}'


class Ui:
    def __init__(self, stream, *, color, columns=columns):
        self.stream = stream
        self.color = color
        self.columns = columns
        self._last_step = -1

    def paint(self, code, text):
        return f'\033[{code}m{text}\033[0m' if self.color else text

    def bold(self, text):
        return self.paint('1', text)

    def dim(self, text):
        return self.paint('2', text)

    def green(self, text):
        return self.paint('32', text)

    def yellow(self, text):
        return self.paint('33', text)

    def red(self, text):
        return self.paint('31', text)

    def cyan(self, text):
        return self.paint('36', text)

    def write(self, text):
        self.stream.write(f'{text}\n')

    def header(self, emoji, title):
        self.write(f'\n{emoji}  {self.bold(title)}')
        self.write(self.dim('   ' + '─' * min(50, self.columns() - 4)))

    def bar(self, ratio, label=''):
        line = bar_line(ratio, label, self.columns(), self.paint)

        if self.color:
            self.stream.write(f'\r\033[2K{line}')
            self.stream.flush()

            return

        step = int(ratio * 10)

        if step != self._last_step:
            self.write(line)
            self._last_step = step

    def end_bar(self):
        if self.color:
            self.stream.write('\n')

        self._last_step = -1
