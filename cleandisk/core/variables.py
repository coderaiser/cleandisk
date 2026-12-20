import subprocess


def run_node_version(command=('node', '-v')):
    """Output of `node -v`, empty when node cannot be run."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return ''

    return result.stdout.strip()


def default_variables():
    """Values a config can use in `keep`, for example `{node_version}`."""
    return {'node_version': run_node_version}
