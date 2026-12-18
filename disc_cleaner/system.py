import os
import sys
from pathlib import Path
from typing import Any, NamedTuple

from disc_cleaner.core.clean import remove_path
from disc_cleaner.core.sizes import disk_free
from disc_cleaner.core.variables import default_variables


class System(NamedTuple):
    """Everything the tool takes from the outside. Specs replace it with fakes."""

    env: Any = os.environ
    home: Path = Path.home()
    stream: Any = sys.stdout
    ask: Any = input
    variables: Any = default_variables()
    free: Any = disk_free
    remove: Any = remove_path
