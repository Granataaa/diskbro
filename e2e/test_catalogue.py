"""Steps of the catalogue scenarios."""

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import parsers, scenarios, then, when

from e2e.pages.catalogue_page import CataloguePage

scenarios("features/catalogue.feature")


@pytest.fixture
def catalogue_page(page: Page) -> CataloguePage:
    """Page Object of the catalogue, in the browser page of the scenario."""
    return CataloguePage(page)


@when("a visitor who is not logged in opens the catalogue")
def open_catalogue(catalogue_page: CataloguePage) -> None:
    """Open the catalogue page."""
    catalogue_page.open()


@then(parsers.parse('the page heading is "{heading}"'))
def check_heading(catalogue_page: CataloguePage, heading: str) -> None:
    """Check the main heading of the page."""
    expect(catalogue_page.heading).to_have_text(heading)
    expect(catalogue_page.heading).to_be_visible()


@then(parsers.parse('the album "{title}" by "{artist}" is on the first page of the catalogue'))
def check_album(catalogue_page: CataloguePage, title: str, artist: str) -> None:
    """Check that the first page shows the album, as a link with its title and artist."""
    expect(catalogue_page.album_link(title, artist)).to_be_visible()
