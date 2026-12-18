import tempfile
from pathlib import Path

from tapify import test

from disc_cleaner.core.sizes import disk_free, human, measure


@test('sizes: human: bytes have no fraction')
def _(t):
    result = human(512)
    t.equal(result, '512B')
    t.end()


@test('sizes: human: kilobytes')
def _(t):
    result = human(2048)
    t.equal(result, '2.0K')
    t.end()


@test('sizes: human: gigabytes')
def _(t):
    result = human(3 * 1024**3)
    t.equal(result, '3.0G')
    t.end()


@test('sizes: human: terabytes is the largest unit')
def _(t):
    result = human(2048 * 1024**4)
    t.equal(result, '2048.0T')
    t.end()


@test('sizes: measure: file')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        file = Path(name) / 'a.txt'
        file.write_text('hello')
        result = measure(file)
        expected = (5, 1)
        t.deep_equal(result, expected)
        t.end()


@test('sizes: measure: directory sums nested files')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'a/b').mkdir(parents=True)
        (root / 'a/one').write_text('123')
        (root / 'a/b/two').write_text('45')
        result = measure(root)
        expected = (5, 2)
        t.deep_equal(result, expected)
        t.end()


@test('sizes: measure: symlink is not followed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'big').write_text('x' * 1000)
        link = root / 'link'
        link.symlink_to(root / 'big')
        size, count = measure(link)
        expected = (True, 1)
        t.deep_equal((size < 1000, count), expected)
        t.end()


@test('sizes: measure: missing path is empty')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        result = measure(Path(name) / 'nope')
        expected = (0, 0)
        t.deep_equal(result, expected)
        t.end()


@test('sizes: disk_free: positive number of bytes')
def _(t):
    t.ok(disk_free(Path()) > 0)
    t.end()
