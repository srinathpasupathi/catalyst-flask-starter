# Test results

What happened when this starter ran on a real Catalyst project, on 25 December 2026.
I work on Catalyst at Zoho. The tests were run with Claude Code.

## Setup

| | |
|---|---|
| Catalyst environment | Development, India data centre |
| App | AppSail, `python_3_13` (it ran Python 3.13.17 on x86_64), 512 MB |
| Deployed from | A Mac, with Python 3.13 and Catalyst CLI 1.27.2 |
| Data | Made-up notes |

One morning and one app, so treat the timings as examples, not as a guarantee.

## Setup time

From a fresh copy of the repo to the first answer, with the table already there and nothing in pip's cache:

| Step | Done after |
|---|---|
| Virtual environment and `pip install` | 6 s |
| `catalyst init` | 7 s |
| `catalyst deploy`, with `build.py` | 13 s |
| First answer from `/health` | 14 s |

Creating the table and the API key by hand comes on top. The build folder was 6 MB, about 1.6 MB as a zip.

```
$ catalyst deploy --only appsail:flask-starter
> python build.py
✔ DEPLOYMENT SUCCESSFUL: flask-starter
ℹ APPSAIL URL          : <your URL>
$ curl <your URL>/health
{"status":"ok"}
```

The first answer after each of the deploys took 1.4 to 1.6 seconds, the ones after it about 0.12 seconds. Reading a page of notes took 0.2 to 0.3 seconds.

## What failed first

The first version called its variable `API_KEY`. The deploy stopped:

```
HTTP Error: 400, environment_variables must not contain reserved keywords
```

With the name `NOTES_API_KEY` and no other change, it worked.

The first version also gave Waitress the 32 KB limit. Large bodies then got a plain text answer, and some got an empty one. Now Flask refuses them, in JSON.

## Linux packages from a Mac

`build.py` ran on the Mac. On AppSail, the compiled parts of MarkupSafe and charset-normalizer were imported from the uploaded Linux files (`_speedups.cpython-313-x86_64-linux-gnu.so` and `md.cpython-313-x86_64-linux-gnu.so`).

## Routes

| Request | Answer |
|---|---|
| `GET /` and `GET /health`, no key | 200 |
| `GET /notes` and `POST /notes`, missing or wrong key | 401 `Missing or wrong X-API-Key` |
| New note with a quote, a line break, Hindi text and an emoji | 201, and the same text came back |
| Same slug again, also in other upper and lower case | 409 `A note with this slug already exists` |
| 5000 characters in Hindi script | 201, and the same text came back |
| Unknown slug | 404 |
| A quote in the slug, a space, 51 characters, no text, 5001 characters, a number as text | 400 |
| Broken JSON | 400 |
| Form data | 415 |
| 32,768 bytes, with and without `Content-Length` | Accepted |
| 32,769 and 40,000 bytes, with and without `Content-Length` | 413 in JSON |
| 2,000,000 bytes, with and without `Content-Length` | 413, not JSON |
| Paging by 3 through 16 notes | Each note once, newest first |

## 20 requests at once for one slug

9 rounds, each with 20 requests that started together:

| Answer | Count |
|---|---|
| 201 | 9, one in each round |
| 409 | 171 |
| 429 or 5xx | 0 |

In each round, the saved note was the one that got the 201.

## Logs

Output from `logging`, `print` and standard error all arrived as application logs of the service, with the level `stdout` or `stderr`. A refused duplicate leaves this line, without any request data:

```
WARNING:flask-starter:Data Store call failed: DUPLICATE_VALUE (status 409)
```

## Local tests

```
$ python -m pytest -q
41 passed
```

The steps of the GitHub Actions workflow were also run one by one in a clean copy. They passed on a Mac. Removing the `owner_token` check on purpose made 3 tests fail.
