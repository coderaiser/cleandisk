# Changelog

## 0.2.0 - 2026-12-20

### Features

- tui: textual is a regular dependency, no [tui] extra
- sizes: count the blocks on the disk, a hard link frees with its last link
- add paths
- scan: progress: improve

### Maintenance

- disc-cleaner: actions: lint ☘️

## 0.1.3 - 2026-12-19

### Features

- tui: static * mark instead of the spinner, the frame fills the screen so nothing jumps
- simplify output

### Tests

- boundaries: use splin boundaries plugin, calls and forbidden

## 0.1.2 - 2026-12-19

### Features

- clean: speed up
- tui: red hotkey letters, E exits, full width from 80 columns, scan bar over the paths, start screen lists the paths

### Maintenance

- readme: new screenshots from the real app, wide screen section; spinner frames no longer look like the empty mark

## 0.1.1 - 2026-12-19

### Features

- tui: scan in a thread with a loader and paths one by one, drop Help, About, the Not found note and the Scan button on the result screen
- tui: Midnight Commander colors, focus Scan, drop Menu button, fix tap in Termius
- tui: add Tab, Enter, arrow and vim keys
- tui: add full screen mode
- core: split scan and clean from the cli, add disk-clean.toml config
- disc-clean: add

### Bug Fixes

- tui: act on mouse press so a tap works without a release

### Tests

- speed up

### Maintenance

- disc-cleaner: actions: lint ☘️
- disc-cleaner: actions: lint ☘️
- gitignore
- disc-cleaner: actions: lint ☘️
