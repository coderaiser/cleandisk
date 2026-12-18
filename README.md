# disc-cleaner [![PyPI version][PyPIIMGURL]][PyPIURL] [![Build Status][BuildStatusIMGURL]][BuildStatusURL] [![Coverage Status][CoverageIMGURL]][CoverageURL]

[PyPIURL]: https://pypi.org/project/disc-cleaner "PyPI"
[PyPIIMGURL]: https://img.shields.io/pypi/v/disc-cleaner.svg?style=flat
[BuildStatusURL]: https://github.com/coderaiser/disc-cleaner/actions/workflows/ci.yml "Build Status"
[BuildStatusIMGURL]: https://github.com/coderaiser/disc-cleaner/actions/workflows/ci.yml/badge.svg
[CoverageURL]: https://coveralls.io/github/coderaiser/disc-cleaner?branch=master
[CoverageIMGURL]: https://coveralls.io/repos/coderaiser/disc-cleaner/badge.svg?branch=master&service=github

Free disk space in three steps, with a progress bar for each:

1. 🍞 clear the Bun cache
2. 🟢 remove every Node version installed by nvm, except the current one
3. 📦 clear the nvm cache

Nothing else is touched. Every item is a cache or a reproducible download.

## Install

Install it globally and run `disc-cleaner` from any directory:

```sh
uv tool install disc-cleaner
```

Or:

```sh
pipx install disc-cleaner
```

From a checkout of this repository:

```sh
uv tool install .
```

`disc-clean` is a short alias of `disc-cleaner`. Python 3.11 or newer. No dependencies.

## Usage

```sh
disc-cleaner --dry-run   # look first, delete nothing
disc-cleaner             # list what will go, ask, then clean
disc-cleaner --yes       # clean without asking
```

### `--help`

```
$ disc-cleaner --help
usage: disc-cleaner [options]

Free disk space: clear the Bun cache, remove old Node versions,
clear the nvm cache. The current Node version is always kept.

options:
  -n, --dry-run   show what would be freed, delete nothing
  -y, --yes       do not ask for confirmation
  -h, --help      print this help
  -c, --version   print the version
```

### `--version`

```
$ disc-cleaner --version
v0.1.0
```

### `--dry-run`

The example runs against a sandbox that holds sparse sample files. On your
machine the sizes and paths come from your own caches. The output is the final
state of the live progress bars.

```
$ disc-cleaner --dry-run
🧹  Disk cleaner
   🔍 dry run: nothing will be deleted

   This will remove:
   🍞 Bun cache
      /home/user/bun/cache
   🟢 Node except v26.15.1
   📦 nvm cache
      /home/user/nvm/.cache

🍞  Step 1/3  Bun cache
   ──────────────────────────────────────────────────
   /home/user/bun/cache
   ████████████████████████████ 100.0%  done
   ✅ would free 7.7G

🟢  Step 2/3  Old Node versions
   ──────────────────────────────────────────────────
   📌 keeping current: v26.15.1
   🗑️  v22.23.3     201.0M
   🗑️  v24.21.0     205.0M
   🗑️  v26.14.0     233.0M
   🗑️  v26.15.0     233.0M
   ████████████████████████████ 100.0%  done
   ✅ would free 872.0M from 4 versions

📦  Step 3/3  nvm cache
   ──────────────────────────────────────────────────
   /home/user/nvm/.cache
   ████████████████████████████ 100.0%  done
   ✅ would free 931.0M

──────────────────────────────────────────────────────
🎉  Done in 0.0s
   💾 Would free: 9.4G
   📊 Free space: 12.3G → 12.3G
```

### `--yes`

Same steps, but the files are deleted. Without `--yes` the tool lists what it
will remove, then asks `Continue? [y/N]`. Any answer except `y` or `yes` cancels.

```
$ disc-cleaner --yes
...
🎉  Done in 0.0s
   💾 Freed: 9.4G
   📊 Free space: 12.3G → 12.3G
```

The sandbox files are sparse, so the free space does not change in this example.
On a real disk the second number is larger.

### Unknown option

```
$ disc-cleaner --nope
❌ unknown option: --nope
usage: disc-cleaner [options]
...
```

The exit code is `2`.

## Safety

- The current Node version is the one `node -v` prints. It is always kept.
- If nvm has a `versions/node` directory and the current version cannot be
  detected, for example outside an `nvm use` shell, the tool deletes nothing and
  exits with `1`.
- `--dry-run` never deletes anything.
- Symlinks are removed, never followed.
- A missing directory is skipped with a warning.

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | cleaned, cancelled, or a dry run |
| `1` | the current Node version cannot be detected |
| `2` | unknown option |
| `130` | stopped with `Ctrl+C` |

## Where it looks

| Variable | Default | Meaning |
|----------|---------|---------|
| `NVM_DIR` | `~/.nvm` | holds `versions/node` and `.cache` |
| `BUN_INSTALL_CACHE_DIR` | unset | Bun cache directory, wins over `BUN_INSTALL` |
| `BUN_INSTALL` | unset | the Bun cache is `$BUN_INSTALL/install/cache` |
| `NO_COLOR` | unset | turn colors and the live bar off |
| `COLUMNS` | terminal width | the output fits this width, down to 20 columns |

Without the Bun variables the cache is `~/.bun/install/cache`, or
`~/.local/share/bun/install/cache` when only that one exists.

In a pipe or a log file there is no live bar. The tool prints one line for every
10 percent of progress.

## Development

Install the dependencies with `uv sync`.

Run every task with [Poe the Poet](https://poethepoet.natn.io): `uv run poe <task>`.

| Task | Action |
|------|--------|
| `poe test` | run all specs once |
| `poe test:no-worker` | run all specs in the main process |
| `poe coverage` | run specs with coverage, fail below 100% |
| `poe types` | check types for the project and the public API |
| `poe lint` | check style and errors with splin and ruff, change no file |
| `poe fix:lint` | fix errors, format the code |
| `poe patch` | check, then release a patch version |
| `poe minor` | check, then release a minor version |
| `poe major` | check, then release a major version |

The code is written test first: every module has a `*.spec.py` next to it, run by
[tapify](https://github.com/coderaiser/tapify). The specs never touch your real
caches, they work in temporary directories.

A release task runs the checks, then bumps the version,
updates `CHANGELOG.md`, builds, commits, tags `vMAJOR.MINOR.PATCH`, and pushes.
The tag starts the `Release` workflow. The workflow publishes to PyPI
([Trusted Publishing](https://docs.pypi.org/trusted-publishers/)) and creates
the GitHub Release from the changelog entry.

Commit messages use `<type>: <scope>: <message>`. Types: `feature`, `fix`,
`performance`, `refactor`, `documentation`, `test`, `chore`.

# License

MIT
