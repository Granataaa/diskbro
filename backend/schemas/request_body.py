"""Base schema of the JSON request bodies."""

import json

from pydantic import BaseModel, model_validator


class RequestBody(BaseModel):
    """JSON body of a request; one with a value that JSON cannot repeat is refused with a 422.

    Python's JSON parser accepts NaN, 1e400 (it becomes an infinity) and half of a surrogate pair
    ("\\ud800"), but the 422, which repeats the wrong input, would crash with a 500 when written.
    """

    @model_validator(mode="before")
    @classmethod
    def refuse_unwritable_values(cls, body: object) -> object:
        """Replace a body that cannot be written with its text.

        The text is always writable and is not an object, so every schema refuses it.
        """
        # FastAPI does not parse a body sent without a JSON content type. The 422 repeats it as
        # text, so the bytes that are not UTF-8 are replaced.
        if isinstance(body, bytes):
            return body.decode(errors="replace")
        try:
            # The same options as FastAPI's JSON response.
            json.dumps(body, allow_nan=False, ensure_ascii=False).encode()
        except ValueError:  # UnicodeEncodeError, for the surrogates, is a ValueError too.
            return json.dumps(body)
        return body
