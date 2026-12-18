from tapify import test

from disc_cleaner.args import USAGE, parse_args


@test('args: defaults')
def _(t):
    args = parse_args([])
    expected = (False, False, False, False, None)
    t.deep_equal((args.help, args.version, args.dry_run, args.yes, args.unknown), expected)
    t.end()


@test('args: -h')
def _(t):
    t.ok(parse_args(['-h']).help)
    t.end()


@test('args: --help')
def _(t):
    t.ok(parse_args(['--help']).help)
    t.end()


@test('args: -c')
def _(t):
    t.ok(parse_args(['-c']).version)
    t.end()


@test('args: --version')
def _(t):
    t.ok(parse_args(['--version']).version)
    t.end()


@test('args: -n')
def _(t):
    t.ok(parse_args(['-n']).dry_run)
    t.end()


@test('args: --dry-run')
def _(t):
    t.ok(parse_args(['--dry-run']).dry_run)
    t.end()


@test('args: -y')
def _(t):
    t.ok(parse_args(['-y']).yes)
    t.end()


@test('args: --yes')
def _(t):
    t.ok(parse_args(['--yes']).yes)
    t.end()


@test('args: unknown option is reported')
def _(t):
    t.equal(parse_args(['-n', '--nope']).unknown, '--nope')
    t.end()


@test('args: USAGE lists every option')
def _(t):
    options = ('-h, --help', '-c, --version', '-n, --dry-run', '-y, --yes')
    t.ok(all(option in USAGE for option in options))
    t.end()
