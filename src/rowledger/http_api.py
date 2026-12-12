"""Standard-library HTTP interface for baggage settlement."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import parse_qs, urlparse


ROUTES = (
    ("GET", "/healthz"), ("GET", "/routes"),
    ("POST", "/v1/rounds"), ("POST", "/v1/segments"),
    ("GET", "/v1/report"), ("POST", "/v1/prepare"),
    ("POST", "/v1/claim"), ("GET", "/v1/audit"), ("GET", "/v1/snapshot"),
    ("GET", "/v1/state"),
)


def handler_for(workbench):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            return

        def send_json(self, status, value):
            body = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def data(self):
            length = int(self.headers.get("Content-Length", "0"))
            if length > 1_048_576:
                raise ValueError("request body is too large")
            value = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(value, dict):
                raise ValueError("request must be an object")
            return value

        def query_round(self):
            values = parse_qs(urlparse(self.path).query).get("round_id")
            if not values:
                raise ValueError("round_id is required")
            return values[0]

        def do_GET(self):
            try:
                if self.path == "/healthz":
                    return self.send_json(200, {"status": "ok"})
                if self.path == "/routes":
                    return self.send_json(200, {"routes": [
                        {"method": method, "path": path}
                        for method, path in ROUTES
                    ]})
                round_id = self.query_round()
                if self.path.startswith("/v1/report"):
                    return self.send_json(200, workbench.report(round_id).payload())
                if self.path.startswith("/v1/audit"):
                    return self.send_json(200, workbench.audit(round_id))
                if self.path.startswith("/v1/snapshot"):
                    return self.send_json(200, workbench.snapshot(round_id))
                if self.path.startswith("/v1/state"):
                    return self.send_json(200, workbench.state(round_id))
                return self.send_json(404, {"error": "not found"})
            except Exception as error:
                return self.send_json(400, {"error": str(error)})

        def do_POST(self):
            try:
                value = self.data()
                if self.path == "/v1/rounds":
                    result = workbench.configure(
                        value["round_id"], value["expected_keys"],
                        value.get("config_version", 52),
                        value.get("allowance", "20"),
                        value.get("fee_rate", "5"),
                        value.get("policy", "whole_wait"),
                    )
                elif self.path == "/v1/segments":
                    result = workbench.ingest(value["segments"])
                elif self.path == "/v1/prepare":
                    result = workbench.prepare(value["round_id"])
                elif self.path == "/v1/claim":
                    result = workbench.claim(
                        value["ticket_id"], value["target"],
                        value["config_version"], value["fingerprint"],
                    )
                else:
                    return self.send_json(404, {"error": "not found"})
                return self.send_json(200, result)
            except Exception as error:
                return self.send_json(400, {"error": str(error)})

    return Handler


def serve(workbench, host="127.0.0.1", port=24603):
    server = ThreadingHTTPServer((host, port), handler_for(workbench))
    try:
        server.serve_forever()
    finally:
        server.server_close()

