import os
import sys
from pathlib import Path
from typing import Any, NamedTuple

from disc_cleaner.sizes import disk_free
from disc_cleaner.steps import current_node_version


class System(NamedTuple):
    """Everything the tool takes from the outside. Specs replace it with fakes."""

    env: Any = os.environ
    home: Path = Path.home()
    stream: Any = sys.stdout
    ask: Any = input
    node_version: Any = current_node_version
    free: Any = disk_free
