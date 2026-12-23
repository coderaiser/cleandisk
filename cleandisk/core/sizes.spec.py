import os
import tempfile
from pathlib import Path
from unittest import mock

from tapify import test

from cleandisk.core.sizes import disk_free, human, measure


@test('sizes: human: bytes have no fraction')
def _(t):
    result = human(512)
    expected = '512B'
    t.equal(result, expected)
    t.end()


@test('sizes: human: kilobytes')
def _(t):
    result = human(2048)
    expected = '2.0K'
    t.equal(result, expected)
    t.end()


@test('sizes: human: gigabytes')
def _(t):
    result = human(3 * 1024**3)
    expected = '3.0G'
    t.equal(result, expected)
    t.end()


@test('sizes: human: terabytes is the largest unit')
def _(t):
    result = human(2048 * 1024**4)
    expected = '2048.0T'
    t.equal(result, expected)
    t.end()


def _disk(path):
    return Path(path).lstat().st_blocks * 512


@test('sizes: measure: file counts its blocks, not its content')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        file = Path(name) / 'a.txt'
        file.write_text('hello')
        result = measure(file)
        expected = (_disk(file), 1)
        t.deep_equal(result, expected)
        t.end()


@test('sizes: measure: sparse file counts what it holds')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        file = Path(name) / 'sparse'

        with file.open('wb') as stream:
            stream.truncate(100 * 1024 * 1024)

        size, _count = measure(file)
        t.ok(size < 1024 * 1024)
        t.end()


@test('sizes: measure: directory sums nested files and directories')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'a/b').mkdir(parents=True)
        (root / 'a/one').write_text('123')
        (root / 'a/b/two').write_text('45')
        result = measure(root)
        parts = [root, root / 'a', root / 'a/b', root / 'a/one', root / 'a/b/two']
        expected = (sum(_disk(part) for part in parts), 2)
        t.deep_equal(result, expected)
        t.end()


@test('sizes: measure: hard links in one tree count once')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'one').write_text('x' * 5000)
        os.link(root / 'one', root / 'two')
        result = measure(root)
        expected = (_disk(root) + _disk(root / 'one'), 2)
        t.deep_equal(result, expected)
        t.end()


@test('sizes: measure: hard link to a file outside frees nothing')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'inside').mkdir()
        (root / 'outside').write_text('x' * 5000)
        os.link(root / 'outside', root / 'inside/link')
        result = measure(root / 'inside')
        expected = (_disk(root / 'inside'), 1)
        t.deep_equal(result, expected)
        t.end()


@test('sizes: measure: shared links give the blocks to the entry with the last link')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'a').write_text('x' * 5000)
        os.link(root / 'a', root / 'b')
        links = {}
        first = measure(root / 'a', links=links)
        second = measure(root / 'b', links=links)
        expected = ((0, 1), (_disk(root / 'a'), 1))
        t.deep_equal((first, second), expected)
        t.end()


@test('sizes: measure: a file that disappears is skipped')
def _(t):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / 'gone').write_text('x')
        real = Path.lstat

        def lstat(self, *args, **kwargs):
            if self.name == 'gone':
                raise OSError('gone')

            return real(self, *args, **kwargs)

        with mock.patch.object(Path, 'lstat', lstat):
            result = measure(root)
        expected = (_disk(root), 0)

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
