# cleandisk [![PyPI version][PyPIIMGURL]][PyPIURL] [![Build Status][BuildStatusIMGURL]][BuildStatusURL] [![Coverage Status][CoverageIMGURL]][CoverageURL]

[PyPIURL]: https://pypi.org/project/cleandisk "PyPI"
[PyPIIMGURL]: https://img.shields.io/pypi/v/cleandisk.svg?style=flat
[BuildStatusURL]: https://github.com/coderaiser/cleandisk/actions/workflows/ci.yml "Build Status"
[BuildStatusIMGURL]: https://github.com/coderaiser/cleandisk/actions/workflows/ci.yml/badge.svg
[CoverageURL]: https://coveralls.io/github/coderaiser/cleandisk?branch=master
[CoverageIMGURL]: https://coveralls.io/repos/coderaiser/cleandisk/badge.svg?branch=master&service=github

Free disk space.

<img width="324" height="357" alt="image" src="https://github.com/user-attachments/assets/1ced69f7-8b76-4935-91be-2f63969379f4" />

`cleandisk` has two modes:

1. **scan**: look at the listed paths and show what is there, change nothing
2. **clean**: remove what the scan found

The default list clears the caches of common developer tools (Bun, npm, pip, uv, Go,
Cargo and [others](#config)) and removes every Node version installed by nvm
except the one in use. A tool you do not have is skipped.

## Install

Install it globally and run `cleandisk` from any directory:

```sh
uv tool install cleandisk
```

Or:

```sh
pipx install cleandisk
```

From a checkout of this repository:

```sh
uv tool install .
```

[Textual](https://textual.textualize.io) is installed with the tool, it draws the full screen mode.

Python 3.15 or newer on Linux
or macOS.

## Usage

```sh
cleandisk                 # full screen mode on a terminal, plain `clean` in a pipe
cleandisk ui              # full screen mode
cleandisk scan            # what can go? delete nothing
cleandisk scan -v         # the same with paths, what stays and the config
cleandisk scan --json     # the same as data, for scripts
cleandisk clean --dry-run # run the clean steps without deleting
cleandisk clean --yes     # clean without asking
cleandisk scan -f my.toml # use your own list
```

### `--help`

```
$ cleandisk --help
usage: cleandisk [command] [options]

Free disk space. The paths to clean come from a config file.
The current Node version is always kept.

commands:
  ui              full screen mode (default on a terminal)
  scan            list what can be removed, delete nothing
  clean           remove it, in plain text (default in a pipe)

options:
  -f, --config FILE  use this config (default: ~/.config/cleandisk/
                     cleandisk.toml, or the built-in list)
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
$ cleandisk scan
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
$ cleandisk scan -v
Bun cache            7.7G  ~/bun/cache
Old Node versions  872.0M  ~/nvm/versions/node  keep v26.15.1
nvm cache          931.0M  ~/nvm/.cache
total                9.5G  10 files
config: built-in defaults
```

`--all` lists the targets with nothing to free. Here the nvm cache is empty,
so without `--all` its line is not there:

```
$ cleandisk scan
Bun cache            7.7G
Old Node versions  872.0M
total                8.6G  8 files
```

```
$ cleandisk scan --all
Bun cache            7.7G
Old Node versions  872.0M
nvm cache              0B
total                8.6G  8 files
```

`--json` prints the scan as data for scripts and nothing else. It works with `scan` only.
`status` is `ok`, `missing` or `blocked`. `path` is `null` when the path cannot be resolved.
`size` is in bytes:

```
$ cleandisk scan --json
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
$ cleandisk clean --dry-run
Bun cache            7.7G  would free
Old Node versions  872.0M  would free
nvm cache          931.0M  would free
would free           9.5G
```

Without `--yes` the tool lists what it found and asks one line. Any answer except
`y` or `yes` cancels:

```
$ cleandisk clean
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
$ cleandisk clean --yes -v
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
$ cleandisk --nope
error: unknown option: --nope
usage: cleandisk [command] [options]
...
```


## Full screen mode

A 40 column screen in the style of the 90s system utilities: boxes, a title bar,
buttons at the bottom, no command line. It fits a phone terminal. Mouse and keyboard both work.

```sh
cleandisk ui
cleandisk ui --dry-run   # the same, but nothing is deleted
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

### Wide screen

From 80 columns the screen takes the whole width. The rows, the bar and the rules stretch,
and the start screen says what each path is. These are 80 columns:

Start:

```
╔══════════════════════════════════════════════════════════════════════════════╗
║CLEANDISK                                                                     ║
║──────────────────────────────────────────────────────────────────────────────║
║Config: 3 paths loaded                                                        ║
║~/.config/cleandisk/cleandisk.toml                                            ║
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
2. `$XDG_CONFIG_HOME/cleandisk/cleandisk.toml`, or `~/.config/cleandisk/cleandisk.toml`
3. the built-in list below

A `cleandisk.toml` in the current directory is never used. A cleaner must not
run a list of deletions that came with a project.

```toml
# cleandisk.toml: the paths cleandisk may delete.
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
# To use your own list, save it as ~/.config/cleandisk/cleandisk.toml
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

[[target]]
id = "npx-cache"
title = "npx cache"
icon = "📦"
description = "Packages npx downloaded to run. npx downloads them again when needed."
path = ["$npm_config_cache/_npx", "~/.npm/_npx"]

[[target]]
id = "yarn-cache"
title = "Yarn cache"
icon = "🧶"
description = "Packages Yarn 1 downloaded. Yarn downloads them again when needed."
path = ["~/.cache/yarn", "~/Library/Caches/Yarn"]

[[target]]
id = "pnpm-cache"
title = "pnpm cache"
icon = "📦"
description = "Package metadata and pnpm dlx packages. The pnpm store is not touched."
path = ["~/.cache/pnpm", "~/Library/Caches/pnpm"]

[[target]]
id = "node-gyp"
title = "node-gyp headers"
icon = "🟢"
description = "Node headers for native addons. node-gyp downloads them again when needed."
path = ["~/.cache/node-gyp", "~/Library/Caches/node-gyp"]

[[target]]
id = "puppeteer"
title = "Puppeteer browsers"
icon = "🎭"
description = 'Browsers Puppeteer downloaded. Get them back with "npx puppeteer browsers install".'
path = ["$PUPPETEER_CACHE_DIR", "~/.cache/puppeteer"]

[[target]]
id = "electron"
title = "Electron cache"
icon = "🔬"
description = "Electron archives. They are downloaded again when needed."
path = ["~/.cache/electron", "~/Library/Caches/electron"]

[[target]]
id = "pre-commit"
title = "pre-commit cache"
icon = "🪝"
description = "Hook environments. pre-commit builds them again when needed."
path = ["$PRE_COMMIT_HOME", "~/.cache/pre-commit"]

[[target]]
id = "cargo-registry"
title = "Cargo registry"
icon = "🦀"
description = "Crates Cargo downloaded. Cargo downloads them again when needed."
path = ["$CARGO_HOME/registry", "~/.cargo/registry"]

[[target]]
id = "homebrew-cache"
title = "Homebrew cache"
icon = "🍺"
description = "Archives Homebrew downloaded. Homebrew downloads them again when needed."
path = ["$HOMEBREW_CACHE", "~/.cache/Homebrew", "~/Library/Caches/Homebrew"]

[[target]]
id = "node-llama-cpp"
title = "node-llama-cpp models"
icon = "🦙"
description = "Models node-llama-cpp downloaded. Download them again when needed."
path = "~/.node-llama-cpp/models"

[[target]]
id = "jetbrains-cache"
title = "JetBrains caches"
icon = "🧠"
description = "IDE indexes and Local History. Close the IDEs first."
path = "~/Library/Caches/JetBrains"

[[target]]
id = "slack-service-worker"
title = "Slack service worker cache"
icon = "💬"
description = "Web files Slack stored. Quit Slack first."
path = "~/Library/Application Support/Slack/Service Worker/CacheStorage"

[[target]]
id = "slack-cache"
title = "Slack cache"
icon = "💬"
description = "Files Slack downloaded. Quit Slack first."
path = "~/Library/Application Support/Slack/Cache"

[[target]]
id = "chrome-cache"
title = "Google caches"
icon = "🌐"
description = "Chrome and other Google caches. Quit Chrome first."
path = "~/Library/Caches/Google"

[[target]]
id = "vscode-cached-data"
title = "VS Code cached data"
icon = "📝"
description = "Compiled code VS Code stored. Quit VS Code first."
path = "~/Library/Application Support/Code/CachedData"

[[target]]
id = "vscode-cache"
title = "VS Code cache"
icon = "📝"
description = "Web files VS Code stored. Quit VS Code first."
path = "~/Library/Application Support/Code/Cache"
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

The built-in config also reads the cache variables of the tools it knows, for example
`NVM_DIR`, `BUN_INSTALL` and `CARGO_HOME`. The [list](#config) names all of them.
In a pipe or a log file there are no colors and no progress bar: the output is the
lines of the report and nothing else.

## Architecture

The code is split in layers. A layer imports only the layers below it.
A spec (`boundaries.spec.py`) reads the imports and fails the build when a layer breaks the rule.

```
cleandisk/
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
Textual is a regular dependency, imported only when you open the full screen mode.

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

A release task is run by [wisdom](https://github.com/coderaiser/wisdom): it runs the checks
(the `wisdom` task), bumps the version in `pyproject.toml`, updates `ChangeLog`,
runs `uv lock && uv build` (the `wisdom:build` task), commits, tags `vMAJOR.MINOR.PATCH`,
pushes and creates the GitHub Release. The tag starts the `Release` workflow, which publishes
to PyPI ([Trusted Publishing](https://docs.pypi.org/trusted-publishers/)).

Commit messages use `<type>: <scope>: <message>`. Types: `feature`, `fix`,
`performance`, `refactor`, `documentation`, `test`, `chore`.

# License

MIT
