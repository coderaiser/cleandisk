from dataclasses import dataclass

USAGE = """\
usage: disc-cleaner [command] [options]

Free disk space. The paths to clean come from a config file.
The current Node version is always kept.

commands:
  ui              full screen mode (default on a terminal)
  scan            list what can be removed, delete nothing
  clean           remove it, in plain text (default in a pipe)

options:
  -f, --config FILE  use this config (default: ~/.config/disc-cleaner/
                     disk-clean.toml, or the built-in list)
  -n, --dry-run      show what would be freed, delete nothing
  -y, --yes          do not ask for confirmation
  -h, --help         print this help
  -c, --version      print the version
"""

FLAGS = {
    '-h': 'help',
    '--help': 'help',
    '-c': 'version',
    '--version': 'version',
    '-n': 'dry_run',
    '--dry-run': 'dry_run',
    '-y': 'yes',
    '--yes': 'yes',
}
CONFIG_FLAGS = ('-f', '--config')
COMMANDS = ('scan', 'clean', 'ui')


@dataclass
class Args:
    help: bool = False
    version: bool = False
    dry_run: bool = False
    yes: bool = False
    command: str | None = None
    config: str | None = None
    error: str | None = None


def parse_args(argv):
    args = Args()
    items = iter(argv)

    for arg in items:
        args.error = _apply(args, arg, items)

        if args.error:
            break

    return args


def _apply(args, arg, items):
    """Apply one argument. Return an error message, or None."""
    name = FLAGS.get(arg)

    if name:
        setattr(args, name, True)

        return None

    flag, equals, inline = arg.partition('=')

    if flag in CONFIG_FLAGS:
        args.config = inline if equals else next(items, '')

        return None if args.config else f'option {flag} needs a value'

    if arg.startswith('-'):
        return f'unknown option: {arg}'

    if args.command:
        return f'unexpected argument: {arg}'

    if arg not in COMMANDS:
        return f'unknown command: {arg}'

    args.command = arg

    return None
