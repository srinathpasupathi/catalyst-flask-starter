"""Starts main.py as AppSail does and talks to it over HTTP."""
import os
import pathlib
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
import requests

APP = pathlib.Path(__file__).parent.parent / "flask_app"


@pytest.fixture(scope="module")
def url():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen(
        [sys.executable, "-u", "main.py"],
        cwd=APP,
        env={**os.environ, "X_ZOHO_CATALYST_LISTEN_PORT": str(port)},
    )
    address = f"http://127.0.0.1:{port}"
    try:
        # The first start after an install can be slow, so wait long, but notice a crash at once.
        deadline = time.monotonic() + 60
        while True:
            assert process.poll() is None, "main.py stopped before it answered"
            try:
                requests.get(f"{address}/health", timeout=5)
                break
            except (requests.ConnectionError, requests.Timeout):
                assert time.monotonic() < deadline, "main.py did not answer within 60 seconds"
                time.sleep(0.1)
        yield address
    finally:
        process.terminate()
        process.wait(10)


def test_listens_on_the_catalyst_port(url):
    assert requests.get(f"{url}/health", timeout=5).json() == {"status": "ok"}


def test_a_body_in_chunks_without_content_length(url, fake, headers):
    # AppSail forwards requests like this.
    headers["Content-Type"] = "application/json"
    parts = iter([b'{"slug":"chunks",', b'"text":"Hello"}'])
    assert requests.post(f"{url}/notes", data=parts, headers=headers, timeout=10).status_code == 201
    large = iter([b"x" * 20_000] * 2)
    refused = requests.post(f"{url}/notes", data=large, headers=headers, timeout=10)
    assert refused.status_code == 413
    assert refused.json() == {"error": "Request Entity Too Large"}
    huge = iter([b"x" * 60_000] * 5)
    stopped = requests.post(f"{url}/notes", data=huge, headers=headers, timeout=10)
    assert stopped.status_code == 413
    # Not JSON, so Waitress refused it. The huge body never got as far as Flask.
    assert "json" not in stopped.headers["Content-Type"]
    assert [row["slug"] for row in fake.rows] == ["chunks"]


def test_the_size_limit_is_exact_in_chunks_too(url, fake, headers):
    headers["Content-Type"] = "application/json"
    note = b'{"slug":"exact","text":"Hello"}'
    for size, status in ((32 * 1024 + 1, 413), (32 * 1024, 201)):
        parts = iter([note, b" " * (size - len(note))])
        answer = requests.post(f"{url}/notes", data=parts, headers=headers, timeout=10)
        assert answer.status_code == status


def test_twenty_requests_for_one_slug(url, fake, headers):
    def add(number):
        body = {"slug": "race", "text": str(number)}
        return requests.post(f"{url}/notes", json=body, headers=headers, timeout=30)

    with ThreadPoolExecutor(20) as pool:
        answers = list(pool.map(add, range(20)))
    codes = sorted(answer.status_code for answer in answers)
    assert codes == [201] + [409] * 19
    winner = next(answer.json() for answer in answers if answer.status_code == 201)
    assert requests.get(f"{url}/notes/race", headers=headers, timeout=5).json() == winner
