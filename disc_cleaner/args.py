from dataclasses import dataclass

USAGE = """\
usage: disc-cleaner [options]

Free disk space: clear the Bun cache, remove old Node versions,
clear the nvm cache. The current Node version is always kept.

options:
  -n, --dry-run   show what would be freed, delete nothing
  -y, --yes       do not ask for confirmation
  -h, --help      print this help
  -c, --version   print the version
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


@dataclass
class Args:
    help: bool = False
    version: bool = False
    dry_run: bool = False
    yes: bool = False
    unknown: str | None = None


def parse_args(argv):
    args = Args()

    for arg in argv:
        name = FLAGS.get(arg)

        if name is None:
            args.unknown = arg
            break

        setattr(args, name, True)

    return args
