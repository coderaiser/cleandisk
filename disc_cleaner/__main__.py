import sys
import time

from disc_cleaner import __version__, exit_codes
from disc_cleaner.args import USAGE, parse_args
from disc_cleaner.locations import find_locations
from disc_cleaner.sizes import human
from disc_cleaner.steps import step_bun, step_node, step_nvm_cache
from disc_cleaner.system import System
from disc_cleaner.ui import Ui, use_color

YES = ('y', 'yes')


SYSTEM = System()


def main(argv=None, *, system=SYSTEM):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    ui = Ui(system.stream, color=use_color(system.stream, system.env))

    if args.unknown:
        ui.write(ui.red(f'❌ unknown option: {args.unknown}'))
        ui.write(USAGE.rstrip('\n'))

        return exit_codes.INVALID_OPTION

    if args.help:
        ui.write(USAGE.rstrip('\n'))

        return exit_codes.OK

    if args.version:
        ui.write(f'v{__version__}')

        return exit_codes.OK

    try:
        return _clean(args, ui, find_locations(system.env, system.home), system)
    except KeyboardInterrupt:
        ui.write(ui.yellow('\n⏹️  interrupted'))

        return exit_codes.INTERRUPTED


def _confirm(ui, ask):
    try:
        answer = ask(f'\n   {ui.yellow("❓ Continue? [y/N] ")}')
    except EOFError:
        answer = ''

    return answer.strip().lower() in YES


def _clean(args, ui, locations, system):
    current = None

    if locations.node_versions.is_dir():
        current = system.node_version(locations.node_versions)

        if not current:
            ui.write(
                ui.red(
                    '❌ Cannot detect the current nvm Node version '
                    '(run `nvm use` first). Nothing was deleted.',
                ),
            )

            return exit_codes.FAIL

    ui.write(ui.bold('\n🧹  Disk cleaner'))

    if args.dry_run:
        ui.write(ui.yellow('   🔍 dry run: nothing will be deleted'))

    free_before = system.free(system.home)
    ui.write(f'\n   {ui.cyan("This will remove:")}')
    ui.write('   🍞 Bun cache')
    ui.write(ui.dim(f'      {locations.bun_cache}'))
    ui.write(f'   🟢 Node except {ui.bold(current or "nothing")}')
    ui.write('   📦 nvm cache')
    ui.write(ui.dim(f'      {locations.nvm_cache}'))

    if not (args.yes or args.dry_run) and not _confirm(ui, system.ask):
        ui.write(ui.dim('   👋 cancelled'))

        return exit_codes.OK

    started = time.monotonic()
    freed = step_bun(locations, ui, dry=args.dry_run)
    freed += step_node(locations, ui, current, dry=args.dry_run)
    freed += step_nvm_cache(locations, ui, dry=args.dry_run)

    ui.write(f'\n{ui.dim("─" * min(54, ui.columns() - 1))}')
    ui.write(f'🎉  {ui.bold("Done")} in {time.monotonic() - started:.1f}s')
    verb = 'Would free' if args.dry_run else 'Freed'
    free_after = system.free(system.home)
    ui.write(f'   💾 {verb}: {ui.green(ui.bold(human(freed)))}')
    ui.write(f'   📊 Free space: {human(free_before)} → {ui.bold(human(free_after))}\n')

    return exit_codes.OK


if __name__ == '__main__':
    sys.exit(main())
