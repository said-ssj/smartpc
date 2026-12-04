"""Lazy Supabase client factory.

Credentials are strictly restricted to the backend environment.
No remote connection is opened during Phase 1 startup.
"""

from supabase import Client, create_client

from app.core.config import Settings, get_settings
from app.core.exceptions import ServiceNotConfiguredError

_supabase_client: Client | None = None


def get_supabase_client(settings: Settings | None = None) -> Client:
    """Return a lazily initialized Supabase client when credentials are configured."""
    global _supabase_client
    cfg = settings or get_settings()
    api_key = cfg.supabase_secret_key or cfg.supabase_publishable_key
    if not cfg.supabase_url or not api_key:
        raise ServiceNotConfiguredError("supabase")

    if _supabase_client is None:
        _supabase_client = create_client(cfg.supabase_url, api_key)
    return _supabase_client
