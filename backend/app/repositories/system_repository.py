"""Repository responsible for inspecting local system/integration readiness.

Does not open remote database or Supabase connections in Phase 1.
"""

from app.core.config import Settings
from app.logic.engine import PrologStatus, probe_prolog_runtime


class SystemRepository:
    """Provides non-intrusive status checks for configured infrastructure."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def is_database_configured(self) -> bool:
        return self._settings.is_database_configured

    def is_supabase_configured(self) -> bool:
        return self._settings.is_supabase_configured

    def get_prolog_status(self) -> PrologStatus:
        return probe_prolog_runtime(self._settings)
