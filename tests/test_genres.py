"""Tests of the genre names an album can have."""

import re
from pathlib import Path
from typing import get_args

from backend.genres import Genre

CONTRACT = Path(__file__).parents[1] / "docs" / "api-contract.md"


def test_genres_are_the_ones_of_the_contract() -> None:
    # Arrange
    contract = CONTRACT.read_text(encoding="utf-8")
    section = contract.split("\n### Genres\n")[1].split("\n### ")[0]

    # Act
    names = re.findall(r"^- `(.+)`$", section, re.MULTILINE)

    # Assert
    assert list(get_args(Genre)) == names
