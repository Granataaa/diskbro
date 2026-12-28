"""Comparison of texts without capitals and accents."""

import unicodedata


def search_key(text: str) -> str:
    """Return the form of a text used to search and sort: no capitals, no accents.

    A letter that is not a plain letter plus an accent, such as "ø", stays as it is.
    """
    decomposed = unicodedata.normalize("NFD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))
