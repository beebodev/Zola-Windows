# P6-STORE: make tests package importable for unittest discover — P6-D03
import sys

# Existing claim tests run without the workspace ranker loaded.
# The stand-in redacts nothing. A serve process does not install it.
import types as _types

if not any(name == "ranker" or name.endswith(".ranker") for name in sys.modules):
    _ranker = _types.ModuleType("ranker")
    _ranker._redact = lambda text: text
    sys.modules["ranker"] = _ranker

from tests.temp_home import install_temp_home_guard

install_temp_home_guard()
