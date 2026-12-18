import os
import re
from pathlib import Path, PurePath

VARIABLE = re.compile(r'\$(?:\{(\w+)\}|(\w+))')


def expand_path(raw, env, home):
    """Turn a config path into an absolute `Path`, or None when it cannot be trusted.

    Supports `~`, `$NAME` and `${NAME}`. An unset or empty variable, a relative
    result and `~user` all give None. Dots are normalized.
    """
    names = [braced or bare for braced, bare in VARIABLE.findall(raw)]

    if not all(env.get(name) for name in names):
        return None

    text = VARIABLE.sub(lambda match: env[match.group(1) or match.group(2)], raw)

    if text == '~' or text.startswith('~/'):
        text = f'{home}{text[1:]}'

    if not PurePath(text).is_absolute():
        return None

    return Path(os.path.normpath(text))
