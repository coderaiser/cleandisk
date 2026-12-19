# disc-cleaner [![PyPI version][PyPIIMGURL]][PyPIURL] [![Build Status][BuildStatusIMGURL]][BuildStatusURL] [![Coverage Status][CoverageIMGURL]][CoverageURL]

[PyPIURL]: https://pypi.org/project/disc-cleaner "PyPI"
[PyPIIMGURL]: https://img.shields.io/pypi/v/disc-cleaner.svg?style=flat
[BuildStatusURL]: https://github.com/coderaiser/disc-cleaner/actions/workflows/ci.yml "Build Status"
[BuildStatusIMGURL]: https://github.com/coderaiser/disc-cleaner/actions/workflows/ci.yml/badge.svg
[CoverageURL]: https://coveralls.io/github/coderaiser/disc-cleaner?branch=master
[CoverageIMGURL]: https://coveralls.io/repos/coderaiser/disc-cleaner/badge.svg?branch=master&service=github

Free disk space. A config file lists the paths that are safe to delete. The tool
has two modes:

1. **scan**: look at the listed paths and show what is there, change nothing
2. **clean**: remove what the scan found

The default list clears the Bun cache, removes every Node version installed by
nvm except the one in use, and clears the nvm cache.

## Install

Install it globally and run `disc-cleaner` from any directory:

```sh
uv tool install "disc-cleaner[tui]"
```

Or:

```sh
pipx install "disc-cleaner[tui]"
```

From a checkout of this repository:

```sh
uv tool install ".[tui]"
```

The `[tui]` extra adds [Textual](https://textual.textualize.io) for the full screen mode.
Without it, `scan` and `clean` still work and the tool has no dependencies.

`disc-clean` is a short alias of `disc-cleaner`. Python 3.11 or newer on Linux
or macOS.

## Usage

```sh
disc-cleaner                 # full screen mode on a terminal, plain `clean` in a pipe
disc-cleaner ui              # full screen mode
disc-cleaner scan            # what can go? delete nothing
disc-cleaner clean --dry-run # run the clean steps without deleting
disc-cleaner clean --yes     # clean without asking
disc-cleaner scan -f my.toml # use your own list
```

### `--help`

```
$ disc-cleaner --help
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
```

### `--version`

```
$ disc-cleaner --version
v0.1.0
```

### `scan`

The examples run against a sandbox that holds sparse sample files. On your
machine the sizes and paths come from your own disk. The output is the final
state of the live progress bars.

```
$ disc-cleaner scan
🔍  Scan
   ──────────────────────────────────────────────────
   📄 built-in defaults
   🍞 Bun cache                                                             7.7G
      /home/user/bun/cache
   🟢 Old Node versions                                                   872.0M
      /home/user/nvm/versions/node
      keeping v26.15.1
   📦 nvm cache                                                           931.0M
      /home/user/nvm/.cache
   ──────────────────────────────────────────────────
   💾 Can free: 9.4G in 10 files
```

### `clean --dry-run`

```
$ disc-cleaner clean --dry-run
🧹  Disk cleaner
   🔍 dry run: nothing will be deleted

🔍  Scan
   ──────────────────────────────────────────────────
   📄 built-in defaults
   🍞 Bun cache                                                             7.7G
      /home/user/bun/cache
   🟢 Old Node versions                                                   872.0M
      /home/user/nvm/versions/node
      keeping v26.15.1
   📦 nvm cache                                                           931.0M
      /home/user/nvm/.cache
   ──────────────────────────────────────────────────
   💾 Can free: 9.4G in 10 files

🍞  Step 1/3  Bun cache
   ──────────────────────────────────────────────────
   /home/user/bun/cache
   ████████████████████████████ 100.0%  done
   ✅ would free 7.7G

🟢  Step 2/3  Old Node versions
   ──────────────────────────────────────────────────
   /home/user/nvm/versions/node
   ████████████████████████████ 100.0%  done
   ✅ would free 872.0M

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

### `clean --yes`

Same steps, but the files are deleted. Without `--yes` the tool shows the scan,
then asks `Continue? [y/N]`. Any answer except `y` or `yes` cancels.

```
$ disc-cleaner clean --yes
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
usage: disc-cleaner [command] [options]
...
```

## Full screen mode

A 40 column screen in the style of the 90s system utilities: boxes, a title bar,
buttons at the bottom, no command line. It fits a phone terminal. Mouse and keyboard both work.

```sh
disc-cleaner ui
disc-cleaner ui --dry-run   # the same, but nothing is deleted
```

The flow:

1. **Start**: shows how many paths the config holds and lists them. Press `Scan`.
2. **Scan**: checks each path, one at a time, with a loader on the path it is checking. Each path
   appears as soon as it is checked. The bar splits 100% over the paths and moves as each one ends.
   `Stop` ends it, `Resume` goes on.
3. **Scan result**: the found items, each with a checkbox, a size and a file count.
4. **Confirm**: says how many items and how many bytes. It cannot be undone.
5. **Clean**: only the selected items. `[v]` done, `[*]` working, `[ ]` waiting.
6. **Done**: the freed size and the free space before and after.

| Key | Action |
|-----|--------|
| `S` | scan, or stop while it runs |
| `C` | clean the selected items (asks first) |
| `Up` `Down` or `j` `k` | move the cursor |
| `g` `G` | first row, last row |
| `Space` or `x` | select or clear a row |
| `Tab` `Shift+Tab`, `Left` `Right` or `h` `l` | move between buttons |
| `Enter` | press the focused button |
| `Esc` | stop the running scan or clean |
| `R` | resume |
| `E` `Q` `F10` | exit |
| `M` | menu (Scan, Config, Exit) |

A tap on a terminal is a mouse click: a tap on a button presses it, and a tap on a row selects or clears it.
The press counts, so it works in Termius on a phone, where the release can be lost.
The colors follow Midnight Commander: a blue panel, cyan bars, a gray window.
The first letter of every button and Menu item is red, as in the Midnight Commander menu: it is the key that presses it.
The Scan button is focused at the start, so `Enter` begins a scan.
From 80 columns the screen takes the whole width and follows a resize. Below 80 it stays 40 columns wide, centered.
The same keys work inside a window (Menu, Confirm, Config).

The screens below are real: the tool was run in a 40 column terminal (and in an 80 column one, further down) against a sandbox of sparse sample files.
A window (Confirm, Menu, Config) is drawn over the screen it opened from.

Start:

```
╔══════════════════════════════════════╗
║DISK CLEANER                          ║
║──────────────────────────────────────║
║Config: 3 paths loaded                ║
║~/.config/disc-cleaner/disk-clean.toml║
║                                      ║
║  Bun cache                           ║
║  Old Node versions                   ║
║  nvm cache                           ║
║                                      ║
║Press Scan to look for files.         ║
║Nothing is deleted until you confirm. ║
║──────────────────────────────────────║
║[ Scan ] [ Exit ]                     ║
╚══════════════════════════════════════╝
```

Scan, running:

```
╔══════════════════════════════════════╗
║SCANNING...                           ║
║──────────────────────────────────────║
║[+] Bun cache               7.7G     4║
║[.] Old Node versions      checking...║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║████████░░░░░░░░░░░░░░░░  33%         ║
║Checking 2 of 3: Old Node versions    ║
║──────────────────────────────────────║
║[ Stop ]                              ║
╚══════════════════════════════════════╝
```

Scan result:

```
╔══════════════════════════════════════╗
║SCAN RESULT                           ║
║──────────────────────────────────────║
║[X] Bun cache               7.7G     4║
║[X] Old Node versions       639M     3║
║[X] nvm cache               931M     2║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║Sel: 3   Will free: 9.2G              ║
║──────────────────────────────────────║
║[ Clean ] [ Exit ]                    ║
╚══════════════════════════════════════╝
```

Confirm:

```
╔══════════════════════════════════════╗
║SCAN RESULT                           ║
║──────────────────────────────────────║
║[X] Bun cache               7.7G     4║
║[X] Old Node versions       639M     3║
║[X] nvm cache               931M     2║
║                                      ║
╔══════════════════════════════════════╗
║CONFIRM CLEANUP                       ║
║──────────────────────────────────────║
║Remove 3 selected items?              ║
║This will free about 9.2G.            ║
║                                      ║
║This cannot be undone.                ║
║──────────────────────────────────────║
║[ Yes, clean ] [ Cancel ]             ║
╚══════════════════════════════════════╝
```

Clean, running:

```
╔══════════════════════════════════════╗
║CLEANING...                           ║
║──────────────────────────────────────║
║[*] Bun cache                  7.7G...║
║[ ] Old Node versions             639M║
║[ ] nvm cache                     931M║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║███████████████░░░░░░░░░  63%         ║
║Freed: 5.8G / 9.2G   Elapsed:0:00     ║
║──────────────────────────────────────║
║[ Stop ]                              ║
╚══════════════════════════════════════╝
```

Stopped:

```
╔══════════════════════════════════════╗
║STOPPED                               ║
║──────────────────────────────────────║
║Cleanup stopped by user               ║
║Completed: 0 of 3 items               ║
║Freed: 5.8G / 9.2G                    ║
║                                      ║
║[*] Bun cache                  7.7G...║
║[ ] Old Node versions             639M║
║[ ] nvm cache                     931M║
║                                      ║
║──────────────────────────────────────║
║[ Resume ] [ Exit ]                   ║
╚══════════════════════════════════════╝
```

Done:

```
╔══════════════════════════════════════╗
║DONE                                  ║
║──────────────────────────────────────║
║[v] Bun cache                7.7G done║
║[v] Old Node versions        639M done║
║[v] nvm cache                931M done║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║████████████████████████ 100%         ║
║Freed: 9.2G   Free: 12.3G->21.5G      ║
║──────────────────────────────────────║
║[ Scan again ] [ Exit ]               ║
╚══════════════════════════════════════╝
```

Menu (`M`):

```
╔══════════════════════════════════════╗
║DONE                                  ║
║──────────────────────────────────────║
║[v] Bun cache                7.7G done║
║[v] Old Node versions        639M done║
║[v] nvm cache                931M done║
║                                      ║
║                                      ║
╔══════════════════════════════════════╗
║MENU                                  ║
║──────────────────────────────────────║
║ Scan                                 ║
║ Config                               ║
║ Exit                                 ║
╚══════════════════════════════════════╝
║[ Scan again ] [ Exit ]               ║
╚══════════════════════════════════════╝
```

### Wide screen

From 80 columns the screen takes the whole width. The rows, the bar and the rules stretch,
and the start screen says what each path is. These are 80 columns:

Start:

```
╔══════════════════════════════════════════════════════════════════════════════╗
║DISK CLEANER                                                                  ║
║──────────────────────────────────────────────────────────────────────────────║
║Config: 3 paths loaded                                                        ║
║~/.config/disc-cleaner/disk-clean.toml                                        ║
║                                                                              ║
║  Bun cache          Packages Bun downloaded. Bun downloads them again when n…║
║  Old Node versions  Node versions installed by nvm, except the one in use.   ║
║  nvm cache          Archives and sources nvm downloaded.                     ║
║                                                                              ║
║Press Scan to look for files.                                                 ║
║Nothing is deleted until you confirm.                                         ║
║──────────────────────────────────────────────────────────────────────────────║
║[ Scan ] [ Exit ]                                                             ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

Scan, running:

```
╔══════════════════════════════════════════════════════════════════════════════╗
║SCANNING...                                                                   ║
║──────────────────────────────────────────────────────────────────────────────║
║[+] Bun cache                                                       7.7G     4║
║[o] Old Node versions                                              checking...║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║──────────────────────────────────────────────────────────────────────────────║
║█████████████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  33%         ║
║Checking 2 of 3: Old Node versions                                            ║
║──────────────────────────────────────────────────────────────────────────────║
║[ Stop ]                                                                      ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

Scan result:

```
╔══════════════════════════════════════════════════════════════════════════════╗
║SCAN RESULT                                                                   ║
║──────────────────────────────────────────────────────────────────────────────║
║[X] Bun cache                                                       7.7G     4║
║[X] Old Node versions                                               639M     3║
║[X] nvm cache                                                       931M     2║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║──────────────────────────────────────────────────────────────────────────────║
║Sel: 3   Will free: 9.2G                                                      ║
║──────────────────────────────────────────────────────────────────────────────║
║[ Clean ] [ Exit ]                                                            ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

## Config

The paths come from a TOML file. The tool looks for it in this order:

1. `--config FILE`
2. `$XDG_CONFIG_HOME/disc-cleaner/disk-clean.toml`, or `~/.config/disc-cleaner/disk-clean.toml`
3. the built-in list below

A `disk-clean.toml` in the current directory is never used. A cleaner must not
run a list of deletions that came with a project.

```toml
# disk-clean.toml: the paths disc-cleaner may delete.
#
# Every [[target]] is a directory. The tool removes what is INSIDE it and keeps
# the directory. Put only caches and other reproducible data here.
#
#   id           unique name, used by the tool to select a target
#   title        name on screen
#   path         one path, or a list of candidates: the first existing one is used
#                supports ~, $NAME and ${NAME}; a candidate with an unset variable is skipped
#   keep         names inside the directory that must stay
#                "{node_version}" is the version `node -v` prints; the target is
#                blocked when it is not found inside the directory
#   icon         short mark for the plain CLI (optional)
#   description  one line shown by the tool (optional)
#
# A typo in a key is an error. The tool never ignores a key it does not know.
#
# To use your own list, save it as ~/.config/disc-cleaner/disk-clean.toml
# or pass --config FILE.

[[target]]
id = "bun-cache"
title = "Bun cache"
icon = "🍞"
description = "Packages Bun downloaded. Bun downloads them again when needed."
path = [
    "$BUN_INSTALL_CACHE_DIR",
    "$BUN_INSTALL/install/cache",
    "~/.bun/install/cache",
    "~/.local/share/bun/install/cache",
]

[[target]]
id = "node-versions"
title = "Old Node versions"
icon = "🟢"
description = "Node versions installed by nvm, except the one in use."
path = ["$NVM_DIR/versions/node", "~/.nvm/versions/node"]
keep = ["{node_version}"]

[[target]]
id = "nvm-cache"
title = "nvm cache"
icon = "📦"
description = "Archives and sources nvm downloaded."
path = ["$NVM_DIR/.cache", "~/.nvm/.cache"]
```

Rules the tool enforces:

- Every `[[target]]` is a directory. The tool removes what is **inside** it and keeps the directory.
- A typo in a key is an error. A key the tool does not know is never ignored.
- A relative path, an unset variable or `~user` is never used.
- The filesystem root, the home directory and every parent of it are blocked.
- `keep = ["{node_version}"]` must name a directory that exists in the target.
  If `node -v` shows a version that nvm did not install, the target is blocked and nothing in it is deleted.
- A blocked target is skipped, the other targets run, and the exit code is `1`.
- A missing path is skipped. It is not an error.
- Symlinks are removed, never followed.

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | cleaned, cancelled, scanned, or a dry run |
| `1` | a target is blocked, or an entry could not be removed |
| `2` | unknown option or command |
| `3` | the config cannot be read or is not valid |
| `130` | stopped with `Ctrl+C` |

## Environment

| Variable | Meaning |
|----------|---------|
| `XDG_CONFIG_HOME` | where the user config lives |
| `NO_COLOR` | turn colors and the live bar off |
| `COLUMNS` | the output fits this width, down to 20 columns |

The built-in config also reads `NVM_DIR`, `BUN_INSTALL_CACHE_DIR` and `BUN_INSTALL`.
In a pipe or a log file there is no live bar. The tool prints one line for every
10 percent of progress.

## Architecture

The code is split in layers. A layer imports only the layers below it.
A spec (`boundaries.spec.py`) reads the imports and fails the build when a layer breaks the rule.

```
disc_cleaner/
  core/   logic: config, expand, scan, clean, sizes, variables. No output, no terminal.
  cli/    plain text view of core: args, console, report, commands.
  tui/    full screen view of core, in three layers:
            state.py    the session: scan, select, clean, stop, resume (no text, no toolkit)
            view.py     session -> title, 38 column lines, buttons (pure functions)
            app.py      Textual: draws a View, passes input to the session
  system.py, __main__.py   wire the layers together.
```

`core` does not print, read the keyboard, or know that a screen exists.
A view only calls `scan()` and `clean()` and draws what they return.
The full screen view never imports the plain text view, and only `tui/app.py` imports Textual.
Textual is an optional extra, imported when you open the full screen mode.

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
