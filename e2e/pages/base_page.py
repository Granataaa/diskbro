"""What every page of the app shares."""

from playwright.sync_api import Page


class BasePage:
    """Base of every Page Object: the main heading, and the way to open an address."""

    def __init__(self, page: Page) -> None:
        """Keep the browser page, and find its level 1 heading, whatever the text."""
        self.page = page
        self.heading = page.get_by_role("heading", level=1)

    def open_path(self, path: str) -> None:
        """Open a relative address of the app, such as `/login`."""
        self.page.goto(path)
