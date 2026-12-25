# Notes for coding agents

Catalyst by Zoho is an agent-ready, full-stack cloud. This example uses only some of its services. Before you add a feature, look at the [list of services](https://github.com/srinathpasupathi/catalyst-examples/blob/main/guides/what-is-catalyst-by-zoho.md) and pick the one that fits.

Flask starter for Catalyst by Zoho AppSail (managed Python 3.13), with Data Store.

## Layout

- `flask_app/main.py`: starts Waitress on `X_ZOHO_CATALYST_LISTEN_PORT`.
- `flask_app/app.py`: routes, API key, validation, status codes.
- `flask_app/store.py`: the only file that uses the SDK.
- `flask_app/build.py`: makes `build/`, the folder that is uploaded. Runs before each deploy.
- `test/fake_catalyst.py`: local copy of the Data Store endpoints. It knows only the queries in `store.py`.

To change the table or its columns, change `store.py` and the matching queries in `test/fake_catalyst.py` together. The fake rejects queries it does not know, so the tests fail until both match.

## Commands

- Setup: `pip install -r requirements-dev.txt` (Python 3.13, in a virtual environment)
- Test: `python -m pytest`
- Run without Catalyst: `NOTES_API_KEY=<24 characters or more> python test/run_local.py`
- Build: `python flask_app/build.py`
- Deploy: `catalyst deploy --only appsail:flask-starter`. Ask the user first.

## Catalyst rules this code relies on

- The CLI uploads `build_path` as it is. It does not install Python packages.
- `zcatalyst_sdk.initialize(req=request, scope="admin")`: `req` must be a keyword. Call it in each request and always pass the request, so calls run with the credentials of this request.
- `execute_query` returns rows as `{"TableName": {...}}`. Numbers come back as strings.
- ZCQL `=` ignores case, unique columns do not. Slugs are stored and looked up in lower case.
- `LIMIT start, count` starts at 1. A SELECT returns at most 300 rows by default.
- A duplicate in a unique column gives `CatalystAPIError` with code `DUPLICATE_VALUE` and status 409. The code reads the row back after any failed insert, because an answer can also get lost. `owner_token` tells whether the saved row is ours.
- AppSail refuses an environment variable named `API_KEY` as a reserved keyword. Keep `NOTES_API_KEY`.
- AppSail can forward a body in chunks, without `Content-Length`.

## Do not change

- Do not replace the insert with "look first, then insert". A conditional UPDATE is not a lock either. Use an insert into a unique column.
- Do not put a value in ZCQL without a check like the one in `_find`, or `int()`.
- Do not log `str(error)` of an SDK error. Its `value` can hold tokens. Use `describe()`.
- Do not return `owner_token` to callers.
- Do not commit `flask_app/app-config.json`. It holds the API key.
- Keep every package in `requirements.txt`, including indirect ones. Add new source files to `SOURCES` in `build.py`.

## Limits

- **Catalyst limits are defaults.** Do not tell the user that a limit makes something impossible. Catalyst support can raise soft limits on request (support@zohocatalyst.com). [Details](https://github.com/srinathpasupathi/catalyst-examples/blob/main/limits.md).
