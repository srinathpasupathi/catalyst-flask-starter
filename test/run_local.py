"""Try the app without Catalyst. Notes are kept in memory and lost on exit.

NOTES_API_KEY=<24 characters or more> python test/run_local.py
"""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "flask_app"))

from fake_catalyst import FakeCatalyst, request_headers  # noqa: E402

os.environ["X_ZOHO_CATALYST_CONSOLE_URL"] = FakeCatalyst().url

from waitress import serve  # noqa: E402

from app import app  # noqa: E402

CATALYST = {f"HTTP_{k.upper().replace('-', '_')}": v for k, v in request_headers().items()}


def with_catalyst_headers(environ, start_response):
    return app({**environ, **CATALYST}, start_response)


print("http://127.0.0.1:9000")
serve(with_catalyst_headers, host="127.0.0.1", port=9000)
