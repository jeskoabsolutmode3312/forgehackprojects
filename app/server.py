"""Web layer only. Replace this file to move to FastAPI; the logic stays put."""
import json
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import __version__
from app.config import Settings
from app.schemas import AssessmentRequest, InvalidRequest
from app.service import PathNotAllowed, assess

MAX_BODY = 64 * 1024


def make_server(settings: Settings) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        timeout = 10  # drop clients that stall

        def _send(self, status: HTTPStatus, body: dict) -> None:
            data = json.dumps(body, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def send_error(self, code, message=None, explain=None) -> None:
            # Built-in errors (such as unsupported methods) are JSON too.
            self.close_connection = True
            self._send(HTTPStatus(code), {"error": HTTPStatus(code).phrase})

        def _local_host(self) -> bool:
            # Refuses requests that reach us under some other website's name.
            name = self.headers.get("Host", "").rsplit(":", 1)[0]
            return name in ("127.0.0.1", "localhost")

        def do_GET(self) -> None:
            if not self._local_host():
                self._send(HTTPStatus.FORBIDDEN, {"error": "local requests only"})
            elif self.path == "/health":
                self._send(HTTPStatus.OK, {"status": "ok", "service": "aegis", "version": __version__})
            else:
                self._send(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_POST(self) -> None:
            if not self._local_host():
                return self._send(HTTPStatus.FORBIDDEN, {"error": "local requests only"})
            if self.path != "/assess":
                return self._send(HTTPStatus.NOT_FOUND, {"error": "not found"})
            if self.headers.get_content_type() != "application/json":
                return self._send(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "send application/json"})
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                return self._send(HTTPStatus.LENGTH_REQUIRED, {"error": "Content-Length required"})
            if length > MAX_BODY:
                return self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "body too large"})
            try:
                body = json.loads(self.rfile.read(max(length, 0)))
            except (ValueError, RecursionError):
                return self._send(HTTPStatus.BAD_REQUEST, {"error": "malformed JSON"})
            try:
                report = assess(AssessmentRequest.from_dict(body), settings.project_root,
                                allowed_target=settings.allowed_target)
            except InvalidRequest as error:
                return self._send(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": "invalid request", "details": error.problems})
            except PathNotAllowed as error:
                return self._send(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            self._send(HTTPStatus.OK, asdict(report))

    return ThreadingHTTPServer((settings.host, settings.port), Handler)
