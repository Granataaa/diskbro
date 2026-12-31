"""Page Object of the album page."""

from playwright.sync_api import Page

from e2e.pages.base_page import BasePage


class AlbumPage(BasePage):
    """The page of one album, with its details and the user's rating."""

    def __init__(self, page: Page) -> None:
        """Find the rating stars, one radio button for each half star."""
        super().__init__(page)
        self.rating_stars = page.get_by_role("group", name="Your rating", exact=True).get_by_role(
            "radio"
        )

    def open(self, album_id: int) -> None:
        """Open the page of the album with this id."""
        self.open_path(f"/albums/{album_id}")
