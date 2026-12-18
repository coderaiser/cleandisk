import sys

from disc_cleaner import __version__, exit_codes
from disc_cleaner.cli.args import USAGE, parse_args
from disc_cleaner.cli.commands import COMMANDS
from disc_cleaner.cli.console import Ui, use_color
from disc_cleaner.core.config import ConfigError, load_config
from disc_cleaner.system import System

SYSTEM = System()


def main(argv=None, *, system=SYSTEM):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    ui = Ui(system.stream, color=use_color(system.stream, system.env))

    if args.error:
        ui.write(ui.red(f'❌ {args.error}'))
        ui.write(USAGE.rstrip('\n'))

        return exit_codes.INVALID_OPTION

    if args.help:
        ui.write(USAGE.rstrip('\n'))

        return exit_codes.OK

    if args.version:
        ui.write(f'v{__version__}')

        return exit_codes.OK

    try:
        config, source = load_config(args.config, system.env, system.home)

        return COMMANDS[args.mode](args, ui, config, source, system)
    except ConfigError as error:
        ui.write(ui.red(f'❌ config: {error}'))

        return exit_codes.CONFIG
    except KeyboardInterrupt:
        ui.write(ui.yellow('\n⏹️  interrupted'))

        return exit_codes.INTERRUPTED


if __name__ == '__main__':
    sys.exit(main())
