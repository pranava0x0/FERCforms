"""Loopback-only viewer and explicit private packet export. No filing upload."""
from __future__ import annotations

import hmac
import json
import logging
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Type
from urllib.parse import unquote, urlsplit

from pipeline import config
from pipeline.evidence import pdf_for
from pipeline.models import AuditReport
from pipeline.preflight import MAX_PACKET_BYTES, validate_packet, write_packet
from pipeline.preflight_catalog import Catalog, load_catalog

logger = logging.getLogger(__name__)
ASSETS = config.ROOT / "tools" / "preflight"


def handler_for(catalog: Catalog) -> Type[BaseHTTPRequestHandler]:
    session = secrets.token_urlsafe(32)
    docs = {d.id: d for d in catalog.documents}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self) -> None:
            super().setup()
            self.connection.settimeout(10)

        def log_message(self, fmt: str, *args: object) -> None:
            # No request bodies, filenames, notes or draft terms in server logs.
            return

        def trusted_request(self, mutating: bool = False) -> bool:
            port = self.server.server_address[1]
            host = self.headers.get("Host", "")
            if host not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
                return False
            origin = self.headers.get("Origin")
            if origin is not None and origin != f"http://{host}":
                return False
            if mutating and (origin != f"http://{host}" or not hmac.compare_digest(self.headers.get("X-Preflight-Session", ""), session)):
                return False
            return True

        def respond(self, status: int, data: bytes, mime: str = "application/json") -> None:
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            self.wfile.write(data)

        def message(self, status: int, message: str) -> None:
            self.respond(status, json.dumps({"message": message}).encode())

        def do_GET(self) -> None:
            if not self.trusted_request():
                self.message(403, "Local viewer requests only")
                return
            path = urlsplit(self.path).path
            assets = {"/": ("index.html", "text/html; charset=utf-8"),
                      "/viewer.css": ("viewer.css", "text/css; charset=utf-8"),
                      "/viewer.mjs": ("viewer.mjs", "text/javascript; charset=utf-8")}
            if path in assets:
                name, mime = assets[path]
                self.respond(200, (ASSETS / name).read_bytes(), mime)
            elif path == "/session":
                self.respond(200, json.dumps({"session": session}).encode())
            elif path == "/catalog.json":
                self.respond(200, catalog.model_dump_json().encode())
            elif path.startswith("/source/") and path.endswith(".pdf"):
                doc_id = unquote(path[len("/source/"):-len(".pdf")])
                d = docs.get(doc_id)
                if d is None or d.pdf_sha256 is None:
                    self.message(404, "No verified local public source for that document")
                    return
                # Resolve through a held report, never a user-provided filesystem path.
                record = config.PROCESSED_DIR / d.id / "report.json"
                if not record.is_file():
                    self.message(404, "Local public source not cached")
                    return
                r = AuditReport.model_validate_json(record.read_bytes())
                pdf = pdf_for(r, config.RAW_DIR)
                if pdf is None:
                    self.message(404, "Local public source not cached; use the official source link")
                    return
                import hashlib
                data = pdf.read_bytes()
                if hashlib.sha256(data).hexdigest() != d.pdf_sha256:
                    self.message(409, "Cached public source differs from the verified catalog")
                    return
                self.respond(200, data, "application/pdf")
            else:
                self.message(404, "Viewer asset not found")

        def do_POST(self) -> None:
            if not self.trusted_request(mutating=True):
                self.message(403, "Same-origin session required")
                return
            if self.path not in {"/validate", "/export"}:
                self.message(404, "No upload endpoint")
                return
            if self.headers.get_content_type() != "application/json" or self.headers.get("Transfer-Encoding"):
                self.message(415, "Bounded application/json body required")
                return
            length = self.headers.get("Content-Length", "")
            if not length.isdecimal() or len(length) > len(str(MAX_PACKET_BYTES)) or not 0 < int(length) <= MAX_PACKET_BYTES:
                self.message(413, "Review packet size limit exceeded")
                return
            try:
                raw = self.rfile.read(int(length))
                if len(raw) != int(length):
                    raise ValueError("Incomplete packet")
                value = json.loads(raw)
                if self.path == "/validate":
                    packet = validate_packet(value, catalog)
                    self.respond(200, packet.model_dump_json().encode())
                else:
                    if not isinstance(value, dict) or set(value) != {"path", "packet"} or not isinstance(value["path"], str) or len(value["path"]) > 4096:
                        raise ValueError("Export requires an explicit private path and packet")
                    packet = validate_packet(value["packet"], catalog)
                    write_packet(packet, Path(value["path"]))
                    self.message(200, "Saved private review packet. Existing files are never overwritten.")
            except FileExistsError:
                self.message(409, "That file already exists. Choose a new private .json path.")
            except (ValueError, OSError, RecursionError) as exc:
                # Error text is returned only to this local browser, never logged.
                self.message(400, str(exc)[:2000])

    return Handler


def make_server(port: int, catalog: Catalog) -> ThreadingHTTPServer:
    if not 0 <= port <= 65535:
        raise ValueError("Port must be between 0 and 65535")
    server = ThreadingHTTPServer(("127.0.0.1", port), handler_for(catalog))
    server.daemon_threads = True
    return server


def serve(port: int, catalog_path: Path) -> None:
    catalog = load_catalog(catalog_path)
    with make_server(port, catalog) as server:
        logger.info("Private viewer: http://127.0.0.1:%d — no filing uploads or automatic persistence", server.server_address[1])
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            logger.info("Private viewer stopped; clear or close its browser tab to remove in-memory review state")
