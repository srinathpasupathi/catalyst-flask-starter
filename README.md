# Flask starter for Catalyst by Zoho

A small Flask app that you can deploy to Catalyst by Zoho AppSail as it is, or use as a pattern to move your own Flask app there.

I work on Catalyst at Zoho. This is my own example, not an official Zoho product.

**About Catalyst by Zoho:** it is an [agent-ready, full-stack cloud](https://catalyst.zoho.com/). One project brings front-end hosting, functions, app hosting, databases, file storage, sign-in, jobs, events and AI services. Coding agents can work with it through [agent skills](https://catalyst.zoho.com/catalyst-agent-skills.html), an [MCP server](https://docs.catalyst.zoho.com/en/ai-toolkit/catalyst-mcp-server/overview/) and a [CLI mode without prompts](https://docs.catalyst.zoho.com/en/ai-toolkit/ni-cli/motivation/).

What is in it:

- Flask 3.1 behind Waitress, a real WSGI server, on the managed Python 3.13 runtime.
- One small feature: short notes with a name of their own, stored in Data Store through the Catalyst Python SDK.
- A build script that puts the Linux packages into the upload, also when you deploy from a Mac or a Windows PC.
- A [checklist](#move-your-own-flask-app) for moving an app you already have.

## Status

Measured on 25 December 2026 in the Development environment (India data centre). The commands and outputs are in [RESULTS.md](RESULTS.md).

- **Run live:** the setup steps below, all routes, wrong input, a missing and a wrong key, slugs that differ only in case, 5000 characters in Hindi script, bodies with and without `Content-Length`, paging, and 9 rounds of 20 overlapping requests for one slug.
- **Tested locally only:** a lost answer to an insert, storage errors, and separate credentials for each request. The 41 automated tests use the real Python SDK (1.6.0) against a small fake Data Store.
- **Not tested:** the Production environment, Windows, long uptime, and more than 20 requests at once.

## How it fits together

```
client -- X-API-Key --> AppSail (Python 3.13)
                          main.py   Waitress, the port
                          app.py    Flask routes, API key, validation
                          store.py  Python SDK calls
                            |
                          Data Store: FlaskNote
```

## Quickest way

Clone this repo, open it in Claude Code, Codex or Cursor, and paste the prompt from [PROMPT.md](PROMPT.md).

## Deploy it yourself

You need a Catalyst project, the Catalyst CLI (`npm install -g zcatalyst-cli`, then `catalyst login`) and Python 3.13 with pip.

1. In the Catalyst console, open Data Store and create a table named `FlaskNote`. The names have to match exactly.

   | Column | Type | Settings |
   |---|---|---|
   | `slug` | Var Char, 50 | **Is Unique**, Is Mandatory |
   | `note_text` | Text | Is Mandatory |
   | `created_ms` | BigInt | Is Mandatory |
   | `owner_token` | Var Char, 50 | Is Mandatory |

   The app uses admin scope, so no other role needs access. Clear the permissions of App User for this table.

2. Clone this repo and make a virtual environment in its folder.

   ```sh
   python3.13 -m venv .venv && . .venv/bin/activate
   pip install -r requirements-dev.txt
   ```

   On Windows, the first line is `py -3.13 -m venv .venv` and then `.venv\Scripts\activate`.

3. Copy the config (`copy` on Windows) and make an API key.

   ```sh
   cp flask_app/app-config.example.json flask_app/app-config.json
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Set `NOTES_API_KEY` in `app-config.json` to that value. Git ignores the file. The app does not accept keys shorter than 24 characters.

4. Link the folder to your project. Check afterwards that the content of `catalyst.json` is unchanged. The project ID is in the [General settings](https://docs.catalyst.zoho.com/en/getting-started/set-up-a-catalyst-project/general-settings/) of your project, and the org ID is part of the [console URL](https://docs.catalyst.zoho.com/en/getting-started/catalyst-organizations/).

   ```sh
   catalyst init --org YOUR_ORG_ID -p YOUR_PROJECT_ID -ni
   ```

5. Deploy, with the virtual environment still active. The CLI first runs `python build.py`, then uploads `flask_app/build` and prints the URL of the app.

   ```sh
   catalyst deploy --only appsail:flask-starter
   ```

6. Open `/health` on that URL. It answers `{"status":"ok"}`. The first answer after a deploy took about 1.4 seconds in the test, later ones about 0.1.

## Run it on your computer

Tests:

```sh
python -m pytest
```

The app at `http://127.0.0.1:9000`, without Catalyst. Notes stay in memory and are lost when you stop it.

```sh
NOTES_API_KEY=local-key-for-trying-things python test/run_local.py
```

In PowerShell, run `$env:NOTES_API_KEY="local-key-for-trying-things"` first, and then `python test/run_local.py`.

## API

```sh
URL=http://127.0.0.1:9000   # or your AppSail URL
KEY=local-key-for-trying-things

curl -X POST "$URL/notes" -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"slug":"first-note","text":"Hello from Flask"}'

curl "$URL/notes/first-note" -H "X-API-Key: $KEY"

curl "$URL/notes?limit=20&offset=0" -H "X-API-Key: $KEY"
```

| Route | What it does |
|---|---|
| `GET /`, `GET /health` | Open to everyone. They do not touch Data Store |
| `POST /notes` | Create. `slug` is 1 to 50 letters, digits or hyphens, `text` up to 5000 characters |
| `GET /notes/{slug}` | One note |
| `GET /notes?limit=20&offset=0` | Newest first. `more` says whether there is another page |

| Status | Meaning |
|---|---|
| 400 | The input is not valid |
| 401 | Missing or wrong key |
| 409 | The slug is taken. If the answer to an earlier try got lost, the note can be your own: read it and compare |
| 413 | The body is larger than 32 KB. Above 256 KB the answer is not JSON, and its body can be empty |
| 503 | Storage failed, or `NOTES_API_KEY` is not set up |

## Packages for Linux, from a Mac or Windows PC

The CLI zips the build folder and uploads it. It does not run `pip`, so the packages have to be in the folder. A plain `pip install -t build` takes files for your own computer. Compiled code for macOS or Windows does not load on AppSail. Flask's dependency MarkupSafe then falls back to slower Python code, but a package like NumPy or `cryptography` does not work at all.

`flask_app/build.py` asks pip for Linux files instead:

```sh
pip install --platform manylinux2014_x86_64 --implementation cp --python-version 3.13 \
  --only-binary=:all: --no-deps --requirement requirements.txt --target build
```

- `--python-version` has to match `stack` in `app-config.json` (`python_3_13`).
- `--no-deps` means that `requirements.txt` has to list everything, also what your packages need. After a change, run `pip freeze` in a clean environment and copy the versions. CI starts the build with nothing else installed, so a missing package shows up there.
- A package that has no Linux wheel makes the build stop with an error. Look for another version of it.

## Move your own Flask app

- [ ] **Port.** Listen on `0.0.0.0` and on the port in `X_ZOHO_CATALYST_LISTEN_PORT`. AppSail stops an instance that [does not listen within 10 seconds](https://docs.catalyst.zoho.com/en/serverless/help/appsail/appsail-basics/) by default, so load large files later, not on import.
- [ ] **Server.** Replace `app.run()` with a WSGI server, as in `main.py`. With another server that takes the port on the command line, wrap `command` in a shell. AppSail [does not start one by itself](https://docs.catalyst.zoho.com/en/serverless/help/appsail/appsail-configurations/): `sh -c 'python3 -m gunicorn -b 0.0.0.0:${X_ZOHO_CATALYST_LISTEN_PORT} app:app'`.
- [ ] **Your files.** Add your modules, `templates` and `static` to `SOURCES` in `build.py`. This starter has static files switched off: remove `static_folder=None` in `app.py` if you need them.
- [ ] **Bodies without `Content-Length`.** AppSail forwarded request bodies in chunks, without that header, on 25 December 2026. Do not require it. Limit the size while reading: `max_request_body_size` in Waitress and `MAX_CONTENT_LENGTH` in Flask do that. Give Waitress the higher limit, so that Flask can answer in JSON.
- [ ] **No lasting local disk.** Instances come and go, and there can be several at once. SQLite files, uploads and sessions on disk get lost. Use Data Store for rows and Stratus for files. The same goes for values kept in memory.
- [ ] **Configuration.** Put settings in `env_variables` in `app-config.json` and read them with `os.getenv`. Do not commit that file. Keep all variables in it, because a deploy can replace the ones that you added in the console. Set your Flask `SECRET_KEY` this way too, or each instance makes its own sessions.
- [ ] **Long requests.** AppSail stops a request [after 30 seconds](https://docs.catalyst.zoho.com/en/faq/serverless/appsail-resource-limits/) by default. Move longer work to a job function.
- [ ] **Health check.** Keep one open route that does not call a database, like `/health`. Use it after a deploy and for your uptime monitor.
- [ ] **Logs.** Log to standard output or standard error, not to a file, and keep `-u` in the command. In the console, open DevOps, then Logs, set Log Type to Application and [select the service](https://docs.catalyst.zoho.com/en/faq/serverless/appsail-execution-failed/). Lines from `logging` and `print` both showed up there in the test.
- [ ] **Catalyst SDK.** Call `zcatalyst_sdk.initialize(req=request, scope=...)` inside each request, and always pass the request.

## Things that can catch you out

- AppSail refuses some names for environment variables. On 25 December 2026, a deploy with `API_KEY` stopped with `environment_variables must not contain reserved keywords`. That is why this app uses `NOTES_API_KEY`.
- The first argument of `initialize()` is an app name, so `initialize(request)` is wrong. Write `req=request`.
- ZCQL `=` ignores upper and lower case, but a unique column does not (measured on 25 December 2026 in the Development environment). The app stores every slug in lower case. Do the same with any key that people type.
- Two requests can ask for the same slug at the same time. The insert into the unique column decides, not a check beforehand. Without **Is Unique** on `slug`, both would be saved.
- In ZCQL, `LIMIT 1, 20` starts at the first row. One SELECT returns at most 300 rows by default.
- Notes that are added while you page move the others down, so a note can show up twice.
- Anyone with the API key can read and add everything. There are no users or roles.
- `python build.py` needs the virtual environment. On a Mac without one, there may be no command named `python`.

## When not to use this

- Your app needs connections that stay open, such as WebSockets. A request has to finish within 30 seconds by default.
- Your app depends on PostgreSQL or MySQL features. Data Store has its own query language, ZCQL.
- You only need one or two small endpoints. A Catalyst function is less to look after.

## Limits

Limits of Catalyst itself that this repo mentions are defaults or what one test project showed, not fixed ceilings. Catalyst support can raise soft limits on request: write to support@zohocatalyst.com with your project, the limit and the number you need. See [Catalyst limits and how to raise them](https://github.com/srinathpasupathi/catalyst-examples/blob/main/limits.md).

## Related examples

- [catalyst-django-starter](https://github.com/srinathpasupathi/catalyst-django-starter): deploy a Django app, or move your own
- [catalyst-express-starter](https://github.com/srinathpasupathi/catalyst-express-starter): deploy an Express app, or move your own
- [catalyst-spring-boot-starter](https://github.com/srinathpasupathi/catalyst-spring-boot-starter): deploy a Spring Boot app, or move your own
- [catalyst-crud-quickstart](https://github.com/srinathpasupathi/catalyst-crud-quickstart): start here: the smallest REST API with a database

All examples, sorted by what you want to build: [catalyst-examples](https://github.com/srinathpasupathi/catalyst-examples).

## License

MIT
