# Make aftertests importable for unittest discover.
import importlib

_temp_home = importlib.import_module("tests.temp_home")
_temp_home.install_temp_home_guard()
