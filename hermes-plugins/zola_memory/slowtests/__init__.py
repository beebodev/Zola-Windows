# Make slowtests importable for unittest discover.
import os
import sys
from pathlib import Path

os.environ.setdefault("ZOLA_MEMORY_TEST_RANK", "allow")

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from tests.temp_home import install_temp_home_guard

install_temp_home_guard()
