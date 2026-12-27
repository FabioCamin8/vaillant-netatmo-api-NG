"""Module containing a BaseClient for the Netatmo API."""

from __future__ import annotations

from httpx import USE_CLIENT_DEFAULT, AsyncClient, Auth, ConnectError, ConnectTimeout, PoolTimeout
from tenacity import RetryCallState, retry, stop_after_attempt, stop_after_delay, wait_random_exponential

from .errors import RetryableException, client_error_handler

_OLD_API_HOST = "https://api.netatmo.com/"
_API_HOST = "https://app.netatmo.net/"

# The request failed before any of it was sent, so the server cannot have applied it.
_NOT_SENT_ERRORS = (ConnectError, ConnectTimeout, PoolTimeout)


def _should_retry(retry_state: RetryCallState) -> bool:
    """
    Decide whether _post and _old_post send a request again.

    Reads are repeated after every RetryableException. Writes, meaning the paths in the client's _write_paths, are repeated only if the request was never sent. After any other failure, 5xx responses included, the server may have applied the change, so the exception goes to the caller.
    """

    error = retry_state.outcome.exception()
    if not isinstance(error, RetryableException):
        return False

    client, *args = retry_state.args
    path = args[0] if args else retry_state.kwargs["path"]
    if path not in client._write_paths:
        return True

    return isinstance(error.__cause__, _NOT_SENT_ERRORS)


class BaseClient:
    """
    Base client for making HTTP requests to the Netatmo API.

    Uses the constructor provided AsyncClient and Auth from httpx to make authenticated requests. The provided AsyncClient should be used as a singleton for making all requests to allow efficient connection pool management.
    """

    # Paths that change state. Several reads use POST too, so the method does not tell them apart.
    _write_paths: frozenset[str] = frozenset()

    def __init__(
        self,
        client: AsyncClient,
        auth: Auth,
    ) -> None:
        """
        Create new base client instance.

        Uses the provided parameters when making API calls towards the Netatmo API.
        """

        self._client = client
        self._auth = auth

    def _follow_redirects(self, path: str):
        """
        Return the follow_redirects argument of a request.

        A followed redirect would send a write twice, whatever _should_retry decides. Reads keep the setting of the AsyncClient.
        """

        return False if path in self._write_paths else USE_CLIENT_DEFAULT

    @retry(
        retry=_should_retry,
        stop=(stop_after_delay(300) | stop_after_attempt(10)),
        wait=wait_random_exponential(multiplier=1, max=30),
        reraise=True,
    )
    async def _old_post(self, path: str, data: dict = None, json: dict = None) -> dict:
        """
        Makes post request using the underlying httpx AsyncClient, with the defaut timeout of 15s.

        In case of retryable exceptions, reads are retried for up to 10 times or 5 minutes. Writes are retried only as described in _should_retry.
        """

        with client_error_handler():
            resp = await self._client.post(
                f"{_OLD_API_HOST}{path}",
                data=data,
                json=json,
                auth=self._auth,
                timeout=15.0,
                follow_redirects=self._follow_redirects(path),
            )

            resp.raise_for_status()
            return resp.json()

    @retry(
        retry=_should_retry,
        stop=(stop_after_delay(300) | stop_after_attempt(10)),
        wait=wait_random_exponential(multiplier=1, max=30),
        reraise=True,
    )
    async def _post(self, path: str, data: dict = None, json: dict = None) -> dict:
        """
        Makes post request using the underlying httpx AsyncClient, with the defaut timeout of 15s.

        In case of retryable exceptions, reads are retried for up to 10 times or 5 minutes. Writes are retried only as described in _should_retry.
        """

        with client_error_handler():
            resp = await self._client.post(
                f"{_API_HOST}{path}",
                data=data,
                json=json,
                auth=self._auth,
                timeout=15.0,
                follow_redirects=self._follow_redirects(path),
            )

            resp.raise_for_status()
            return resp.json()
