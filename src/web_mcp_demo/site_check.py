"""Check that a person is already serving Agent Cinema."""

import urllib.error
import urllib.request

SITE_URL = "http://localhost:8000/"
SERVE_COMMAND = "python3 -m http.server 8000 --directory site"


def site_is_reachable(url: str = SITE_URL, timeout: float = 2.0) -> bool:
    """Return whether `url` accepts an HTTP request.

    The CLI never starts the server. A closed port is a failed check, not a
    cue to launch `http.server`.
    """
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status < 500
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def site_down_message(url: str = SITE_URL) -> str:
    return (
        f"Agent Cinema is not being served at {url}. "
        f"Start it with: {SERVE_COMMAND}"
    )
