"""Routes and storage, with the real Python SDK against a fake Data Store."""
import pytest
from zcatalyst_sdk.exceptions import CatalystCredentialError

from fake_catalyst import request_headers
from store import NoteStore, StoreError


def add(client, headers, slug="first-note", text="Hello"):
    return client.post("/notes", json={"slug": slug, "text": text}, headers=headers)


def test_create_read_and_list(client, headers):
    created = add(client, headers, "First-Note", "  It's here\nLine 2 ")
    assert created.status_code == 201
    assert created.json["slug"] == "first-note"
    assert created.json["text"] == "It's here\nLine 2"
    assert client.get("/notes/FIRST-note", headers=headers).json == created.json
    assert client.get("/notes", headers=headers).json == {"notes": [created.json], "more": False}
    assert client.get("/notes/other", headers=headers).status_code == 404


def test_a_slug_can_be_used_once(client, headers, fake):
    assert add(client, headers, text="one").status_code == 201
    assert add(client, headers, text="two").status_code == 409
    assert add(client, headers, "FIRST-NOTE", "three").status_code == 409
    assert [row["note_text"] for row in fake.rows] == ["one"]


def test_pages_have_no_gap_and_no_repeat(client, headers, fake):
    for number in range(5):
        fake.rows.append(
            {"slug": f"n{number}", "note_text": "x", "created_ms": number, "owner_token": "t"}
        )
    seen, more = [], True
    while more:
        page = client.get(f"/notes?limit=2&offset={len(seen)}", headers=headers).json
        seen += [note["slug"] for note in page["notes"]]
        more = page["more"]
    assert seen == ["n4", "n3", "n2", "n1", "n0"]


def test_the_owner_token_is_never_shown(client, headers, fake):
    answers = [add(client, headers), client.get("/notes", headers=headers)]
    answers.append(client.get("/notes/first-note", headers=headers))
    for answer in answers:
        assert fake.rows[0]["owner_token"] not in answer.text


@pytest.mark.parametrize(
    "body",
    [
        [],
        "text",
        {"slug": "a"},
        {"slug": "a", "text": ""},
        {"slug": "a", "text": "   "},
        {"slug": "a", "text": 5},
        {"slug": "a", "text": "x" * 5001},
        {"slug": "a", "text": "x", "extra": 1},
        {"slug": "", "text": "x"},
        {"slug": None, "text": "x"},
        {"slug": "a' OR '1'='1", "text": "x"},
        {"slug": "a\n", "text": "x"},
        {"slug": "x" * 51, "text": "x"},
    ],
)
def test_bad_input_is_refused(client, headers, fake, body):
    assert client.post("/notes", json=body, headers=headers).status_code == 400
    assert fake.sent == []


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "limit=a", "offset=-1", "offset=1;2"])
def test_bad_page_numbers_are_refused(client, headers, fake, query):
    assert client.get(f"/notes?{query}", headers=headers).status_code == 400
    assert fake.sent == []


def test_a_quote_in_the_path_never_reaches_a_query(client, headers, fake):
    assert client.get("/notes/a'b", headers=headers).status_code == 400
    with pytest.raises(ValueError):
        NoteStore(None).get("a'b")
    assert fake.sent == []


def test_other_body_errors(client, headers):
    broken = client.post("/notes", data="{", content_type="application/json", headers=headers)
    assert broken.status_code == 400
    assert client.post("/notes", data="a=b", headers=headers).status_code == 415
    assert add(client, headers, text="x" * 40_000).status_code == 413


@pytest.mark.parametrize("key", [None, "", "wrong", "test-key-that-is-long-enougH", "schlüssel"])
def test_notes_need_the_key(client, headers, fake, key):
    headers.pop("X-API-Key")
    if key is not None:
        headers["X-API-Key"] = key
    assert client.get("/notes", headers=headers).status_code == 401
    assert client.get("/notes/first-note", headers=headers).status_code == 401
    assert add(client, headers).status_code == 401
    assert fake.sent == []


@pytest.mark.parametrize("key", ["", "replace-me"])
def test_a_missing_or_short_api_key_setting_opens_nothing(client, headers, monkeypatch, key):
    monkeypatch.setenv("NOTES_API_KEY", key)
    headers["X-API-Key"] = key
    assert client.get("/notes", headers=headers).status_code == 503


def test_home_and_health_are_open(client, fake):
    assert client.get("/health").json == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert fake.sent == []


def test_each_request_uses_its_own_credentials(client, headers, fake):
    # The test client handles all of these on one thread.
    for token in ("token-one", "token-two"):
        fake.sent.clear()
        client.get("/notes", headers={**headers, **request_headers(token)})
        assert fake.sent == [("/baas/v1/project/123/query", f"Zoho-oauthtoken {token}")]
    # Without the Catalyst headers there are no credentials, so nothing is sent.
    fake.sent.clear()
    answer = client.get("/notes", headers={"X-API-Key": headers["X-API-Key"]})
    assert answer.status_code == 503
    assert fake.sent == []


def test_a_lost_answer_to_a_saved_note_is_still_a_success(client, headers, fake):
    fake.lose_answer_to_insert = True
    assert add(client, headers).status_code == 201
    assert len(fake.rows) == 1


def test_a_lost_answer_to_a_refused_note_is_a_conflict(client, headers, fake):
    add(client, headers, text="one")
    fake.lose_answer_to_insert = True
    assert add(client, headers, text="two").status_code == 409


def test_storage_errors_give_503(client, headers, fake):
    fake.refuse_with = (429, "TOO_MANY_REQUESTS")
    assert add(client, headers).status_code == 503
    assert client.get("/notes", headers=headers).status_code == 503


def test_the_log_leaves_out_the_value_of_an_sdk_error(caplog):
    def fail():
        raise CatalystCredentialError("AUTHENTICATION_FAILURE", "no token", "secret-reply")

    with pytest.raises(StoreError):
        NoteStore(None)._call(fail)
    assert "AUTHENTICATION_FAILURE" in caplog.text
    assert "secret-reply" not in caplog.text
