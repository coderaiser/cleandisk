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
disc-cleaner scan -v         # the same with paths, what stays and the config
disc-cleaner scan --json     # the same as data, for scripts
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
  -v, --verbose      add paths, what stays, time and free space
  -a, --all          also list targets with nothing to free
      --json         print the scan as JSON (scan only)
  -h, --help         print this help
  -c, --version      print the version
```

### `scan`

The examples run against a sandbox that holds sparse sample files. On your
machine the sizes and paths come from your own disk.

One line per target and a total. Nothing else:

```
$ disc-cleaner scan
Bun cache            7.7G
Old Node versions  872.0M
nvm cache          931.0M
total                9.5G  10 files
```

- The names are on the left, the sizes line up on the right.
- A target with nothing to free (`0B`) or with a missing path is not listed. `--all` lists it.
- A blocked target is always listed, in red on a terminal, with the reason. The exit code is `1`.
- A line never wraps: a long name is cut to the width of the terminal (`COLUMNS`).

`-v` (`--verbose`) adds the path of every target, what stays, and the config.
`~` is the home directory. A path that does not fit loses its start, not its middle,
because the end of a path is the part you look at:

```
$ disc-cleaner scan -v
Bun cache            7.7G  ~/bun/cache
Old Node versions  872.0M  ~/nvm/versions/node  keep v26.15.1
nvm cache          931.0M  ~/nvm/.cache
total                9.5G  10 files
config: built-in defaults
```

`--all` lists the targets with nothing to free. Here the nvm cache is empty,
so without `--all` its line is not there:

```
$ disc-cleaner scan
Bun cache            7.7G
Old Node versions  872.0M
total                8.6G  8 files
```

```
$ disc-cleaner scan --all
Bun cache            7.7G
Old Node versions  872.0M
nvm cache              0B
total                8.6G  8 files
```

`--json` prints the scan as data for scripts and nothing else. It works with `scan` only.
`status` is `ok`, `missing` or `blocked`. `path` is `null` when the path cannot be resolved.
`size` is in bytes:

```
$ disc-cleaner scan --json
{
  "config": "built-in defaults",
  "size": 10157555712,
  "count": 10,
  "targets": [
    {
      "id": "bun-cache",
      "title": "Bun cache",
      "status": "ok",
      "reason": "",
      "path": "/home/user/bun/cache",
      "size": 8266973184,
      "count": 4,
      "kept": []
    },
    {
      "id": "node-versions",
      "title": "Old Node versions",
      "status": "ok",
      "reason": "",
      "path": "/home/user/nvm/versions/node",
      "size": 914358272,
      "count": 4,
      "kept": [
        "v26.15.1"
      ]
    },
    {
      "id": "nvm-cache",
      "title": "nvm cache",
      "status": "ok",
      "reason": "",
      "path": "/home/user/nvm/.cache",
      "size": 976224256,
      "count": 2,
      "kept": []
    }
  ]
}
```

### `clean`

One line per target, then the total. On a terminal a progress bar runs while a
target is being cleaned, and its result line takes its place. In a pipe or a log
file there is no progress output at all.

`--dry-run` runs the same steps and deletes nothing:

```
$ disc-cleaner clean --dry-run
Bun cache            7.7G  would free
Old Node versions  872.0M  would free
nvm cache          931.0M  would free
would free           9.5G
```

Without `--yes` the tool lists what it found and asks one line. Any answer except
`y` or `yes` cancels:

```
$ disc-cleaner clean
Bun cache            7.7G
Old Node versions  872.0M
nvm cache          931.0M
Free 9.5G? [y/N] y
Bun cache            7.7G  freed
Old Node versions  872.0M  freed
nvm cache          931.0M  freed
freed                9.5G
```

`--yes` skips the question. `-v` adds the paths, the time, and the free space before and after:

```
$ disc-cleaner clean --yes -v
Bun cache            7.7G  freed  ~/bun/cache
Old Node versions  872.0M  freed  ~/nvm/versions/node  keep v26.15.1
nvm cache          931.0M  freed  ~/nvm/.cache
freed                9.5G
done in 0.0s
free space  9.9G → 9.9G
```

The sandbox files are sparse, so the free space does not change in this example.
On a real disk the second number is larger.

When there is nothing to free, `clean` prints `total  0B  0 files` and does not ask.

### Unknown option

```
$ disc-cleaner --nope
error: unknown option: --nope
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
2. **Scan**: checks each path, one at a time, the one it is checking is marked `[*]`. Each path
   appears as soon as it is checked. The bar splits 100% over the paths and moves as each one ends.
   `Stop` ends it, `Resume` goes on.
3. **Scan result**: the found items, each with a checkbox, a size and a file count.
   `Clean` removes the selected ones, `Rescan` checks every path again, `Exit` asks first.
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
| `R` | resume a stopped scan or clean, or rescan on the result screen |
| `E` `Q` `F10` | exit (asks `Yes, exit` or `Cancel` first) |
| `M` | menu (Scan, Config, Exit) |

A tap on a terminal is a mouse click: a tap on a button presses it, and a tap on a row selects or clears it.
The press counts, so it works in Termius on a phone, where the release can be lost.
The colors follow Midnight Commander: a blue panel, cyan bars, a gray window.
The first letter of every button and Menu item is red, as in the Midnight Commander menu: it is the key that presses it.
The Scan button is focused at the start, so `Enter` begins a scan.
From 80 columns the screen takes the whole width and follows a resize. Below 80 it stays 40 columns wide, centered. The screen fills the terminal height, so nothing jumps when the bar or a new screen appears.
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
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║                                      ║
║                                      ║
║                                      ║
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
║[*] Old Node versions      checking...║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║████████░░░░░░░░░░░░░░░░  33%         ║
║Checking 2 of 3: Old Node versions    ║
║                                      ║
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
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║Sel: 3   Will free: 9.2G              ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║[ Clean ] [ Rescan ] [ Exit ]         ║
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
║──────────────────────────────────────║
║Sel: 3   Will free: 9.2G              ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║[ Clean ] [ Rescan ] [ Exit ]         ║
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
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║███████████████░░░░░░░░░  63%         ║
║Freed: 5.8G / 9.2G   Elapsed:0:00     ║
║                                      ║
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
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║                                      ║
║                                      ║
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
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║                                      ║
║──────────────────────────────────────║
║████████████████████████ 100%         ║
║Freed: 9.2G   Free: 12.3G->21.5G      ║
║                                      ║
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
║                                      ║
║                                      ║
║──────────────────────────────────────║
║████████████████████████ 100%         ║
║Freed: 9.2G   Free: 12.3G->21.5G      ║
║                                      ║
║──────────────────────────────────────║
║[ Scan again ] [ Exit ]               ║
╚══════════════════════════════════════╝
```

Exit asks first (`Q`, `E`, `F10` or the Exit button):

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
║EXIT                                  ║
║──────────────────────────────────────║
║Exit Disk Cleaner?                    ║
║──────────────────────────────────────║
║[ Yes, exit ] [ Cancel ]              ║
╚══════════════════════════════════════╝
║                                      ║
║                                      ║
║──────────────────────────────────────║
║████████████████████████ 100%         ║
║Freed: 9.2G   Free: 12.3G->21.5G      ║
║                                      ║
║──────────────────────────────────────║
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
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║──────────────────────────────────────────────────────────────────────────────║
║                                                                              ║
║                                                                              ║
║                                                                              ║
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
║[*] Old Node versions                                              checking...║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║──────────────────────────────────────────────────────────────────────────────║
║█████████████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  33%         ║
║Checking 2 of 3: Old Node versions                                            ║
║                                                                              ║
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
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║                                                                              ║
║──────────────────────────────────────────────────────────────────────────────║
║Sel: 3   Will free: 9.2G                                                      ║
║                                                                              ║
║                                                                              ║
║──────────────────────────────────────────────────────────────────────────────║
║[ Clean ] [ Rescan ] [ Exit ]                                                 ║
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

[[target]]
id = "npm-cache"
title = "npm cache"
icon = "📦"
description = "Packages npm downloaded. npm downloads them again when needed."
path = ["$npm_config_cache/_cacache", "~/.npm/_cacache"]

[[target]]
id = "pip-cache"
title = "pip cache"
icon = "🐍"
description = "Wheels and sources pip downloaded."
path = ["$PIP_CACHE_DIR", "~/.cache/pip"]

[[target]]
id = "uv-cache"
title = "uv cache"
icon = "⚡"
description = "Packages uv downloaded. uv downloads them again when needed."
path = ["$UV_CACHE_DIR", "~/.cache/uv"]

[[target]]
id = "go-build"
title = "Go build cache"
icon = "🐹"
description = "Compiled Go packages. Go rebuilds them when needed."
path = ["$GOCACHE", "~/.cache/go-build"]

[[target]]
id = "playwright"
title = "Playwright browsers"
icon = "🎭"
description = "Browsers Playwright downloaded. Playwright downloads them again when needed."
path = ["$PLAYWRIGHT_BROWSERS_PATH", "~/.cache/ms-playwright"]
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
| `2` | unknown option or command, or `--json` without `scan` |
| `3` | the config cannot be read or is not valid |
| `130` | stopped with `Ctrl+C` |

## Environment

| Variable | Meaning |
|----------|---------|
| `XDG_CONFIG_HOME` | where the user config lives |
| `NO_COLOR` | turn colors and the progress bar off |
| `COLUMNS` | the output fits this width, down to 20 columns |

The built-in config also reads `NVM_DIR`, `BUN_INSTALL_CACHE_DIR` and `BUN_INSTALL`.
In a pipe or a log file there are no colors and no progress bar: the output is the
lines of the report and nothing else.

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
