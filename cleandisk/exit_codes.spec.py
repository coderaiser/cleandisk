from tapify import test

from cleandisk import exit_codes


@test('exit_codes: OK is 0')
def _(t):
    result = exit_codes.OK
    t.equal(result, 0)
    t.end()


@test('exit_codes: FAIL is 1')
def _(t):
    result = exit_codes.FAIL
    t.equal(result, 1)
    t.end()


@test('exit_codes: INVALID_OPTION is 2')
def _(t):
    result = exit_codes.INVALID_OPTION
    t.equal(result, 2)
    t.end()


@test('exit_codes: CONFIG is 3')
def _(t):
    result = exit_codes.CONFIG
    t.equal(result, 3)
    t.end()


@test('exit_codes: INTERRUPTED is 130')
def _(t):
    result = exit_codes.INTERRUPTED
    t.equal(result, 130)
    t.end()
