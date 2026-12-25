import os

import pytest

from fake_catalyst import FakeCatalyst

KEY = "test-key-that-is-long-enough"

# The SDK reads this address once, when it is imported. So the fake starts first.
fake_server = FakeCatalyst()
os.environ["X_ZOHO_CATALYST_CONSOLE_URL"] = fake_server.url
os.environ["NOTES_API_KEY"] = KEY


@pytest.fixture
def fake():
    fake_server.reset()
    return fake_server


@pytest.fixture
def client(fake):
    from app import app

    return app.test_client()


@pytest.fixture
def headers():
    from fake_catalyst import request_headers

    return {"X-API-Key": KEY, **request_headers()}
