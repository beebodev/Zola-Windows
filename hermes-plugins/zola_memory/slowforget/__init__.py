# Make slowforget importable for unittest discover.
import importlib
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_temp_home = importlib.import_module("tests.temp_home")
_temp_home.install_temp_home_guard()
