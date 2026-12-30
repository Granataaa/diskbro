"""Steps of the catalogue scenarios."""

from playwright.sync_api import Page, expect
from pytest_bdd import parsers, scenarios, then, when

scenarios("features/catalogue.feature")


@when("a visitor who is not logged in opens the catalogue")
def open_catalogue(page: Page) -> None:
    """Open the catalogue page."""
    page.goto("/")


@then(parsers.parse('the page heading is "{heading}"'))
def check_heading(page: Page, heading: str) -> None:
    """Check the main heading of the page."""
    expect(page.get_by_role("heading", level=1, name=heading, exact=True)).to_be_visible()


@then(parsers.parse('the album "{title}" by "{artist}" is on the first page of the catalogue'))
def check_album(page: Page, title: str, artist: str) -> None:
    """Check that the first page shows the album, as a link with its title and artist."""
    expect(page.get_by_role("link", name=f"{title} {artist}")).to_be_visible()
