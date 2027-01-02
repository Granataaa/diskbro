# API contract

This file is the HTTP API contract shared by the FastAPI backend and the React frontend of diskbro.
Any change to it goes through a pull request reviewed by both team members.
FastAPI's generated `/docs` page shows what is implemented; this file shows what is agreed.

## Conventions

### Prefix

Every API route is under the `/api` prefix: `backend/main.py` mounts every API router with `prefix="/api"`.
The paths in this file are full paths, prefix included.

### Naming

Every JSON field name, in requests and in responses, is snake_case (`cover_url`, `rating_count`).
Neither side converts to or from camelCase.

### IDs and timestamps

IDs are integers.

Timestamps are ISO 8601 strings in UTC with a `Z` suffix, e.g. `2026-12-09T10:00:00Z`.
SQLite returns datetimes without a time zone, which FastAPI would otherwise send as `2026-12-09T10:00:00`, and browsers read that as local time.

### Authentication

Protected endpoints read the header:

```
Authorization: Bearer <access_token>
```

The token comes from [Log in](#log-in).
A missing, invalid or expired token gives `401 {"detail": "Not authenticated"}` with the response header `WWW-Authenticate: Bearer`.

There is no logout endpoint: logging out means the frontend discards the token.

The token is a JWT signed by the backend, valid for 7 days from login and never renewed.
Clients treat it as opaque text; the frontend stores it in `localStorage`.

### Errors

Errors use FastAPI's default body, unchanged; there is no custom error handler.
Every error except `500` has a JSON body, in one of two forms.
An unexpected server error is the exception: `500` with the plain-text body `Internal Server Error`, not JSON.

Every error except 422 and 500 has a `detail` string:

```json
{"detail": "Album not found"}
```

Every 422 has a `detail` list, one item per problem found:

```json
{
  "detail": [
    {
      "type": "greater_than_equal",
      "loc": ["query", "page"],
      "msg": "Input should be greater than or equal to 1",
      "input": "0",
      "ctx": {"ge": 1}
    }
  ]
}
```

- Each item has `type`, `loc`, `msg`, `input` and, optionally, `ctx`.
- `ctx` holds the parameters of the rule that failed, e.g. `{"ge": 1}` for `greater_than_equal`, `{"le": 100}` for `less_than_equal`, `{"error": "..."}` for `json_invalid`. It is absent for types without parameters, such as `missing` and `int_parsing`.
- Input rules checked outside the schema (e.g. the extra album rules of #19) build the same list items.
- Duplicates are 409, not 422.
- A non-integer path id (e.g. `/api/albums/abc`) is a 422 `int_parsing` error, not a 404.
- A request body that contains, anywhere in it, a non-finite number (`NaN`, `Infinity`, `-Infinity`, or a number with an exponent or decimals that is too large for a float, such as `1e400`), half of a surrogate pair (e.g. `"\ud800"` alone) or lists and objects nested more than 100 levels deep is a 422, even in a field that the endpoint does not use. A full pair, such as `"\ud83c\udfb5"` (`🎵`), is a normal character. The body itself is the first level: `{"x": [1]}` has two. A body nested so deep that it cannot be read is a 400, see [Status codes](#status-codes).

Fixed `detail` texts:

| Status | When | `detail` |
|---|---|---|
| 400 | JSON body that cannot be read (FastAPI default) | `"There was an error parsing the body"` |
| 401 | Protected endpoint, token missing, invalid or expired (header `WWW-Authenticate: Bearer`) | `"Not authenticated"` |
| 401 | Log in with a wrong username or password | `"Invalid username or password"` |
| 404 | Album does not exist | `"Album not found"` |
| 404 | Rating does not exist | `"Rating not found"` |
| 404 | Unknown route (FastAPI default) | `"Not Found"` |
| 409 | Register with a taken username | `"Username already taken"` |
| 409 | Add an album that already exists | `"Album already exists"` |
| 429 | Log in after too many failed logins (header `Retry-After: <seconds>`) | `"Too many failed logins"` |
| 503 | Similar albums while the language model is not available | `"Similar albums not available"` |

**The frontend decides on the status code only, never on the `detail` text.**

### Status codes

| Status | Meaning |
|---|---|
| 200 | OK |
| 201 | Created |
| 204 | Deleted, no body |
| 400 | JSON body that cannot be read: bytes that cannot be decoded, an integer of more than 4,300 digits, or thousands of nested levels (how many depends on the operating system) |
| 401 | Not logged in, or token missing, invalid or expired; also wrong credentials on log in |
| 404 | Resource not found |
| 409 | Conflict: username taken, duplicate album |
| 422 | Validation error: every input rule, including those checked outside the schema and those #19 adds |
| 429 | Too many failed logins |
| 500 | Unexpected server error; plain-text body, not JSON |
| 503 | Similar albums not available yet: the language model is missing or still being downloaded |

**A 400 is only for a body that cannot be read.** Text that is not valid JSON, or that breaks an input rule, is a 422.

### Pagination

Paginated endpoints take these query params:

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `page` | integer | no | `1` | ≥ 1 |
| `page_size` | integer | no | `20` | 1–100 |

They respond with this envelope:

```json
{
  "items": [],
  "total": 42,
  "page": 1,
  "page_size": 20
}
```

- `total` counts all matching items, not just this page.
- A page past the end gives 200 with empty `items`.
- `page` or `page_size` out of range gives 422.

Paginated endpoints: [List albums](#list-albums), [List my ratings](#list-my-ratings), [Get the rankings](#get-the-rankings).

## Album shapes

### Album detail

| Field | Type | Notes |
|---|---|---|
| `id` | integer | |
| `title` | string | |
| `artist` | string | |
| `year` | integer or null | Release year |
| `genres` | array of strings | Names from [Genres](#genres), possibly empty |
| `label` | string or null | |
| `cover_url` | string or null | |
| `tracklist` | array of track objects | Possibly empty |
| `discogs_id` | integer or null | Discogs release id, not the master id; `null` for albums added by users |
| `average_rating` | number or null | See [Average rating](#average-rating) |
| `rating_count` | integer | See [Average rating](#average-rating) |

Track object:

| Field | Type | Notes |
|---|---|---|
| `position` | string | As Discogs gives it, e.g. `"A1"` |
| `title` | string | |
| `duration` | string or null | As Discogs gives it, e.g. `"3:45"`; `null` when unknown (Discogs sends `""`, the import converts it) |

There is no separate Discogs "styles" field.

```json
{
  "id": 1,
  "title": "Kind of Blue",
  "artist": "Miles Davis",
  "year": 1959,
  "genres": ["Jazz"],
  "label": "Columbia",
  "cover_url": "https://i.discogs.com/kind-of-blue.jpg",
  "tracklist": [
    {"position": "A1", "title": "So What", "duration": "9:22"},
    {"position": "A2", "title": "Freddie Freeloader", "duration": "9:46"},
    {"position": "A3", "title": "Blue In Green", "duration": "5:37"},
    {"position": "B1", "title": "All Blues", "duration": "11:33"},
    {"position": "B2", "title": "Flamenco Sketches", "duration": null}
  ],
  "discogs_id": 1365432,
  "average_rating": 4.3,
  "rating_count": 12
}
```

### Album summary

The subset of [Album detail](#album-detail) used in lists: `id`, `title`, `artist`, `year`, `genres`, `cover_url`, `average_rating`, with the same types.

```json
{
  "id": 1,
  "title": "Kind of Blue",
  "artist": "Miles Davis",
  "year": 1959,
  "genres": ["Jazz"],
  "cover_url": "https://i.discogs.com/kind-of-blue.jpg",
  "average_rating": 4.3
}
```

### Genres

The only genre names an album can have are the Discogs genres, spelled exactly like this:

- `Blues`
- `Brass & Military`
- `Children's`
- `Classical`
- `Electronic`
- `Folk, World, & Country`
- `Funk / Soul`
- `Hip Hop`
- `Jazz`
- `Latin`
- `Non-Music`
- `Pop`
- `Reggae`
- `Rock`
- `Stage & Screen`

The add-album form offers this list, not [List genres](#list-genres), which returns only the genres already used by an album.

### Average rating

- `average_rating` is computed by the backend and rounded half up to 1 decimal (`3.7`; `3.25` → `3.3`).
- `average_rating` is `null` when the album has no ratings.
- `rating_count` is the number of ratings, `0` when none.
- The frontend shows `average_rating` as received, without rounding it again.

## Albums

### List albums

`GET /api/albums`

**Login:** not required.

**Query params:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `q` | string | no | – | Substring of the title OR the artist, ignoring capitals, accents and the spaces around it; only spaces is like no `q` |
| `genre` | string | no | – | Exact genre name |
| `year` | integer | no | – | Exact release year |
| `label` | string | no | – | Exact label name |
| `page` | integer | no | `1` | See [Pagination](#pagination) |
| `page_size` | integer | no | `20` | See [Pagination](#pagination) |

The filters are combined with AND.
An integer `year` that the database cannot store gives `200` with empty `items`.
Albums are sorted by title A→Z, ignoring capitals and accents, then by `id` ascending.

**Success:** `200`, a [paginated](#pagination) list of [Album summary](#album-summary).

```json
{
  "items": [
    {
      "id": 1,
      "title": "Kind of Blue",
      "artist": "Miles Davis",
      "year": 1959,
      "genres": ["Jazz"],
      "cover_url": "https://i.discogs.com/kind-of-blue.jpg",
      "average_rating": 4.3
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

**Errors:**

- `422` → bad `page`, `page_size` or `year` → validation error list, see [Errors](#errors).

### Get an album

`GET /api/albums/{id}`

**Login:** not required.

**Path params:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `id` | integer | yes | – | Album ID |

**Success:** `200`, an [Album detail](#album-detail).

```json
{
  "id": 1,
  "title": "Kind of Blue",
  "artist": "Miles Davis",
  "year": 1959,
  "genres": ["Jazz"],
  "label": "Columbia",
  "cover_url": "https://i.discogs.com/kind-of-blue.jpg",
  "tracklist": [
    {"position": "A1", "title": "So What", "duration": "9:22"}
  ],
  "discogs_id": 1365432,
  "average_rating": 4.3,
  "rating_count": 12
}
```

**Errors:**

- `404` → the album does not exist → `"Album not found"`.
- `422` → `id` is not an integer → validation error list, see [Errors](#errors).

### Add an album

`POST /api/albums`

**Login:** required.

**Body:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `title` | string | yes | – | |
| `artist` | string | yes | – | |
| `year` | integer or null | no | `null` | Release year |
| `genres` | array of strings | no | `[]` | Each one a name from [Genres](#genres), matched exactly, case included |
| `label` | string or null | no | `null` | |
| `cover_url` | string or null | no | `null` | |
| `tracklist` | array of track objects | no | `[]` | Track object as in [Album detail](#album-detail) |

These are the [Album detail](#album-detail) fields without `id`, `discogs_id`, `average_rating` and `rating_count`.

**Detailed validation rules (lengths, year range, URL format) are defined by #19.**

```json
{
  "title": "Kind of Blue",
  "artist": "Miles Davis",
  "year": 1959,
  "genres": ["Jazz"],
  "label": "Columbia",
  "cover_url": null,
  "tracklist": [
    {"position": "A1", "title": "So What", "duration": "9:22"}
  ]
}
```

**Success:** `201`, the new [Album detail](#album-detail), with `discogs_id: null`, `average_rating: null` and `rating_count: 0`.

```json
{
  "id": 2,
  "title": "Kind of Blue",
  "artist": "Miles Davis",
  "year": 1959,
  "genres": ["Jazz"],
  "label": "Columbia",
  "cover_url": null,
  "tracklist": [
    {"position": "A1", "title": "So What", "duration": "9:22"}
  ],
  "discogs_id": null,
  "average_rating": null,
  "rating_count": 0
}
```

**Errors:**

- `401` → token missing, invalid or expired → `"Not authenticated"`.
- `409` → an album with the same `title` and the same `artist` exists, compared case-insensitively and ignoring leading and trailing spaces → `"Album already exists"`.
- `422` → invalid body, or a genre outside [Genres](#genres) (e.g. `jazz`) → validation error list, see [Errors](#errors).

## Filter options

### List genres

`GET /api/genres`

**Login:** not required.

**Success:** `200`, a plain JSON array (not paginated) of the distinct genre names of the albums in the database, sorted A→Z, case-insensitive.

```json
["Electronic", "Jazz", "Rock"]
```

**Errors:** none specific to this endpoint.

### List labels

`GET /api/labels`

**Login:** not required.

**Success:** `200`, a plain JSON array (not paginated) of the distinct label names of the albums in the database, sorted A→Z, ignoring capitals and accents.
Albums without a label add nothing: `null` never appears in the list.

```json
["Blue Note", "Columbia", "Warp"]
```

**Errors:** none specific to this endpoint.

### List years

`GET /api/years`

**Login:** not required.

**Success:** `200`, a plain JSON array (not paginated) of the distinct release years of the albums in the database, newest first.
Albums without a year add nothing: `null` never appears in the list.

```json
[2023, 1997, 1959]
```

**Errors:** none specific to this endpoint.

## Auth

For how protected endpoints receive the token, see [Authentication](#authentication).

### Register

`POST /api/auth/register`

**Login:** not required.

**Body:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `username` | string | yes | – | 3–30 characters among `A-Z a-z 0-9 _ -` |
| `password` | string | yes | – | 8–64 characters, with at least one capital letter and one special character (not a letter, a digit or a space) |

- Lengths count characters, not bytes: an emoji such as `🎵` is one.
- Nothing is trimmed: a username with a space at the start is a 422.
- Usernames that differ only in capital letters are the same username; responses return the spelling typed at registration.

```json
{"username": "alice", "password": "<password>"}
```

**Success:** `201`, the new user.

```json
{"id": 1, "username": "alice"}
```

**Errors:**

- `409` → the username is already taken, in any capitalisation → `"Username already taken"`.
- `422` → invalid body → validation error list, see [Errors](#errors).

### Log in

`POST /api/auth/login`

**Login:** not required.

**Body:** JSON, not a form.

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `username` | string | yes | – | In any capitalisation |
| `password` | string | yes | – | |

The [registration](#register) rules do not apply: a value that breaks them is a 401, not a 422.
The exception is a value that no request body can contain, which is a 422, see [Errors](#errors).

```json
{"username": "alice", "password": "<password>"}
```

**Success:** `200`, the access token to send in the `Authorization` header.

```json
{"access_token": "<token>", "token_type": "bearer"}
```

**Errors:**

- `401` → wrong username or wrong password (same text for both) → `"Invalid username or password"`.
- `422` → a field is missing or is not a string, or the body contains a value that no request body can contain → validation error list, see [Errors](#errors).
- `429` → 10 failed logins of the same user in 5 minutes → `"Too many failed logins"`, also with the right password, until the 5 minutes end. The header `Retry-After` gives the seconds left. A successful login resets the count.

There is no logout endpoint, see [Authentication](#authentication).

## Users and profile

Only the logged-in user's own profile exists: there are no public endpoints for other users' profiles or ratings.

### Get the current user

`GET /api/users/me`

**Login:** required.

**Success:** `200`, the logged-in user. The header uses it to show the login state.

```json
{"id": 1, "username": "alice"}
```

**Errors:**

- `401` → token missing, invalid or expired → `"Not authenticated"`.

### List my ratings

`GET /api/users/me/ratings`

**Login:** required.

**Query params:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `page` | integer | no | `1` | See [Pagination](#pagination) |
| `page_size` | integer | no | `20` | See [Pagination](#pagination) |

**Success:** `200`, a [paginated](#pagination) list of the logged-in user's ratings, newest `rated_at` first, then by album `id` ascending.
Each item has `album` ([Album summary](#album-summary)), `score` (number) and `rated_at` (timestamp).
`rated_at` is set when the rating is created and updated when it is changed.

```json
{
  "items": [
    {
      "album": {
        "id": 1,
        "title": "Kind of Blue",
        "artist": "Miles Davis",
        "year": 1959,
        "genres": ["Jazz"],
        "cover_url": "https://i.discogs.com/kind-of-blue.jpg",
        "average_rating": 4.3
      },
      "score": 4.5,
      "rated_at": "2026-12-09T10:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

**Errors:**

- `401` → token missing, invalid or expired → `"Not authenticated"`.
- `422` → bad `page` or `page_size` → validation error list, see [Errors](#errors).

## Ratings

- Every rating endpoint requires login.
- A user has at most one rating per album.
- `score` is a JSON number from 0.5 to 5 in steps of 0.5 (0.5, 1, 1.5 … 5): half stars are allowed.
- All three endpoints return `404` `"Album not found"` when the album does not exist, and `401` `"Not authenticated"` without a valid token.

### Rate an album

`PUT /api/albums/{id}/rating`

**Login:** required.

**Path params:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `id` | integer | yes | – | Album ID |

**Body:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `score` | number | yes | – | 0.5–5, multiple of 0.5 |

```json
{"score": 4.5}
```

Creates the logged-in user's rating of the album, or replaces it.

**Success:** `200`, the score saved and the album's updated [average rating](#average-rating) and count.

```json
{"album_id": 1, "score": 4.5, "average_rating": 4.3, "rating_count": 12}
```

**Errors:**

- `401` → token missing, invalid or expired → `"Not authenticated"`.
- `404` → the album does not exist → `"Album not found"`.
- `422` → `score` is not a JSON number (a string such as `"4"`, a boolean), is not a multiple of 0.5 (e.g. `3.3`) or is outside 0.5–5; the body contains a value that no request body can contain; `id` is not an integer → validation error list, see [Errors](#errors). **Such a score is rejected, never coerced.**

### Get my rating

`GET /api/albums/{id}/rating`

**Login:** required.

**Path params:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `id` | integer | yes | – | Album ID |

**Success:** `200`, the logged-in user's rating of the album.

```json
{"score": 4.5}
```

**Errors:**

- `401` → token missing, invalid or expired → `"Not authenticated"`.
- `404` → the album does not exist → `"Album not found"`.
- `404` → the user has not rated the album → `"Rating not found"`.
- `422` → `id` is not an integer → validation error list, see [Errors](#errors).

### Delete my rating

`DELETE /api/albums/{id}/rating`

**Login:** required.

**Path params:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `id` | integer | yes | – | Album ID |

Removes the logged-in user's rating of the album.

**Success:** `204`, no body.

**Errors:**

- `401` → token missing, invalid or expired → `"Not authenticated"`.
- `404` → the album does not exist → `"Album not found"`.
- `404` → the user has no rating on the album → `"Rating not found"`.
- `422` → `id` is not an integer → validation error list, see [Errors](#errors).

## Rankings

### Get the rankings

`GET /api/rankings`

**Login:** not required.

**Query params:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `genre` | string | no | – | Exact genre name |
| `year_from` | integer | no | – | Release year, inclusive |
| `year_to` | integer | no | – | Release year, inclusive |
| `page` | integer | no | `1` | See [Pagination](#pagination) |
| `page_size` | integer | no | `20` | See [Pagination](#pagination) |

- The period is a release-year range: `year_from` to `year_to`, both inclusive.
- Only albums with at least one rating appear.
- Albums are ordered by a weighted score, `ranking_score`, so that an album with few high ratings does not easily outrank one with many: with a site average of 3.5, one 5-star rating ranks below a hundred ratings averaging 4.9. See [Ranking score](#ranking-score).
- Order:
  1. highest `ranking_score` first — the rounded value returned, so albums showing the same score fall through to the next rules;
  2. then higher `rating_count`;
  3. then title A→Z, ignoring capitals and accents;
  4. then `id` ascending.
- `year_from` greater than `year_to` gives `200` with empty `items`.
- A `year_from` or `year_to` that the database cannot store is compared like any other integer: never a `422` or a `500`.
- `position` is 1-based across pages: page 2 with `page_size` 20 starts at position 21.

**Success:** `200`, a [paginated](#pagination) list. Each item has `position` (integer), `album` ([Album summary](#album-summary)), `ranking_score` (number) and `rating_count` (integer).

```json
{
  "items": [
    {
      "position": 1,
      "album": {
        "id": 1,
        "title": "Kind of Blue",
        "artist": "Miles Davis",
        "year": 1959,
        "genres": ["Jazz"],
        "cover_url": "https://i.discogs.com/kind-of-blue.jpg",
        "average_rating": 4.3
      },
      "ranking_score": 4.06,
      "rating_count": 12
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

**Errors:**

- `422` → bad `year_from`, `year_to`, `page` or `page_size` → validation error list, see [Errors](#errors).

### Ranking score

`ranking_score` is a Bayesian average: each album's average is pulled toward the average of the whole site, and the pull fades as the album gets more ratings.

```
ranking_score = (v × R + m × C) / (v + m)
```

| Symbol | Meaning |
|---|---|
| `v` | The album's `rating_count` |
| `R` | The album's average score, not rounded |
| `C` | The average of every score in the database, across all albums, not rounded; always the whole site, also when `genre`, `year_from` or `year_to` filter the rankings |
| `m` | `5`, a fixed constant: the number of ratings at which the album's own average and the site average weigh the same |

- `ranking_score` is rounded half up to 2 decimals.
- `album.average_rating` stays the album's real average (see [Average rating](#average-rating)): the frontend shows it, while `ranking_score` only sets the order.

Example with `C = 3.5`: an album with 1 rating of 5 scores (1 × 5 + 5 × 3.5) / 6 = `3.75`; an album with 100 ratings averaging 4.9 scores (100 × 4.9 + 5 × 3.5) / 105 = `4.83`, and ranks above it.

## Similar albums

### List similar albums

`GET /api/albums/{id}/similar`

**Login:** not required.

**Path params:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `id` | integer | yes | – | Album ID |

**Query params:**

| Name | Type | Required | Default | Notes |
|---|---|---|---|---|
| `limit` | integer | no | `5` | 1–20 |

**Success:** `200`, a plain JSON array (not paginated) of [Album summary](#album-summary), most similar first. It never contains the album itself.

- Albums are compared by genres and decade only. Albums with the same genres (in any order) and the same decade are always equally similar.
- Equally similar albums are ordered by closest release year, then by lower `id`; those without a year come after those with one. When the requested album has no year, only the `id` decides.
- An album with neither genres nor a year gives `[]`, also while the language model is not available, and never appears in the list of another album.

```json
[
  {
    "id": 7,
    "title": "Somethin' Else",
    "artist": "Cannonball Adderley",
    "year": 1958,
    "genres": ["Jazz"],
    "cover_url": "https://i.discogs.com/somethin-else.jpg",
    "average_rating": 4.1
  }
]
```

**Errors:**

- `404` → the album does not exist → `"Album not found"`.
- `422` → bad `limit`, or `id` is not an integer → validation error list, see [Errors](#errors).
- `503` → the language model is not available → `"Similar albums not available"`. A later request can succeed. The `404` and the `422` are given also while the model is not available.

## Health

### Check health

`GET /api/health`

**Login:** not required.

**Success:** `200`, exactly as `backend/api/health.py` returns it today.

```json
{"status": "ok"}
```

**Errors:**

- `500` → the database is unreachable → plain-text body `Internal Server Error`.
