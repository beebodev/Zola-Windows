# Make slowtests importable for unittest discover.
import os

os.environ.setdefault("ZOLA_MEMORY_TEST_RANK", "allow")
