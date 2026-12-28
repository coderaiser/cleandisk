import re

from tapify import test

import cleandisk

VERSION_PATTERN = re.compile(r'\d+\.\d+\.\d+')


@test('cleandisk: __version__ is semver')
def _(t):
    t.ok(VERSION_PATTERN.fullmatch(cleandisk.__version__))
    t.end()
