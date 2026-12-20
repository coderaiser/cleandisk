import sys

from cleandisk import __version__, exit_codes
from cleandisk.cli.args import USAGE, parse_args
from cleandisk.cli.commands import COMMANDS as PLAIN_COMMANDS
from cleandisk.cli.console import Ui, columns, use_color
from cleandisk.core.config import ConfigError, load_config
from cleandisk.system import System

SYSTEM = System()


def ui_command(args, _ui, config, source, system):
    """Open the full screen app. Textual loads slowly, so only this command imports it."""
    from cleandisk.tui.app import CleandiskApp  # noqa: PLC0415
    from cleandisk.tui.state import Session  # noqa: PLC0415

    session = Session(config, source, system, dry=args.dry_run)
    session.version = f'v{__version__}'
    system.run_app(CleandiskApp(session))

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
