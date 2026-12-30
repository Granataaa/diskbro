# Seed data

The seed data is the starting catalogue of diskbro: 100 albums imported from Discogs and committed in the repo.
A script, run by hand, reads them from Discogs. The app never does: it reads only the seed file, to [load it into the database](#loading-into-the-database).

Two Discogs words: a **master** groups every edition of one album, and a **release** is one edition.
Everything here uses release ids.

## Files

| File | What it holds | Who writes it |
|---|---|---|
| `backend/data/album_list.json` | The albums to import, one per line: `release_id`, `artist`, `title` | People, by hand |
| `backend/data/albums.json` | The seed file: the data of those albums | Only the script `backend/discogs_import.py` |

`backend/seed_data.py` has the paths of both files (`ALBUM_LIST_FILE`, `SEED_FILE`) and the Pydantic models that read and check them.
To read the seed file from Python: `SEED_ALBUMS.validate_json(SEED_FILE.read_bytes())`.

`tests/test_seed_data.py` checks both committed files. CI fails when the seed file breaks the format below, when it does not match the list, or when a genre has fewer than 5 albums.

## Seed file format

A JSON array of albums, in the same order as the list.
The file is UTF-8, with a 2-space indent and LF line endings.

Every field is always there. A field with no value is `null`.

Album:

| Field | Type | Notes |
|---|---|---|
| `title` | string | Never empty |
| `artist` | string | Never empty; all the artists in one text |
| `year` | integer or null | Year of this edition; `null` when unknown |
| `genres` | array of strings | Names from [Genres](api-contract.md#genres) in the API contract, possibly empty |
| `label` | string or null | First label only; `null` for a self-released record or when Discogs gives no label |
| `cover_url` | string or null | Address of the full-size image on Discogs; `null` when the release has no images |
| `tracklist` | array of track objects | In Discogs order, possibly empty |
| `discogs_id` | integer | Discogs release id, never the master id; appears only once in the file |

Track object:

| Field | Type | Notes |
|---|---|---|
| `position` | string | Never empty; as Discogs gives it, e.g. `"A1"` |
| `title` | string | Never empty |
| `duration` | string or null | As Discogs gives it, e.g. `"3:45"`; `null` when unknown |

Example, with a shortened `cover_url`:

```json
{
  "title": "The Goldberg Variations",
  "artist": "Johann Sebastian Bach : Glenn Gould",
  "year": 1956,
  "genres": [
    "Classical"
  ],
  "label": "Columbia Masterworks",
  "cover_url": "https://i.discogs.com/….jpeg",
  "tracklist": [
    {
      "position": "A",
      "title": "Variations Nos. 1 Through 16",
      "duration": null
    },
    {
      "position": "B",
      "title": "Variations Nos. 17 Through 30",
      "duration": null
    }
  ],
  "discogs_id": 6915220
}
```

## Loading into the database

At startup, when the database has no albums, the app saves every album of the seed file.
Only albums count: a database with users and no albums is loaded, while a single album, even one added by a user, is enough to skip the loading.

The loading is all or nothing. When the file is missing or invalid, or saving fails, no album is saved and the app does not start. The next start tries again.
A database that already has albums does not need the file: the app does not read it.

**To load a changed seed file**: later changes to the file do not reach a database that already has albums. To reload a local database:

1. Stop the app.
2. Delete `diskbro.db`. This also deletes its users and ratings.
3. If `DISKBRO_SECRET_KEY` is set, change it. User ids restart from 1, so an old token would log in as someone else (see [Architecture](../.agents/docs/architecture.md)).
4. Start the app.

**To start without the seed**: set `DISKBRO_LOAD_SEED_DATA=false` in the environment or in `.env`.

**With several server processes** on a database with no albums, new or not, processes that start together can fail, because they all try to create the same tables or save the same albums. The same can happen on any database, even one with albums, at the first start after an update that adds a table. In both cases, start one first, and the others once it is running.
`uvicorn --workers` starts them all together: start the app once without that option, stop it, then start it with `--workers`.

## How the script converts Discogs data

- **All texts**: spaces at the start and at the end are removed. A text with only spaces counts as empty.
- **`year`**: `0`, which Discogs sends for an unknown year, becomes `null`.
- **`artist`**:
  - The number that Discogs adds to tell apart artists with the same name is removed: `Laufey (2)` becomes `Laufey`.
  - Several artists are joined with the word or sign that Discogs gives: `David Seville And The Chipmunks`, `Johann Sebastian Bach : Glenn Gould`.
  - There is no space before a comma: `Ry Cooder, Manuel Galbán`. When Discogs gives no word or sign, the script uses a comma.
- **`label`**: the first label, without the same kind of number: `ARC (3)` becomes `ARC`. A name that starts with `Not On Label`, which Discogs uses for self-released records, becomes `null`.
- **`cover_url`**: the image that Discogs marks as `primary`, or the first image when none is. The script saves only the address and downloads no image.
- **`duration`**: `""`, which Discogs sends for an unknown duration, becomes `null`.
- **`tracklist`**: only real tracks are saved.
  - A section title, such as `Side Uno`, is dropped.
  - A group of tracks is replaced by its tracks, with the group's name in front of each title: `Western Medley: The Yellow Rose Of Texas`. A group's name that already ends with a colon does not get a second one.
  - A duration written on the group is not saved.

## Covers

Discogs signs the cover addresses, and they open without a token.
We do not know if they expire. If they do, a new run of the script gives new ones. A database that already has albums must then be [reloaded](#loading-into-the-database) too, which deletes its users and ratings.
Pages that show a cover should have a fallback image for when it does not load.

## Run the script

You need a Discogs token in `.env`, as `DISKBRO_DISCOGS_TOKEN`. From the repo root:

```sh
uv run python -m backend.discogs_import
```

The script always reads the whole list and replaces the seed file at the end.
With 100 albums it takes about a minute and a half. A 60-second wait for the Discogs rate limit is normal, and the script logs it.

At the end it prints how many albums it saved, and the name and reason of each one it left out.

| Problem | What the script does | Exit status |
|---|---|---|
| Discogs does not have the release, or sends an unexpected answer | Leaves the album out and goes on | 0 |
| The album does not fit the format above, e.g. a genre that is not in the contract, or a track without a position | Leaves the album out and goes on | 0 |
| The release is already in the file | Leaves the second one out and goes on | 0 |
| The album list has a mistake, e.g. a missing field | Stops before any request, and shows the index of the wrong entry, counted from 0 | 1 |
| The token is missing or refused | Stops | 1 |
| Discogs cannot be reached, or the rate limit or a server error is still there after the retries | Stops, and names the album it was reading | 1 |
| There is no album to save | Stops | 1 |

When the script stops, the seed file does not change.

## Add or replace an album

1. Find the release on Discogs. Its id is the number in an address like `discogs.com/release/6276183`. The number in `discogs.com/master/5460` is a master id: do not use it.
2. Add or change the album's line in `backend/data/album_list.json`. Write the artist and title as [the script converts them](#how-the-script-converts-discogs-data).
3. [Run the script](#run-the-script). If it leaves an album out, correct or replace that album in the list and run it again.
4. Run `uv run pytest`, then the [E2E tests](../AGENTS.md#commands): their scenarios name some of these albums.
5. Commit both files, and any scenario you had to change.

If the test finds a different artist or title, compare the list with the seed file:

- If the seed file has another album, the id in the list is wrong. It is often a master id.
- If it is the right album with its name written differently, correct the name in the list.

Each genre needs at least 5 albums. Before you replace an album, check that its genres still have enough.

A local database that already has albums does not show the change until you [reload it](#loading-into-the-database).
