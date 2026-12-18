import tempfile
from pathlib import Path

from tapify import test

from disc_cleaner.sizes import disk_free, human, path_size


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


@test('sizes: path_size: file')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        file = Path(name) / 'a.txt'
        file.write_text('hello')
        result = path_size(file)
        t.equal(result, 5)
    t.end()


@test('sizes: path_size: directory sums nested files')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'a/b').mkdir(parents=True)
        (root / 'a/one').write_text('123')
        (root / 'a/b/two').write_text('45')
        result = path_size(root)
        t.equal(result, 5)
    t.end()


@test('sizes: path_size: symlink is not followed')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'big').write_text('x' * 1000)
        link = root / 'link'
        link.symlink_to(root / 'big')
        t.ok(path_size(link) < 1000)
    t.end()


@test('sizes: path_size: missing path is zero')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        result = path_size(Path(name) / 'nope')
        t.equal(result, 0)
    t.end()


@test('sizes: disk_free: positive number of bytes')
def _(t):
    t.ok(disk_free(Path()) > 0)
    t.end()
