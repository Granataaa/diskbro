"""Steps of the rating scenarios."""

from collections.abc import Callable

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import parsers, scenarios, then, when

from e2e.pages.album_page import AlbumPage

scenarios("features/rating.feature")


@pytest.fixture
def album_page(page: Page) -> AlbumPage:
    """Page Object of the album page, in the browser page of the scenario."""
    return AlbumPage(page)


@when(parsers.parse('the user opens the page of the album "{title}" by "{artist}"'))
def open_album(
    album_page: AlbumPage, find_album_id: Callable[[str, str], int], title: str, artist: str
) -> None:
    """Open the page of a seed album directly, by its id."""
    album_page.open(find_album_id(title, artist))


@then('the "Your rating" stars are on the page')
def check_rating_stars(album_page: AlbumPage) -> None:
    """Check that the page shows five stars, with a radio button for each half star."""
    expect(album_page.rating_stars).to_have_count(10)
    expect(album_page.rating_stars.first).to_be_visible()
