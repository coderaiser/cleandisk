"""The two plain text commands. They connect core to the console."""

import time

from disc_cleaner import exit_codes
from disc_cleaner.cli.report import Look, show_clean, show_list, show_scan, show_scan_json
from disc_cleaner.core.scan import scan
from disc_cleaner.core.sizes import human

YES = ('y', 'yes')


def _look(args, system):
    return Look(system.home, verbose=args.verbose, show_all=args.show_all)


def scan_command(args, ui, config, source, system):
    result = scan(config, system.env, system.home, system.variables)

    if args.json:
        show_scan_json(ui, result, source)
    else:
        show_scan(ui, result, source, _look(args, system))

    return exit_codes.FAIL if result.blocked else exit_codes.OK


def _confirm(ask, size):
    try:
        answer = ask(f'Free {human(size)}? [y/N] ')
    except EOFError:
        answer = ''

    return answer.strip().lower() in YES


def _footer(ui, started, free_before, free_after):
    ui.write(ui.dim(f'done in {time.monotonic() - started:.1f}s'))
    ui.write(ui.dim(f'free space  {human(free_before)} → {human(free_after)}'))


def clean_command(args, ui, config, source, system):
    result = scan(config, system.env, system.home, system.variables)
    look = _look(args, system)

    if not result.size:
        show_scan(ui, result, source, look)

        return exit_codes.FAIL if result.blocked else exit_codes.OK

    if not (args.yes or args.dry_run):
        show_list(ui, result, look)

        if not _confirm(system.ask, result.size):
            ui.write(ui.dim('cancelled'))

            return exit_codes.OK

    free_before = system.free(system.home) if args.verbose else 0
    started = time.monotonic()
    _freed, failed = show_clean(ui, result, look, dry=args.dry_run, remove=system.remove)

    if args.verbose:
        _footer(ui, started, free_before, system.free(system.home))

    return exit_codes.FAIL if failed or result.blocked else exit_codes.OK


COMMANDS = {'scan': scan_command, 'clean': clean_command}
