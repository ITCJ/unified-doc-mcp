import argparse
import base64
import hmac
import hashlib
import json
import os
import queue
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .operations import edit, tracking
from .pairing import Pairings

BASE = "http://127.0.0.1:" + str(int(os.getenv("WPS_BRIDGE_PORT", "18743")))
STATE = Path(os.getenv("WPS_BRIDGE_STATE", Path.home() / ".local/share/wps-web-live"))
DEFAULT = ""


def legacy_document():
    try:
        return (STATE / "legacy-document").read_text(encoding="utf8").strip()
    except FileNotFoundError:
        return ""


def default_document():
    return os.environ.get("WPS_DEFAULT_DOCUMENT", legacy_document())


lock = threading.Lock()
sessions = {}
SCRIPT_PATH = "/unified-doc-mcp.user.js"
ADMIN = {"/command", "/status", "/approve", "/revoke", "/universal", "/pair"}


def valid(doc):
    return isinstance(doc, str) and re.fullmatch("[a-zA-Z0-9_-]{8,128}", doc)


def script_key(doc):
    if doc == legacy_document():
        return keys["script"]
    return hmac.new(keys["script"].encode(), doc.encode(), "sha256").hexdigest()


def universal_key():
    return hmac.new(keys["client"].encode(), b"web-universal-v1", "sha256").hexdigest()


def document_key(doc):
    return hmac.new(universal_key().encode(), doc.encode(), "sha256").hexdigest()


def paired_key(browser, doc):
    return hmac.new(
        keys["client"].encode(), f"browser:{browser}:{doc}".encode(), "sha256"
    ).hexdigest()


class Session:
    def __init__(self):
        self.jobs = queue.Queue()
        self.pending = {}
        self.seen = 0
        self.title = ""
        self.universal_seen = 0
        self.browser = ""
        self.writer = threading.Lock()

    def call(self, op, args=None, apply=False, plain=False):
        if not self.seen or time.monotonic() - self.seen > 20:
            raise RuntimeError("Document offline. Wake the paired tab.")
        job_id = secrets.token_hex(12)
        target = queue.Queue()
        with lock:
            self.pending[job_id] = target
        self.jobs.put(
            {
                "id": job_id,
                "op": op,
                "args": args or [],
                "apply": apply,
                "plain": plain,
                "expires": int((time.time() + 25) * 1000),
            }
        )
        try:
            return target.get(timeout=30)
        except queue.Empty:
            raise RuntimeError("No reply. Inspect document before retrying.")
        finally:
            with lock:
                self.pending.pop(job_id, None)


WRITES = {
    "insert-after",
    "replace",
    "tracking",
    "accept",
    "reject",
    "comment-add",
    "comment-edit",
    "comment-delete",
    "comment-reply",
}
READS = {
    "status",
    "info",
    "selection",
    "read",
    "search",
    "comments",
    "paragraph",
    "headings",
    "objects",
    "image",
    "table",
    "formulas",
    "revisions",
    "comment-ref",
}


def credentials():
    path = STATE / "keys.json"
    if not path.exists():
        STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
        with open(path, "x", opener=lambda p, f: os.open(p, f, 0o600)) as f:
            json.dump({k: secrets.token_hex(32) for k in ("client", "script")}, f)
    return json.loads(path.read_text())


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj, status=200, script=False):
        data = (obj if script else json.dumps(obj, ensure_ascii=False)).encode()
        self.send_response(status)
        self.send_header(
            "Content-Type",
            ("application/javascript" if script else "application/json")
            + "; charset=utf-8",
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except BrokenPipeError:
            pass

    def do_GET(self):
        if self.path != SCRIPT_PATH or self.headers.get("Host") != BASE[7:]:
            return self.reply({}, 404)
        self.reply(
            Path(__file__).with_name("wps.user.js").read_text(encoding="utf8"),
            script=True,
        )

    def do_POST(self):
        if self.headers.get("Host") != BASE[7:]:
            return self.reply({}, 403)
        supplied = self.headers.get("X-WPS-Key", "")
        if not re.fullmatch("[0-9a-f]{64}", supplied):
            return self.reply({}, 403)
        if self.path == "/enroll":
            if self.headers.get("X-WPS-Mode") != "paired":
                return self.reply({}, 403)
            try:
                return self.reply(pairings.begin(supplied))
            except ValueError:
                return self.reply({}, 429)
        client = self.path in ADMIN
        if not client and self.path not in ("/connect", "/poll", "/result"):
            return self.reply({}, 404)
        mode = self.headers.get("X-WPS-Mode")
        paired = not client and mode == "paired"
        universal = not client and mode in ("universal", "paired")
        doc = self.headers.get("X-WPS-Document") or (
            "" if client or universal else legacy_document()
        )
        if not client and not valid(doc):
            return self.reply({}, 403)
        browser = ""
        if client:
            secret = keys["client"]
        elif paired:
            browser = self.headers.get("X-WPS-Browser", "")
            if not pairings.check(browser):
                return self.reply({}, 403)
            secret = browser if self.path == "/connect" else paired_key(browser, doc)
            if self.path == "/connect":
                supplied = hashlib.sha256(supplied.encode()).hexdigest()
        elif self.path == "/connect" and universal:
            secret = universal_key()
        elif universal:
            secret = document_key(doc)
        else:
            secret = script_key(doc)
        if not hmac.compare_digest(supplied, secret):
            return self.reply({}, 403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= (32000000 if self.path == "/result" else 500000):
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                return self.reply({}, 400)
        except ValueError:
            return self.reply({}, 400)
        if self.path == "/connect" and universal:
            return self.reply(
                {"key": paired_key(browser, doc) if paired else document_key(doc)}
            )
        if self.path in ("/pair", "/universal"):
            return self.reply({"url": BASE + SCRIPT_PATH})
        if self.path in ("/approve", "/revoke"):
            try:
                value = data.get("value")
                if not isinstance(value, str):
                    raise ValueError("Expected pairing code or browser ID")
                if self.path == "/approve":
                    return self.reply(pairings.approve(value))
                result = pairings.revoke(value)
                with lock:
                    for session in sessions.values():
                        if session.browser[:12] == value:
                            session.seen = session.universal_seen = 0
                return self.reply(result)
            except ValueError as exc:
                return self.reply({"error": str(exc)})
        if client:
            doc = data.get("document", DEFAULT)
            if self.path != "/status" and not valid(doc):
                return self.reply({}, 400)
        if self.path == "/status":
            now = time.monotonic()
            with lock:
                live = {
                    name: round(now - s.seen, 1)
                    for name, s in sessions.items()
                    if s.seen and now - s.seen < 20
                }
                titles = {name: sessions[name].title for name in live}
                upgraded = [
                    name
                    for name in live
                    if sessions[name].universal_seen
                    and now - sessions[name].universal_seen < 20
                ]
            return self.reply(
                {
                    "pairing_version": 1,
                    "browsers": sorted(item[:12] for item in pairings.approved),
                    "paired_documents": {
                        name: sessions[name].browser[:12]
                        for name in live
                        if sessions[name].browser
                    },
                    "titles": titles,
                    "universal": upgraded,
                    "bridge": "wps-web-mcp/1",
                    "documents": live,
                    "last_poll_seconds": live.get(doc),
                }
            )
        with lock:
            session = sessions.setdefault(doc, Session())
        if self.path == "/poll":
            if data.get("protocol") != 3:
                return self.reply({}, 409)
            now = time.monotonic()
            if universal:
                session.universal_seen = now
            elif session.universal_seen and now - session.universal_seen < 20:
                return self.reply({}, 409)
            session.browser = browser
            session.seen = now
            title = data.get("title")
            if isinstance(title, str):
                session.title = title.strip()[:240]
            try:
                job = session.jobs.get(timeout=5)
            except queue.Empty:
                return self.reply({})
            with lock:
                if (paired and not pairings.check(browser)) or (
                    not universal
                    and session.universal_seen
                    and time.monotonic() - session.universal_seen < 20
                ):
                    session.jobs.put(job)
                    return self.reply({})
                active = job["id"] in session.pending
            return self.reply(job if active else {})
        if self.path == "/result":
            with lock:
                target = session.pending.pop(str(data.get("id")), None)
            if target:
                target.put(data.get("result"))
            return self.reply({})
        if self.path != "/command":
            return self.reply({}, 404)
        op, args = data.get("op"), data.get("args", [])
        if op not in READS | WRITES | {"edit"} or not isinstance(args, list):
            return self.reply({}, 400)
        writing = data.get("apply") is True and op in WRITES | {"edit"}
        if writing and not session.writer.acquire(blocking=False):
            return self.reply({"error": "Another edit is in progress"})
        try:
            if op == "edit":
                result = edit(session.call, args[0], args[1:], writing)
            elif op == "tracking" and writing:
                if args not in (["on"], ["off"]):
                    raise ValueError("Expected on or off")
                result = tracking(session.call, args[0] == "on")
            else:
                result = session.call(
                    op, args, apply=writing, plain=data.get("plain") is True
                )
        except (RuntimeError, ValueError, IndexError, KeyError, TypeError) as exc:
            result = {"error": str(exc)}
        finally:
            if writing:
                session.writer.release()
        self.reply(result)


def main():
    global keys, pairings
    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
headings [level] | paragraph first [last] | read start end | search text
objects | image inline|floating index output | table index [first last] | formulas [number]
comments [offset limit] | comment-ref id | revisions [offset limit]
Writes preview by default. Repeat with --apply to commit:
  replace start original replacement  (requires tracking on, or --plain with tracking off)
  insert-after start anchor text  (requires tracking on)
  tracking on|off | accept|reject index [preview-current-json]
  comment-add start original message | comment-reply id message
  comment-edit id message | comment-delete id
""",
    )
    parser.add_argument("--document", default=default_document())
    parser.add_argument(
        "op",
        choices=sorted(
            READS | WRITES | {"serve", "pair", "universal", "approve", "revoke"}
        ),
    )
    parser.add_argument("args", nargs="*")
    parser.add_argument(
        "--install",
        action="store_true",
        help="Print the public ScriptCat installation URL",
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--plain", action="store_true")
    opts = parser.parse_args()
    if opts.apply and opts.op not in WRITES or opts.plain and opts.op != "replace":
        parser.error("Invalid write flags for this command")
    if opts.op == "image":
        if len(opts.args) != 3:
            parser.error("image inline|floating index output")
        output = Path(opts.args.pop())
    if opts.op in ("approve", "revoke") and len(opts.args) != 1:
        parser.error("Provide one pairing code or browser ID")
    if opts.op not in (
        "serve",
        "status",
        "universal",
        "pair",
        "approve",
        "revoke",
    ) and not valid(opts.document):
        parser.error("Invalid document ID")
    if opts.op == "serve":
        server = ThreadingHTTPServer(
            ("127.0.0.1", int(BASE.rsplit(":", 1)[1])), Handler
        )
        keys = credentials()
        pairings = Pairings(STATE)
        if opts.install:
            print("Install URL", BASE + SCRIPT_PATH, flush=True)
        print("WPS bridge listening on", BASE, flush=True)
        server.serve_forever()
    else:
        from .client import request, status

        state = status()
        if opts.op == "status":
            result = state
        elif opts.op in ("pair", "universal", "approve", "revoke"):
            if not state.get("pairing_version"):
                parser.error("Restart the old bridge to enable pairing")
            result = request(
                "/" + opts.op, {"value": opts.args[0] if opts.args else ""}
            )
        else:
            result = request("/command", vars(opts))
        if opts.op == "headings" and "rows" in result:
            # Empty paragraphs can inherit a heading style in WPS.
            result["rows"] = [row for row in result["rows"] if row["text"].strip()]
            result["count"] = len(result["rows"])
        if opts.op == "image" and "image" in result:
            header, data = result["image"].split(",", 1)
            if not header.startswith("data:image/") or not header.endswith(";base64"):
                raise SystemExit("Unexpected image encoding")
            binary = base64.b64decode(data, validate=True)
            with output.open("xb") as stream:
                stream.write(binary)
            result = {"path": str(output), "bytes": len(binary), "type": header[5:-7]}
        print(json.dumps(result, ensure_ascii=False))
        if isinstance(result, dict) and "error" in result:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
