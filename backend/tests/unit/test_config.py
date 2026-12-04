"""Unit tests for configuration and lazy service guards."""

import pytest

from app.core.config import Settings
from app.core.database import get_engine
from app.core.exceptions import ServiceNotConfiguredError
from app.integrations.supabase_client import get_supabase_client


def test_settings_allows_empty_database_and_supabase_credentials() -> None:
    settings = Settings(
        _env_file=None,
        DATABASE_URL="",
        SUPABASE_URL="   ",
        SUPABASE_PUBLISHABLE_KEY="",
        SUPABASE_SECRET_KEY="",
    )
    assert settings.database_url is None
    assert settings.supabase_url is None
    assert settings.is_database_configured is False
    assert settings.is_supabase_configured is False


def test_lazy_integrations_fail_cleanly_when_not_configured() -> None:
    settings = Settings(_env_file=None, DATABASE_URL=None, SUPABASE_URL=None)

    with pytest.raises(ServiceNotConfiguredError):
        get_engine(settings)

    with pytest.raises(ServiceNotConfiguredError):
        get_supabase_client(settings)
