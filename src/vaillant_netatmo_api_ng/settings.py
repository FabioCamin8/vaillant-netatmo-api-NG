"""Validation of the optional settings and read-only state responses.

Each function returns the validated part of a response or raises NonOkResponseException,
so a failed read is never mistaken for an empty one. Exceptions carry no response body.
"""

from __future__ import annotations

from typing import Any

from .errors import NonOkResponseException


def _has_error(record: Any) -> bool:
    return isinstance(record, dict) and bool(record.get("error") or record.get("errors"))


def _body(response: Any, path: str) -> Any:
    if (
        not isinstance(response, dict)
        or response.get("status", "ok") != "ok"
        or _has_error(response)
        or _has_error(response.get("body"))
    ):
        raise NonOkResponseException("API reported an error", path=path)
    return response.get("body")


def _valid_collections(record: dict, path: str) -> dict:
    for key in ("rooms", "modules"):
        if key in record and not isinstance(record[key], list):
            raise NonOkResponseException(f"Invalid {key} collection", path=path)
    return record


def valid_detailed_home(response: Any, home_id: str, path: str) -> dict:
    """Return the one detailed homesdata record for home_id."""

    body = _body(response, path)
    homes = body.get("homes") if isinstance(body, dict) else None
    if not isinstance(homes, list):
        raise NonOkResponseException("Missing homes list", path=path)
    matches = [home for home in homes if isinstance(home, dict) and home.get("id") == home_id]
    if len(matches) != 1:
        raise NonOkResponseException("Requested home not found exactly once", path=path)
    return _valid_collections(matches[0], path)


def valid_home_config(response: Any, home_id: str, path: str) -> dict:
    """Return the getconfigs home record, which must not describe another home.

    A record without an id is accepted, as the official app does.
    """

    body = _body(response, path)
    home = body.get("home") if isinstance(body, dict) else None
    if not isinstance(home, dict) or not home:
        raise NonOkResponseException("Missing home record", path=path)
    if home.get("id", home_id) != home_id:
        raise NonOkResponseException("Response describes another home", path=path)
    return _valid_collections(home, path)


def valid_readonly_modules(response: Any, path: str) -> list[dict]:
    """Return the getreadonlydevicestate module records.

    Accepts body.modules, body.data.modules or a list body; non-dict module entries
    are dropped. An empty body ({}) is a valid empty result. Any other dict body
    without modules is an unexpected shape and raises NonOkResponseException.
    """

    body = _body(response, path)
    if isinstance(body, list):
        modules = body
    elif isinstance(body, dict):
        data = body.get("data")
        source = data if isinstance(data, dict) and "modules" in data else body
        modules = source.get("modules") if body else []
    else:
        raise NonOkResponseException("Missing body", path=path)
    if not isinstance(modules, list):
        raise NonOkResponseException("Invalid modules collection", path=path)
    return [module for module in modules if isinstance(module, dict)]
