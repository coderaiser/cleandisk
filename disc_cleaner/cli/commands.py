"""The two plain text commands. They connect core to the console."""

import time

from disc_cleaner import exit_codes
from disc_cleaner.cli.report import show_clean, show_scan
from disc_cleaner.core.scan import scan
from disc_cleaner.core.sizes import human

YES = ('y', 'yes')


def scan_command(_args, ui, config, source, system):
    result = scan(config, system.env, system.home, system.variables)
    show_scan(ui, result, source)

    return exit_codes.FAIL if result.blocked else exit_codes.OK


def _confirm(ui, ask):
    try:
        answer = ask(f'\n   {ui.yellow("❓ Continue? [y/N] ")}')
    except EOFError:
        answer = ''

    return answer.strip().lower() in YES


def clean_command(args, ui, config, source, system):
    result = scan(config, system.env, system.home, system.variables)
    ui.write(ui.bold('\n🧹  Disk cleaner'))

    if args.dry_run:
        ui.write(ui.yellow('   🔍 dry run: nothing will be deleted'))

    free_before = system.free(system.home)
    show_scan(ui, result, source)

    if not (args.yes or args.dry_run) and not _confirm(ui, system.ask):
        ui.write(ui.dim('   👋 cancelled'))

        return exit_codes.OK

    started = time.monotonic()
    freed, failed = show_clean(ui, result, dry=args.dry_run, remove=system.remove)
    verb = 'Would free' if args.dry_run else 'Freed'
    free_after = system.free(system.home)
    ui.write(f'\n{ui.dim("─" * min(54, ui.columns() - 1))}')
    ui.write(f'🎉  {ui.bold("Done")} in {time.monotonic() - started:.1f}s')
    ui.write(f'   💾 {verb}: {ui.green(ui.bold(human(freed)))}')
    ui.write(f'   📊 Free space: {human(free_before)} → {ui.bold(human(free_after))}\n')

    return exit_codes.FAIL if failed or result.blocked else exit_codes.OK


COMMANDS = {'scan': scan_command, 'clean': clean_command}
