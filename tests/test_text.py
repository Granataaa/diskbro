"""Tests of the comparison of texts."""

import pytest

from backend.text import search_key


@pytest.mark.parametrize(
    ("text", "expected"), [("MILES", "miles"), ("Björk", "bjork"), ("Mø", "mø")]
)
def test_search_key_drops_capitals_and_accents_only(text: str, expected: str) -> None:
    # Act
    key = search_key(text)

    # Assert
    assert key == expected
