import re

from tapify import test

import disc_cleaner


@test('disc_cleaner: __version__ is semver')
def _(t):
    t.ok(re.fullmatch(r'\d+\.\d+\.\d+', disc_cleaner.__version__))
    t.end()
