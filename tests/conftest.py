import pytest

from config.settings import get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache():
    """Clear the get_settings cache before each test."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
