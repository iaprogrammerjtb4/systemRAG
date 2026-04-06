from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass
class PendingOAuthState:
    provider: str
    scopes: list[str]
    redirect_uri: str
    created_at: float
    expires_in_seconds: int = 600

    def is_expired(self, now: float) -> bool:
        return now > (self.created_at + self.expires_in_seconds)


class InMemoryOAuthStateStore:
    """
    Store en memoria del estado OAuth2 (solo prototipo).
    Permite reconstruir scopes/redirect_uri en el callback.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._states: dict[str, PendingOAuthState] = {}

    def put(self, state: str, pending: PendingOAuthState) -> None:
        with self._lock:
            self._states[state] = pending

    def pop(self, state: str) -> PendingOAuthState | None:
        with self._lock:
            return self._states.pop(state, None)


oauth_state_store = InMemoryOAuthStateStore()

