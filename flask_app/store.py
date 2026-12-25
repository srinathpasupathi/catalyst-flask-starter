"""The only file that talks to Catalyst."""
import logging
import secrets
import time

import zcatalyst_sdk
from requests import RequestException
from zcatalyst_sdk.exceptions import CatalystError

log = logging.getLogger("flask-starter")

TABLE = "FlaskNote"
COLUMNS = "slug, note_text, created_ms, owner_token"


class NoteExists(Exception):
    pass


class StoreError(Exception):
    pass


def store_for_request(request):
    # Pass the request every time, so calls run with the credentials of this
    # request. `req` must be a keyword: the first argument is an app name.
    # Admin scope: callers use an API key, so there is no Catalyst user whose
    # table permissions could apply.
    try:
        return NoteStore(zcatalyst_sdk.initialize(req=request, scope="admin"))
    except CatalystError as error:
        log.error("Catalyst SDK did not start: %s", describe(error))
        raise StoreError() from error


def describe(error):
    """Text for the log. str(error) also holds `value`, which can contain tokens."""
    if isinstance(error, CatalystError):
        return f"{error.code} (status {error.status_code})"
    return type(error).__name__


class NoteStore:
    def __init__(self, app):
        self._app = app

    def add(self, slug, text):
        """The unique column `slug` decides who gets the slug."""
        row = {
            "slug": slug,
            "note_text": text,
            "created_ms": int(time.time() * 1000),
            "owner_token": secrets.token_hex(16),
        }
        try:
            self._call(lambda: self._app.datastore().table(TABLE).insert_row(row))
        except StoreError:
            # The insert may have worked although the answer got lost.
            saved = self._find(slug)
            if saved is None:
                raise
            if saved["owner_token"] != row["owner_token"]:
                raise NoteExists() from None
        return _show(row)

    def get(self, slug):
        row = self._find(slug)
        return _show(row) if row else None

    def newest(self, limit, offset):
        # The first row is number 1 in ZCQL. One SELECT returns at most 300 rows.
        rows = self._query(
            f"SELECT {COLUMNS} FROM {TABLE} "
            f"ORDER BY created_ms DESC LIMIT {int(offset) + 1}, {int(limit)}"
        )
        return [_show(row) for row in rows]

    def _find(self, slug):
        # app.py lets only a-z, 0-9 and hyphens through. Check again here,
        # because the value goes into a query.
        if not slug.replace("-", "").isalnum() or not slug.isascii():
            raise ValueError("slug is not safe to use in a query")
        rows = self._query(f"SELECT {COLUMNS} FROM {TABLE} WHERE slug = '{slug}' LIMIT 1")
        return rows[0] if rows else None

    def _query(self, zcql):
        rows = self._call(lambda: self._app.zcql().execute_query(zcql))
        return [row[TABLE] for row in rows or []]

    def _call(self, action):
        try:
            return action()
        except (CatalystError, RequestException) as error:
            log.warning("Data Store call failed: %s", describe(error))
            raise StoreError() from error


def _show(row):
    # Numbers come back from Data Store as strings.
    return {"slug": row["slug"], "text": row["note_text"], "created_ms": int(row["created_ms"])}
