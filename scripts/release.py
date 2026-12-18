"""Release helpers: bump versions, write the changelog, tag and push."""

import re
import subprocess
import sys
from datetime import date
from pathlib import Path

KINDS = ('patch', 'minor', 'major')
VERSION_RE = re.compile(r'^(\d+)\.(\d+)\.(\d+)$')
LINE_RE = re.compile(r'^(__version__|version) = \"([^\"]*)\"', re.MULTILINE)
SECTIONS = (
    ('feature', 'Features'),
    ('fix', 'Bug Fixes'),
    ('performance', 'Performance'),
    ('refactor', 'Refactoring'),
    ('documentation', 'Documentation'),
    ('test', 'Tests'),
    ('chore', 'Maintenance'),
)
TYPES = dict(SECTIONS)
HEADER = '# Changelog\n\n'
USAGE = 'usage: release.py (patch|minor|major) | release.py notes VERSION\n'


def bump(version, kind):
    match = VERSION_RE.match(version)

    if not match:
        raise ValueError(f'invalid version: {version}')

    major, minor, patch = (int(part) for part in match.groups())

    if kind == 'major':
        return f'{major + 1}.0.0'

    if kind == 'minor':
        return f'{major}.{minor + 1}.0'

    if kind == 'patch':
        return f'{major}.{minor}.{patch + 1}'

    raise ValueError(f'invalid kind: {kind}')


def parse_commit(subject):
    """Split `<type>: <scope>: <message>`. Return None for an unknown type."""
    commit_type, separator, rest = subject.partition(': ')

    if not separator or commit_type not in TYPES:
        return None

    scope, separator, message = rest.rpartition(': ')

    return commit_type, scope, message


def render_changelog(version, date, subjects):
    lines = [f'## {version} - {date}', '']
    commits = [parse_commit(subject) for subject in subjects]
    commits = [commit for commit in commits if commit]

    for commit_type, title in SECTIONS:
        items = [
            f'- {scope}: {message}' if scope else f'- {message}'
            for kind, scope, message in commits
            if kind == commit_type and scope != 'release'
        ]

        if items:
            lines += [f'### {title}', '', *items, '']

    return '\n'.join(lines)


def add_to_changelog(text, section):
    if not text:
        return f'{HEADER}{section}'

    return f'{HEADER}{section}\n{text.removeprefix(HEADER)}'


def extract_notes(text, version):
    lines = text.split('\n')
    heading = f'## {version} - '
    start = next((i for i, line in enumerate(lines) if line.startswith(heading)), None)

    if start is None:
        raise ValueError(f'no changelog entry for {version}')

    body = []

    for line in lines[start + 1 :]:
        if line.startswith('## '):
            break

        body.append(line)

    return '\n'.join(body).strip('\n') + '\n'


def read_version(text):
    match = LINE_RE.search(text)

    if not match:
        raise ValueError('version not found')

    return match.group(2)


def set_version(text, version):
    return LINE_RE.sub(lambda m: f'{m.group(1)} = "{version}"', text, count=1)


def shell(command):
    result = subprocess.run(command, check=True, capture_output=True, text=True)

    return result.stdout


def run_release(kind, *, runner=shell, root=Path(), today=''):
    if runner(['git', 'status', '--porcelain']).strip():
        raise RuntimeError('working tree is not clean')

    try:
        tag = runner(['git', 'describe', '--tags', '--abbrev=0']).strip()
        log = ['git', 'log', f'{tag}..HEAD', '--format=%s']
    except (RuntimeError, subprocess.CalledProcessError):
        log = ['git', 'log', '--format=%s']

    subjects = [line for line in runner(log).splitlines() if line]
    main_file = root / 'pyproject.toml'
    version = bump(read_version(main_file.read_text()), kind)

    for path in [main_file, root / 'disc_cleaner/__init__.py']:
        path.write_text(set_version(path.read_text(), version))

    changelog = root / 'CHANGELOG.md'
    old = changelog.read_text() if changelog.exists() else ''
    section = render_changelog(version, today, subjects)
    changelog.write_text(add_to_changelog(old, section))

    runner(['uv', 'lock'])
    runner(['uv', 'build'])
    runner(['git', 'add', '-A'])
    runner(['git', 'commit', '-m', f'chore: release: v{version}'])
    runner(['git', 'tag', f'v{version}'])
    runner(['git', 'push'])
    runner(['git', 'push', 'origin', f'v{version}'])

    return version


def main(argv, *, write=sys.stdout.write, run=None, changelog='CHANGELOG.md'):
    match argv:
        case ['notes', version]:
            write(extract_notes(Path(changelog).read_text(), version.removeprefix('v')))

            return 0

        case [kind] if kind in KINDS:
            write(f'released v{(run or _run_today)(kind)}\n')

            return 0

    write(USAGE)

    return 2


def _run_today(kind):  # pragma: no cover
    return run_release(kind, today=date.today().isoformat())


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
