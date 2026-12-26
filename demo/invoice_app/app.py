"""Toy invoice app for the AEGIS demo. Fake users and data only.

It contains a PLANTED FLAW: any signed-in user can read any invoice.
"""
import json
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Test tokens come from the environment (see .env.example); none are stored in the code.
TOKENS = {os.environ[variable]: user for user, variable in
          [("alice", "AEGIS_TEST_ALICE_TOKEN"), ("bob", "AEGIS_TEST_BOB_TOKEN")] if os.environ.get(variable)}
INVOICES = {
    "1": {"owner": "alice", "total": 120, "note": "Alice's fake invoice"},
    "2": {"owner": "bob", "total": 45, "note": "Bob's fake invoice"},
}


def view_invoice(user, invoice_id):
    """Return (status, body) for GET /invoices/<invoice_id>."""
    if user is None:
        return 401, {"error": "sign in first"}
    invoice = INVOICES.get(invoice_id)
    if invoice is None:
        return 404, {"error": "not found"}
    # PLANTED FLAW: nothing checks that invoice["owner"] == user
    return 200, invoice


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            page = (Path(__file__).parent / "index.html").read_text(encoding="utf-8")
            # Demo only: the page signs in as either made-up user, so it is given their test tokens.
            for token, user in TOKENS.items():
                page = page.replace(f"'__{user.upper()}__'", json.dumps(token).replace("<", "\\u003c"))
            page = page.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return
        token = self.headers.get("Authorization", "").removeprefix("Bearer ")
        if self.path.startswith("/invoices/"):
            status, body = view_invoice(TOKENS.get(token), self.path.removeprefix("/invoices/"))
        else:
            status, body = 404, {"error": "not found"}
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    if len(TOKENS) < 2:
        raise SystemExit("Set AEGIS_TEST_ALICE_TOKEN and AEGIS_TEST_BOB_TOKEN first (see .env.example).")
    print("Toy invoice app on http://127.0.0.1:8001  - open it in a browser  (Ctrl+C to stop)", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", 8001), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
