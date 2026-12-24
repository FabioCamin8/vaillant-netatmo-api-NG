"""Ecosystem profiles and the retry policy for optional reads."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EcosystemProfile:
    """Request parameters that differ between apps sharing the Netatmo thermostat API.

    app_identifier is sent as app_type and app_identifier on homesdata. sync_get_fallback
    retries the optional sync reads with GET when the POST is answered with HTTP 405.
    Control requests and homestatus keep the Vaillant parameters for every profile.
    """

    name: str
    app_identifier: str
    sync_get_fallback: bool = False


VAILLANT_PROFILE = EcosystemProfile("vaillant", "app_thermostat_vaillant")
MIGO_PROFILE = EcosystemProfile("migo", "app_thermostat_sdbg", sync_get_fallback=True)


def profile_for_client_id(client_id: str | None) -> EcosystemProfile:
    """Return the MiGo profile for a MiGo app client ID, otherwise the Vaillant profile."""

    return MIGO_PROFILE if isinstance(client_id, str) and "sdbg" in client_id.lower() else VAILLANT_PROFILE


@dataclass(frozen=True)
class OptionalReadPolicy:
    """Bounded retry for optional reads, so they never hold up the essential refresh.

    attempts counts the first request. Only retryable errors (timeouts, network errors,
    5xx) are retried, waiting at most max_wait seconds between attempts. timeout is the
    per-request timeout in seconds. Authentication errors, HTTP 429 and unsupported
    endpoints are raised at once.
    """

    attempts: int = 2
    timeout: float = 10.0
    max_wait: float = 2.0

    def __post_init__(self) -> None:
        if self.attempts < 1 or self.timeout <= 0 or self.max_wait < 0:
            raise ValueError("Invalid optional read policy")
