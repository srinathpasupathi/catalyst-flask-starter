"""Routes, API key and validation. No Catalyst calls here."""
import hmac
import logging
import os
import re

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from store import NoteExists, StoreError, store_for_request

MAX_BODY_BYTES = 32 * 1024
MAX_TEXT = 5000
MIN_KEY_LENGTH = 24
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,49}")
OPEN_PATHS = ("/", "/health")

log = logging.getLogger("flask-starter")

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = MAX_BODY_BYTES


class BadInput(Exception):
    pass


@app.before_request
def require_api_key():
    if request.path in OPEN_PATHS:
        return None
    key = os.getenv("NOTES_API_KEY", "")
    if len(key) < MIN_KEY_LENGTH:  # also covers the placeholder in the example
        return jsonify(error="NOTES_API_KEY is not set up"), 503
    given = request.headers.get("X-API-Key", "")
    if not hmac.compare_digest(given.encode(), key.encode()):
        return jsonify(error="Missing or wrong X-API-Key"), 401
    return None


@app.get("/")
def home():
    return jsonify(app="catalyst-flask-starter", health="/health", notes="/notes")


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.post("/notes")
def create_note():
    body = request.get_json()
    if not isinstance(body, dict) or set(body) != {"slug", "text"}:
        raise BadInput("Send a JSON object with slug and text")
    slug, text = read_slug(body["slug"]), body["text"]
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= MAX_TEXT:
        raise BadInput(f"text must have 1 to {MAX_TEXT} characters")
    note = store_for_request(request).add(slug, text.strip())
    return jsonify(note), 201


@app.get("/notes")
def list_notes():
    limit = read_number("limit", 20, 1, 100)
    offset = read_number("offset", 0, 0, 10_000)
    # One row more than asked for shows whether there is another page.
    notes = store_for_request(request).newest(limit + 1, offset)
    return jsonify(notes=notes[:limit], more=len(notes) > limit)


@app.get("/notes/<slug>")
def get_note(slug):
    note = store_for_request(request).get(read_slug(slug))
    return jsonify(note) if note else (jsonify(error="No note with this slug"), 404)


def read_slug(value):
    # Lower case, because ZCQL `=` ignores case and a unique column does not.
    slug = value.lower() if isinstance(value, str) else ""
    if not SLUG.fullmatch(slug):
        raise BadInput("slug must have 1 to 50 letters, digits or hyphens")
    return slug


def read_number(name, default, low, high):
    value = request.args.get(name, str(default))
    if not re.fullmatch(r"[0-9]{1,6}", value) or not low <= int(value) <= high:
        raise BadInput(f"{name} must be a number from {low} to {high}")
    return int(value)


@app.errorhandler(BadInput)
def bad_input(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(NoteExists)
def note_exists(_error):
    return jsonify(error="A note with this slug already exists"), 409


@app.errorhandler(StoreError)
def store_failed(_error):
    return jsonify(error="Storage is not available, try again"), 503


@app.errorhandler(HTTPException)
def http_error(error):
    return jsonify(error=error.name), error.code
