from tapify import test

from cleandisk.cli.args import USAGE, parse_args


@test('args: defaults')
def _(t):
    args = parse_args([])
    actual = (
        args.help,
        args.version,
        args.dry_run,
        args.yes,
        args.config,
        args.error,
        args.command,
    )
    expected = (False, False, False, False, None, None, None)
    t.deep_equal(actual, expected)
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


@test('args: scan command')
def _(t):
    result = parse_args(['scan']).command
    expected = 'scan'
    t.equal(result, expected)
    t.end()


@test('args: clean command')
def _(t):
    result = parse_args(['clean']).command
    expected = 'clean'
    t.equal(result, expected)
    t.end()


@test('args: ui command')
def _(t):
    result = parse_args(['ui']).command
    expected = 'ui'
    t.equal(result, expected)
    t.end()


@test('args: options may come before and after the command')
def _(t):
    args = parse_args(['-n', 'scan', '--yes'])
    expected = (True, True, 'scan')
    t.deep_equal((args.dry_run, args.yes, args.command), expected)
    t.end()


@test('args: -f FILE')
def _(t):
    result = parse_args(['-f', 'a.toml']).config
    expected = 'a.toml'
    t.equal(result, expected)
    t.end()


@test('args: --config FILE')
def _(t):
    result = parse_args(['--config', 'a.toml']).config
    expected = 'a.toml'
    t.equal(result, expected)
    t.end()


@test('args: --config=FILE')
def _(t):
    result = parse_args(['--config=a.toml']).config
    expected = 'a.toml'
    t.equal(result, expected)
    t.end()


@test('args: --config without a value')
def _(t):
    result = parse_args(['--config']).error
    expected = 'option --config needs a value'
    t.equal(result, expected)
    t.end()


@test('args: --config= with an empty value')
def _(t):
    result = parse_args(['--config=']).error
    expected = 'option --config needs a value'
    t.equal(result, expected)
    t.end()


@test('args: unknown option stops the parser')
def _(t):
    args = parse_args(['-n', '--nope', '-y'])
    expected = ('unknown option: --nope', False)
    t.deep_equal((args.error, args.yes), expected)
    t.end()


@test('args: a flag with a value is an unknown option')
def _(t):
    result = parse_args(['--yes=1']).error
    expected = 'unknown option: --yes=1'
    t.equal(result, expected)
    t.end()


@test('args: unknown command')
def _(t):
    result = parse_args(['wipe']).error
    expected = 'unknown command: wipe'
    t.equal(result, expected)
    t.end()


@test('args: two commands')
def _(t):
    result = parse_args(['scan', 'clean']).error
    expected = 'unexpected argument: clean'
    t.equal(result, expected)
    t.end()


@test('args: USAGE lists every option and command')
def _(t):
    names = (
        '-h, --help',
        '-c, --version',
        '-n, --dry-run',
        '-y, --yes',
        '-v, --verbose',
        '-a, --all',
        '--json',
        '-f, --config',
        'scan',
        'clean',
    )
    t.ok(all(name in USAGE for name in names))
    t.end()


@test('args: -v and --verbose')
def _(t):
    expected = (True, True)
    t.deep_equal((parse_args(['-v']).verbose, parse_args(['--verbose']).verbose), expected)
    t.end()


@test('args: -a and --all')
def _(t):
    expected = (True, True)
    t.deep_equal((parse_args(['-a']).show_all, parse_args(['--all']).show_all), expected)
    t.end()


@test('args: --json with scan')
def _(t):
    args = parse_args(['scan', '--json'])
    expected = (True, None)
    t.deep_equal((args.json, args.error), expected)
    t.end()


@test('args: --json without scan is an error')
def _(t):
    expected = '--json works only with scan'
    t.deep_equal(
        (parse_args(['--json']).error, parse_args(['clean', '--json']).error),
        (expected, expected),
    )
    t.end()


@test('args: the new flags are off by default')
def _(t):
    args = parse_args([])
    expected = (False, False, False)
    t.deep_equal((args.verbose, args.show_all, args.json), expected)
    t.end()
