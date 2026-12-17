# P6-STORE: make tests package importable for unittest discover — P6-D03
import os

# Existing claim tests run without the workspace ranker loaded.
# A serve process does not set this, so a missing ranker refuses the save.
os.environ.setdefault("ZOLA_MEMORY_TEST_RANK", "allow")

from tests.temp_home import install_temp_home_guard

install_temp_home_guard()
