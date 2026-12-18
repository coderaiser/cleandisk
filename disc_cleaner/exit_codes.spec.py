from tapify import test

from disc_cleaner import exit_codes


@test('exit_codes: OK is 0')
def _(t):
    t.equal(exit_codes.OK, 0)
    t.end()


@test('exit_codes: FAIL is 1')
def _(t):
    t.equal(exit_codes.FAIL, 1)
    t.end()


@test('exit_codes: INVALID_OPTION is 2')
def _(t):
    t.equal(exit_codes.INVALID_OPTION, 2)
    t.end()


@test('exit_codes: CONFIG is 3')
def _(t):
    t.equal(exit_codes.CONFIG, 3)
    t.end()


@test('exit_codes: INTERRUPTED is 130')
def _(t):
    t.equal(exit_codes.INTERRUPTED, 130)
    t.end()
