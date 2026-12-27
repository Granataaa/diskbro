"""Tests of FastAPI serving the built React app, with a small fake build."""

import mimetypes
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pytest_mock import MockerFixture
from starlette.types import Receive, Scope, Send

from backend.config import Settings
from backend.main import create_app

APP_HTML = "<!doctype html><title>fake app</title>"
SECRET = "outside the build folder"

# A browser opening an address accepts text/html; scripts and API clients usually send */*.
ANY = {"accept": "*/*"}
HTML = {"accept": "text/html"}
any_accept_header = pytest.mark.parametrize("headers", [ANY, HTML], ids=["any", "html"])
every_content_type = pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/assets/app.js", "text/javascript"),
        ("/assets/app.css", "text/css"),
        ("/logo.svg", "image/svg+xml"),
    ],
)
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows path syntax")


@pytest.fixture
def build_dir(tmp_path: Path) -> Path:
    """Folder of a fake frontend build, with a secret file just outside it."""
    (tmp_path / "secret.txt").write_text(SECRET)
    build_dir = tmp_path / "dist"
    (build_dir / "assets").mkdir(parents=True)
    (build_dir / "index.html").write_text(APP_HTML)
    (build_dir / "assets" / "app.js").write_text("console.log('fake');")
    (build_dir / "assets" / "app.css").write_text("body {}")
    (build_dir / "logo.svg").write_text("<svg/>")
    return build_dir


@pytest.fixture
def settings(database_url: str, build_dir: Path) -> Settings:
    """Settings of an app on the temporary database and the fake build."""
    return Settings(database_url=database_url, frontend_dir=build_dir, load_seed_data=False)


@pytest.fixture
def frontend_client(settings: Settings) -> Iterator[TestClient]:
    """HTTP client of an app that serves the fake build and does not follow redirects."""
    with TestClient(create_app(settings), follow_redirects=False) as test_client:
        yield test_client


@any_accept_header
def test_root_returns_the_app(frontend_client: TestClient, headers: dict[str, str]) -> None:
    # Act
    response = frontend_client.get("/", headers=headers)

    # Assert
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.text == APP_HTML


@any_accept_header
@every_content_type
def test_build_file_has_its_content_type(
    frontend_client: TestClient, path: str, content_type: str, headers: dict[str, str]
) -> None:
    # Act
    response = frontend_client.get(path, headers=headers)

    # Assert
    assert response.status_code == 200
    assert response.headers["content-type"].startswith(content_type)


@every_content_type
def test_build_file_keeps_its_content_type_when_system_says_otherwise(
    settings: Settings, mocker: MockerFixture, path: str, content_type: str
) -> None:
    # Arrange
    mimetypes.init()
    mocker.patch.dict(mimetypes.types_map, {Path(path).suffix: "text/plain"})

    # Act
    with TestClient(create_app(settings)) as client:
        response = client.get(path)

    # Assert
    assert response.headers["content-type"].startswith(content_type)


@pytest.mark.parametrize("path", ["/rankings", "/albums/1", "/apiary"])
def test_page_address_returns_the_app_when_opened_in_a_browser(
    frontend_client: TestClient, path: str
) -> None:
    # Act
    response = frontend_client.get(path, headers=HTML)

    # Assert
    assert response.status_code == 200
    assert response.text == APP_HTML


@any_accept_header
@pytest.mark.parametrize(
    ("method", "path"), [("GET", "/api"), ("GET", "/api/nope"), ("POST", "/api/nope")]
)
def test_unknown_api_address_returns_json_404(
    frontend_client: TestClient, method: str, path: str, headers: dict[str, str]
) -> None:
    # Act
    response = frontend_client.request(method, path, headers=headers)

    # Assert
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


@any_accept_header
def test_api_route_answers_before_the_app(
    frontend_client: TestClient, headers: dict[str, str]
) -> None:
    # Act
    response = frontend_client.get("/api/health", headers=headers)

    # Assert
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@any_accept_header
def test_api_route_returns_405_when_method_is_wrong(
    frontend_client: TestClient, headers: dict[str, str]
) -> None:
    # Act
    response = frontend_client.post("/api/health", headers=headers)

    # Assert
    assert response.status_code == 405


@any_accept_header
def test_api_route_redirects_when_path_ends_with_a_slash(
    frontend_client: TestClient, headers: dict[str, str]
) -> None:
    # Act
    response = frontend_client.get("/api/health/", headers=headers)

    # Assert
    assert response.status_code == 307
    assert response.headers["location"].endswith("/api/health")


@any_accept_header
@pytest.mark.parametrize(
    ("path", "content"), [("/docs", "swagger-ui"), ("/openapi.json", '"openapi"')]
)
def test_api_docs_are_not_replaced_by_the_app(
    frontend_client: TestClient, path: str, content: str, headers: dict[str, str]
) -> None:
    # Act
    response = frontend_client.get(path, headers=headers)

    # Assert
    assert response.status_code == 200
    assert content in response.text


@any_accept_header
def test_missing_build_file_returns_404(
    frontend_client: TestClient, headers: dict[str, str]
) -> None:
    # Act
    response = frontend_client.get("/assets/old.js", headers=headers)

    # Assert
    assert response.status_code == 404
    assert response.text != APP_HTML


# Servers decode the path first, so "%2e%2e" and "%2F" reach the app as ".." and "/".
# {secret} is the absolute path of the secret file, without its leading slash.
@any_accept_header
@pytest.mark.parametrize(
    "template",
    [
        "/../secret.txt",
        "/assets/../../secret.txt",
        "/{secret}",
        "//{secret}",
        "/assets/{secret}",
        "/assets//{secret}",
        pytest.param("/..\\secret.txt", marks=windows_only),
        pytest.param("/assets/..\\..\\secret.txt", marks=windows_only),
    ],
)
def test_file_outside_the_build_is_never_returned(
    settings: Settings, tmp_path: Path, template: str, headers: dict[str, str]
) -> None:
    # Arrange
    secret = (tmp_path / "secret.txt").as_posix().removeprefix("/")
    path = template.replace("{secret}", secret)
    app = create_app(settings)

    async def with_raw_path(scope: Scope, receive: Receive, send: Send) -> None:
        """Give the app the path as it is, since the HTTP client would resolve the dots."""
        await app({**scope, "path": path}, receive, send)

    # Act
    response = TestClient(with_raw_path).get("/", headers=headers)

    # Assert
    assert SECRET not in response.text


def test_api_works_without_the_app_when_there_is_no_build(client: TestClient) -> None:
    # Act
    health = client.get("/api/health")
    root = client.get("/", headers=HTML)

    # Assert
    assert health.status_code == 200
    assert root.status_code == 404


@pytest.mark.parametrize("missing", ["index.html", "assets"])
def test_api_works_without_the_app_when_build_is_incomplete(
    settings: Settings, build_dir: Path, missing: str
) -> None:
    # Arrange
    (build_dir / missing).rename(build_dir / f"old-{missing}")

    # Act
    with TestClient(create_app(settings)) as client:
        health = client.get("/api/health")
        root = client.get("/", headers=HTML)

    # Assert
    assert health.status_code == 200
    assert root.status_code == 404
