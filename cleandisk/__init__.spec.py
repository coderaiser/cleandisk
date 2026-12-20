import re

from tapify import test

import cleandisk


@test('cleandisk: __version__ is semver')
def _(t):
    t.ok(re.fullmatch(r'\d+\.\d+\.\d+', cleandisk.__version__))
    t.end()
