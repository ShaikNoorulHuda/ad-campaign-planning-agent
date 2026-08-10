# Import chromadb (and therefore onnxruntime, its default embedding
# backend) before anything else in the test session. On Windows, importing
# pyspark first poisons onnxruntime's native DLL loading for the rest of
# the process (a reproducible cross-import conflict between the two
# libraries' bundled native extensions) -- loading chromadb here, in the
# root conftest that pytest always imports before collecting any test
# module, sidesteps it regardless of which order test files themselves get
# collected in.
import chromadb  # noqa: F401

import pytest

from config.settings import get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache():
    """Clear the get_settings cache before each test."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
