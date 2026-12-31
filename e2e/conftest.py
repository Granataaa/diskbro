"""Shared fixtures and steps.

The fixtures give the real app on a temporary database, browsers cut off from other sites, and the
ids of the seed albums. The steps give a logged-in user.
"""

import os
import socket
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from playwright.sync_api import Page, expect
from pytest_bdd import given

from backend.config import Settings
from backend.frontend import is_build_complete
from backend.main import create_app

HOST = "127.0.0.1"
# Nothing listens on this port, so every request sent to this proxy fails at once.
BLOCKING_PROXY = f"http://{HOST}:9"
START_TIMEOUT_SECONDS = 30
STOP_TIMEOUT_SECONDS = 20
# Shorter than STOP_TIMEOUT_SECONDS, so that open requests cannot keep the app running.
SHUTDOWN_TIMEOUT_SECONDS = 10
# `TOKEN_KEY` in `frontend/src/auth/session.ts` has the same value: change them together.
TOKEN_KEY = "diskbro.token"


def pytest_configure(config: pytest.Config) -> None:
    """Choose the browsers, unless the command line has --browser."""
    # Not in addopts: there, --browser on the command line would add to the list, not replace it.
    config.option.browser = config.option.browser or ["chromium", "webkit"]


@pytest.fixture(autouse=True)
def run_in_each_browser(browser_name: str) -> str:
    """Make every scenario run once in each browser.

    pytest-playwright repeats only the tests that ask for a browser fixture before they start, but
    pytest-bdd looks for the fixtures of a step when it runs the step.
    """
    return browser_name


@pytest.fixture(scope="session", autouse=True)
def frontend_build() -> Path:
    """Folder of the frontend build; without a complete build, the run stops here."""
    build_dir = Path(__file__).parents[1] / "frontend" / "dist"
    if not is_build_complete(build_dir):
        pytest.exit(
            f"No complete frontend build in {build_dir}: run `npm run build` in frontend/",
            returncode=1,
        )
    return build_dir


@pytest.fixture
def app_url(frontend_build: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Address of the real app, started for one test with the seed data on a new database."""
    # The developer's own settings, from the shell or .env, must not change the app under test.
    for name in list(os.environ):
        if name.upper().startswith("DISKBRO_"):
            monkeypatch.delenv(name)
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'e2e.db'}",
        frontend_dir=frontend_build,
    )
    # log_config=None leaves the logs to pytest, which shows them when a test fails.
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(settings),
            log_config=None,
            timeout_graceful_shutdown=SHUTDOWN_TIMEOUT_SECONDS,
        )
    )
    # Port 0 lets the system pick a free port.
    with socket.create_server((HOST, 0)) as listener:
        thread = threading.Thread(target=server.run, args=([listener],), daemon=True)
        thread.start()
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        if not server.started:
            pytest.fail(
                f"The app failed to start, or did not start in {START_TIMEOUT_SECONDS} seconds: "
                "the error, if any, is in the captured log"
            )

        yield f"http://{HOST}:{listener.getsockname()[1]}"

        server.should_exit = True
        thread.join(STOP_TIMEOUT_SECONDS)
        if thread.is_alive():
            pytest.fail(f"The app did not stop in {STOP_TIMEOUT_SECONDS} seconds")


@pytest.fixture
def browser_context_args(browser_context_args: dict[str, Any], app_url: str) -> dict[str, Any]:
    """Options of every browser context: relative addresses open the app, other sites are blocked.

    Replaces the pytest-playwright fixture with the same name, and keeps its values.
    """
    return {
        **browser_context_args,
        "base_url": app_url,
        # Everything goes to a proxy that does not exist, except the requests to this computer.
        "proxy": {"server": BLOCKING_PROXY, "bypass": HOST},
    }


@pytest.fixture
def find_album_id(page: Page) -> Callable[[str, str], int]:
    """Function that finds the id of a seed album by its exact title and artist."""

    def find(title: str, artist: str) -> int:
        """Ask the API for the album, and check that there is exactly one."""
        # Only the title: `q` matches the title or the artist, never both in one text.
        response = page.request.get("/api/albums", params={"q": title, "page_size": 100})
        expect(response).to_be_ok()
        ids = [
            album["id"]
            for album in response.json()["items"]
            if album["title"] == title and album["artist"] == artist
        ]
        assert len(ids) == 1, f'Expected one album "{title}" by "{artist}", found {len(ids)}'
        return ids[0]

    return find


@given("a user is logged in", target_fixture="access_token")
def log_in_user(page: Page, app_url: str) -> str:
    """Register a user and log in through the API, and share the user's token."""
    credentials = {"username": "alice", "password": "Password!"}
    expect(page.request.post("/api/auth/register", data=credentials)).to_be_ok()
    response = page.request.post("/api/auth/login", data=credentials)
    expect(response).to_be_ok()
    token = response.json()["access_token"]
    # Not add_init_script: it runs at every page opening, so it would undo a logout.
    page.context.set_storage_state(
        {
            "cookies": [],
            "origins": [{"origin": app_url, "localStorage": [{"name": TOKEN_KEY, "value": token}]}],
        }
    )
    return token
