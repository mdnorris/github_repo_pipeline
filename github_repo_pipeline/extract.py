"""Read public repository metadata from the GitHub REST API."""

import logging
import time

import requests

API_URL = "https://api.github.com"
PAGE_SIZE = 100
MAX_ATTEMPTS = 4

logger = logging.getLogger(__name__)


class GitHubError(RuntimeError):
    """The API returned an error that retrying will not fix."""


class GitHubClient:
    def __init__(self, token=None, max_wait=900, session=None, sleep=time.sleep):
        self.max_wait = max_wait
        self.sleep = sleep
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "github-repo-pipeline",
            }
        )
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"

    def repositories(self, owner, limit=None):
        """Yield an owner's public repositories, most recently pushed first."""
        url = f"{API_URL}/users/{owner}/repos"
        params = {"per_page": PAGE_SIZE, "sort": "pushed", "direction": "desc"}
        count = 0
        while url:
            response = self._get(url, params)
            for repo in response.json():
                if limit is not None and count >= limit:
                    return
                yield repo
                count += 1
            if limit is not None and count >= limit:
                return
            # The "next" link already carries the query parameters.
            url = response.links.get("next", {}).get("url")
            params = None

    def _get(self, url, params):
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = self.session.get(url, params=params, timeout=30)
            except (requests.ConnectionError, requests.Timeout) as error:
                problem, wait = str(error), 2**attempt
            else:
                if response.ok:
                    return response
                problem = f"HTTP {response.status_code}"
                wait = self._retry_delay(response, attempt)
                if wait is None:
                    raise GitHubError(f"{problem} for {url}: {_message(response)}")
            if wait > self.max_wait:
                raise GitHubError(
                    f"{problem}: GitHub asks for a wait of {wait:.0f} seconds. "
                    "Set GITHUB_TOKEN for a higher limit, or raise --max-wait."
                )
            if attempt < MAX_ATTEMPTS:
                logger.warning("%s. Retrying in %.0f seconds.", problem, wait)
                self.sleep(wait)
        raise GitHubError(f"{problem} for {url} after {MAX_ATTEMPTS} attempts")

    @staticmethod
    def _retry_delay(response, attempt):
        """Return the seconds to wait, or None if a retry would not help."""
        if response.status_code in (403, 429):
            if "Retry-After" in response.headers:
                return float(response.headers["Retry-After"])
            if response.headers.get("X-RateLimit-Remaining") == "0":
                reset = float(response.headers["X-RateLimit-Reset"])
                return max(reset - time.time(), 0) + 1
            return 60.0 if response.status_code == 429 else None
        return 2.0**attempt if response.status_code >= 500 else None


def _message(response):
    try:
        return response.json().get("message", "no message")
    except ValueError:
        return "no message"
