import sys

from disc_cleaner import __version__, exit_codes
from disc_cleaner.cli.args import USAGE, parse_args
from disc_cleaner.cli.commands import COMMANDS as PLAIN_COMMANDS
from disc_cleaner.cli.console import Ui, columns, use_color
from disc_cleaner.core.config import ConfigError, load_config
from disc_cleaner.system import System

SYSTEM = System()
NEEDS_TEXTUAL = (
    'error: the full screen mode needs Textual. Install it: pip install "disc-cleaner[tui]"'
)


def ui_command(args, ui, config, source, system):
    """Open the full screen app. Textual is optional, so it is imported here."""
    try:
        from disc_cleaner.tui.app import DiskCleanerApp  # noqa: PLC0415 - optional dependency
        from disc_cleaner.tui.state import Session  # noqa: PLC0415
    except ImportError:
        ui.write(ui.red(NEEDS_TEXTUAL))

        return exit_codes.FAIL

    session = Session(config, source, system, dry=args.dry_run)
    system.run_app(DiskCleanerApp(session))

    return exit_codes.OK


COMMANDS = {**PLAIN_COMMANDS, 'ui': ui_command}


def main(argv=None, *, system=SYSTEM):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    ui = Ui(
        system.stream, color=use_color(system.stream, system.env), columns=system.columns or columns
    )

    if args.error:
        ui.write(ui.red(f'error: {args.error}'))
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

        command = args.command or ('ui' if system.interactive else 'clean')

        return COMMANDS[command](args, ui, config, source, system)
    except ConfigError as error:
        ui.write(ui.red(f'error: config: {error}'))

        return exit_codes.CONFIG
    except KeyboardInterrupt:
        ui.write(ui.yellow('\ninterrupted'))

        return exit_codes.INTERRUPTED


if __name__ == '__main__':
    sys.exit(main())
