"""Thin client for the Flagsmith Admin API (works with self-hosted and Flagsmith Cloud)."""
from __future__ import annotations

from typing import Any, Iterator

import requests

DEFAULT_API_URL = "http://localhost:8000/api/v1"


class FlagsmithAPIError(RuntimeError):
    pass


class AdminClient:
    def __init__(
        self,
        token: str,
        api_url: str = DEFAULT_API_URL,
        auth_scheme: str = "Api-Key",
        timeout: int = 15,
    ) -> None:
        self.api_url = api_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        # Organisation API tokens use "Api-Key <token>". Personal user tokens use "Token <token>".
        self.session.headers["Authorization"] = f"{auth_scheme} {token}"

    def _get(self, url: str, params: dict | None = None) -> Any:
        try:
            resp = self.session.get(url, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            raise FlagsmithAPIError(f"Could not reach {url}: {exc}") from exc
        if resp.status_code in (401, 403):
            raise FlagsmithAPIError(
                "Flagsmith rejected the token. Use an Organisation API key "
                "(FLAGSMITH_ADMIN_TOKEN), not an SDK environment key."
            )
        if not resp.ok:
            raise FlagsmithAPIError(f"{resp.status_code} from {url}: {resp.text[:200]}")
        return resp.json()

    def _paginate(self, path: str, params: dict | None = None) -> Iterator[dict]:
        url: str | None = f"{self.api_url}{path}"
        while url:
            data = self._get(url, params)
            params = None  # the "next" link already carries the query string
            if isinstance(data, list):  # some endpoints are not paginated
                yield from data
                return
            yield from data.get("results", [])
            url = data.get("next")

    def list_environments(self, project_id: int) -> list[dict]:
        return list(self._paginate("/environments/", {"project": project_id}))

    def list_features(self, project_id: int) -> list[dict]:
        return list(self._paginate(f"/projects/{project_id}/features/"))

    def list_feature_states(self, environment_api_key: str) -> list[dict]:
        return list(self._paginate(f"/environments/{environment_api_key}/featurestates/"))
