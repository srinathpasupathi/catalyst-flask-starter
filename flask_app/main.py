"""Entry point. AppSail tells the app which port to listen on."""
import logging
import os

from waitress import serve

from app import app

HARD_BODY_LIMIT = 256 * 1024

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    serve(
        app,
        host="0.0.0.0",
        port=int(os.getenv("X_ZOHO_CATALYST_LISTEN_PORT", "9000")),
        threads=16,
        # Waitress counts the bytes while they arrive and stops here, also for
        # a body sent in chunks without Content-Length. The limit of the app is
        # smaller (MAX_CONTENT_LENGTH): below this one, Flask answers in JSON.
        max_request_body_size=HARD_BODY_LIMIT,
    )
