"""A small local copy of the Data Store endpoints that the real SDK calls.

It answers only the queries used in store.py and fails on anything else. Numbers
are returned as strings on purpose, and text is compared without regard to case.
"""
import json
import re
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TABLE = "FlaskNote"
FIND = re.compile(rf"SELECT ([\w, ]+) FROM {TABLE} WHERE slug = '([^']*)' LIMIT 1")
PAGE = re.compile(rf"SELECT ([\w, ]+) FROM {TABLE} ORDER BY created_ms DESC LIMIT (\d+), (\d+)")


def request_headers(token="admin-token"):
    """What AppSail adds to each request. The SDK reads the project and token here."""
    return {
        "X-ZC-ProjectId": "123",
        "X-ZC-Project-Key": "456",
        "X-ZC-Project-Domain": "example.invalid",
        "X-ZC-Environment": "Development",
        "X-ZC-Admin-Cred-Type": "token",
        "X-ZC-Admin-Cred-Token": token,
        "X-ZC-User-Cred-Type": "token",
        "X-ZC-User-Cred-Token": "user-token",
        "X-ZC-User-Type": "user",
    }


class FakeCatalyst(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.lock = threading.Lock()
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.reset()
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def server_bind(self):
        # HTTPServer looks up the host name here, which can take many seconds.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def reset(self):
        self.rows = []
        self.sent = []  # (path, Authorization header) of each call
        self.lose_answer_to_insert = False
        self.refuse_with = None  # (status, error_code)

    def query(self, zcql):
        find, page = FIND.fullmatch(zcql), PAGE.fullmatch(zcql)
        assert find or page, f"unexpected ZCQL: {zcql}"
        if find:
            rows = [r for r in self.rows if r["slug"].lower() == find[2].lower()][:1]
        else:
            start, count = int(page[2]), int(page[3])
            assert start >= 1 and count <= 300
            rows = sorted(self.rows, key=lambda r: -int(r["created_ms"]))
            rows = rows[start - 1 : start - 1 + count]
        columns = (find or page)[1].split(", ")
        return [{TABLE: {column: str(row[column]) for column in columns}} for row in rows]

    def insert(self, row):
        assert set(row) == {"slug", "note_text", "created_ms", "owner_token"}
        with self.lock:
            if any(old["slug"] == row["slug"] for old in self.rows):
                return None
            self.rows.append(row)
        return {**{key: str(value) for key, value in row.items()}, "ROWID": "1"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        fake = self.server
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        fake.sent.append((self.path, self.headers["Authorization"]))
        if fake.refuse_with:
            status, code = fake.refuse_with
            return self._send(status, {"error_code": code, "message": "refused"})
        if self.path == "/baas/v1/project/123/query":
            return self._send(200, fake.query(body["query"]))
        if self.path == f"/baas/v1/project/123/table/{TABLE}/row":
            row = fake.insert(body[0])
            if fake.lose_answer_to_insert:
                self.close_connection = True
                return None
            if row is None:
                return self._send(409, {"error_code": "DUPLICATE_VALUE", "message": "duplicate"})
            return self._send(200, [row])
        return self._send(404, {"error_code": "NOT_FOUND", "message": self.path})

    def _send(self, status, data):
        text = json.dumps({"data": data}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)
