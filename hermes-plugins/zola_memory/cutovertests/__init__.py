# Make cutovertests importable for unittest discover.
import importlib
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_TESTS = _ROOT / "tests"
for _entry in (str(_ROOT), str(_TESTS)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

_temp_home = importlib.import_module("tests.temp_home")
_temp_home.install_temp_home_guard()
