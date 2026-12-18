"""Plain text report of a scan and of a clean. A view: it only prints core results."""

from disc_cleaner.cli.console import short
from disc_cleaner.core.clean import clean, remove_path
from disc_cleaner.core.scan import BLOCKED, MISSING
from disc_cleaner.core.sizes import human

STATUS_ICON = {MISSING: '⚠️ ', BLOCKED: '⛔'}


def _icon(item):
    return item.target.icon if item.ok else STATUS_ICON[item.status]


def _paint(ui, item, text):
    return ui.red(text) if item.status == BLOCKED else ui.yellow(text)


def show_scan(ui, result, source):
    ui.header('🔍', 'Scan')
    ui.write(ui.dim(f'   📄 {short(source, ui.columns() - 8)}'))

    for item in result.targets:
        _row(ui, item)

    ui.write(ui.dim('   ' + '─' * min(50, ui.columns() - 4)))
    ui.write(f'   💾 Can free: {ui.bold(human(result.size))} in {result.count} files')


def _row(ui, item):
    size = human(item.size) if item.ok else item.status
    room = ui.columns() - 1 - 4 - len(size)
    label = short(f'{_icon(item)} {item.target.title}', room)
    ui.write(f'   {label.ljust(room)} {ui.dim(size)}')

    if item.path:
        ui.write(ui.dim(f'      {short(item.path, ui.columns() - 7)}'))

    if item.kept:
        ui.write(f'      keeping {ui.bold(", ".join(item.kept))}')

    if item.reason:
        ui.write(_paint(ui, item, f'      {item.reason}'))


def _progress(ui):
    def progress(_target_scan, entry, done, total):
        if entry is None:
            ui.bar(1, 'done')
            ui.end_bar()

            return

        ui.bar(done / total if total else 1, entry.path.name)

    return progress


def show_clean(ui, result, *, dry, remove=remove_path):
    """Clean every ok target, one step each. Return (bytes freed, failed entries)."""
    verb = 'would free' if dry else 'freed'
    freed = 0
    failed = []

    for number, item in enumerate(result.targets, 1):
        ui.header(_icon(item), f'Step {number}/{len(result.targets)}  {item.target.title}')

        if not item.ok:
            ui.write(_paint(ui, item, f'   {item.reason}, skipping'))
            continue

        ui.write(ui.dim(f'   {short(item.path, ui.columns() - 4)}'))
        outcome = clean(
            result, ids={item.target.id}, dry=dry, remove=remove, progress=_progress(ui)
        )
        ui.write(f'   {ui.green("✅")} {verb} {ui.bold(human(outcome.freed))}')

        for entry in outcome.failed:
            ui.write(ui.red(f'   ❌ could not remove {entry.path.name}'))

        freed += outcome.freed
        failed += outcome.failed

    return freed, failed
