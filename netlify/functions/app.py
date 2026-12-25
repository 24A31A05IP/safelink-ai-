import base64
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BACKEND))

from backend.app import app


def _request_path(event):
    path = event.get("path") or "/"
    prefix = "/.netlify/functions/app"
    if path.startswith(prefix):
        path = path[len(prefix):] or "/"
    return path


def handler(event, context):
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body)
    else:
        body = body.encode("utf-8")

    headers = event.get("headers") or {}
    environ = {
        "REQUEST_METHOD": event.get("httpMethod", "GET"),
        "SCRIPT_NAME": "",
        "PATH_INFO": _request_path(event),
        "QUERY_STRING": event.get("rawQueryString", ""),
        "SERVER_NAME": headers.get("host", "netlify"),
        "SERVER_PORT": "443",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "wsgi.version": (1, 0),
        "wsgi.url_scheme": "https",
        "wsgi.input": io.BytesIO(body),
        "wsgi.errors": sys.stderr,
        "wsgi.multithread": False,
        "wsgi.multiprocess": True,
        "wsgi.run_once": False,
        "CONTENT_LENGTH": str(len(body)),
    }

    for name, value in headers.items():
        key = name.upper().replace("-", "_")
        if key not in {"CONTENT_TYPE", "CONTENT_LENGTH"}:
            key = "HTTP_" + key
        environ[key] = value

    response_status = {}
    response_headers = {}

    def start_response(status, header_items, exc_info=None):
        response_status["status"] = status
        for name, value in header_items:
            response_headers[name] = value
        return lambda data: None

    iterable = app(environ, start_response)
    try:
        response_body = b"".join(iterable)
    finally:
        if hasattr(iterable, "close"):
            iterable.close()

    status_code = int(response_status["status"].split(" ", 1)[0])
    content_type = response_headers.get("Content-Type", "")
    binary = not content_type.startswith(("text/", "application/json", "application/xml"))
    encoded_body = base64.b64encode(response_body).decode("ascii") if binary else response_body.decode("utf-8")

    return {
        "statusCode": status_code,
        "headers": response_headers,
        "body": encoded_body,
        "isBase64Encoded": binary,
    }
