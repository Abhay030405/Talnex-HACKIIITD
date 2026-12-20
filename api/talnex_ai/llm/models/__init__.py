"""The fixed jobs a model call can do (architecture section 12). One model answers all of them;
which model is chosen in .env, never typed into code."""
from __future__ import annotations

from talnex_ai.settings import MODEL_ROLES

ROLES = MODEL_ROLES


def check_role(role: str) -> None:
    if role not in MODEL_ROLES:
        raise ValueError(f"unknown model role {role!r}; the roles are {', '.join(ROLES)}")
