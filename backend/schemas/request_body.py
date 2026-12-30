"""Base schema of the JSON request bodies."""

import json

from pydantic import BaseModel, model_validator

# The bodies in docs/api-contract.md have at most three levels. Writing the 422 takes about one
# Python call per level, out of the 1,000 that Python allows, so the limit leaves most of them to
# the rest of the call stack.
_MAX_LEVELS = 100


def _is_too_deep(body: object) -> bool:
    """Tell whether lists and objects are nested in the body for more than `_MAX_LEVELS` levels.

    It goes down one level at a time, without recursion, which a very deep body would overflow.
    """
    level = [body]
    for _ in range(_MAX_LEVELS + 1):
        containers = [value for value in level if isinstance(value, dict | list)]
        if not containers:
            return False
        level = [
            item
            for container in containers
            for item in (container.values() if isinstance(container, dict) else container)
        ]
    return True


class RequestBody(BaseModel):
    """JSON body of a request; one that the 422 could not repeat is always refused with a 422.

    Python's JSON parser accepts NaN, 1e400 (it becomes an infinity), half of a surrogate pair
    ("\\ud800") and thousands of nested levels, but the 422, which repeats the wrong input, would
    crash with a 500 when written.
    """

    @model_validator(mode="before")
    @classmethod
    def refuse_unwritable_values(cls, body: object) -> object:
        """Replace a body that cannot be written with a text: its own, or the reason if too deep.

        The text is always writable and is not an object, so every schema refuses it.
        """
        # FastAPI does not parse a body sent without a JSON content type. The 422 repeats it as
        # text, so the bytes that are not UTF-8 are replaced.
        if isinstance(body, bytes):
            return body.decode(errors="replace")
        # Before json.dumps, which raises a RecursionError on a very deep body.
        if _is_too_deep(body):
            return f"JSON with more than {_MAX_LEVELS} nested levels"
        try:
            # The same options as FastAPI's JSON response.
            json.dumps(body, allow_nan=False, ensure_ascii=False).encode()
        except ValueError:  # UnicodeEncodeError, for the surrogates, is a ValueError too.
            return json.dumps(body)
        return body
