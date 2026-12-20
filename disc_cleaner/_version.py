"""The version of the package: from the metadata, else from pyproject.toml."""

import tomllib
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

PYPROJECT = Path(__file__).resolve().parent.parent / 'pyproject.toml'


def read_version(name, *, get=version, pyproject=PYPROJECT):
    try:
        return get(name)
    except PackageNotFoundError:
        return tomllib.loads(pyproject.read_text(encoding='utf-8'))['project']['version']
