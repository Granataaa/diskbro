"""Page Object of the catalogue."""

from playwright.sync_api import Locator

from e2e.pages.base_page import BasePage


class CataloguePage(BasePage):
    """The catalogue, the first page of the app."""

    def open(self) -> None:
        """Open the first page of the catalogue."""
        self.open_path("/")

    def album_link(self, title: str, artist: str) -> Locator:
        """Find the link of an album by its title and artist.

        The match cannot be exact: the link's name also has the cover text and, when present, the
        year and the average rating, such as "No cover 1989 Taylor Swift 2014".
        """
        return self.page.get_by_role("link", name=f"{title} {artist}")
