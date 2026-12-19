"""Desktop query entry points. The host code is static and request data is separate."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parent


def host_source(backend: Literal["wps", "word"]) -> str:
    if backend not in ("wps", "word"):
        raise ValueError("Unknown host")
    return "\n".join(
        (ROOT / name).read_text(encoding="utf8")
        for name in ("desktop.js", backend + ".js")
    )


def _jxa(request: dict) -> dict:
    """Use a single JXA invocation per request. Never retry uncertain writes."""
    if sys.platform != "darwin":
        raise RuntimeError("Requires Microsoft Word for macOS")
    result = subprocess.run(
        ["/usr/bin/osascript", "-l", "JavaScript", "-", json.dumps(request)],
        input=host_source("word"),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def _word_live(*args):
    result = subprocess.run(
        ["/usr/bin/osascript", str(ROOT / "word.applescript"), *map(str, args)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def word_query(request: dict) -> dict:
    """Use bundled word-live for active state, ranges, comments and tracked writes."""
    if sys.platform != "darwin":
        raise RuntimeError("Requires Microsoft Word for macOS")
    op = request["op"]
    if op == "documents":
        return _jxa(request)
    path = request["path"]
    if not path.startswith("/"):
        raise ValueError("Select an absolute path from word_read documents")
    if op in ("info", "selection", "read", "comments", "context", "replace"):
        state = _word_live("status")
        active = state["path"]
        if not active.startswith("/") or Path(active).resolve() != Path(path).resolve():
            raise ValueError("Active Word document changed")
        if op == "info":
            return dict(state, path=path)
        if op == "selection":
            return _word_live("selection", active)
        if op == "context":
            return _word_live("context", active, request["start"])
        if op == "comments":
            offset, limit = request.get("offset", 0), request.get("limit", 10)
            if offset < 0 or not 1 <= limit <= 50:
                raise ValueError("Invalid page")
            data = _word_live("comments", active, offset + 1, limit)
            return dict(
                count=data["total"],
                items=[
                    dict(
                        index=n["index"],
                        author=n["author"],
                        body=n["body"],
                        scope=dict(start=n["start"], end=n["end"], text=n["excerpt"]),
                        main=n["main"],
                    )
                    for n in data["items"]
                ],
            )
        if op == "read":
            start, end = request["start"], request["end"]
            if not 0 <= start <= end <= start + 8000:
                raise ValueError("Invalid range")
            return _word_live("range", active, start, end)
        preview = _jxa(dict(request, apply=False))
        if request.get("apply") is not True:
            return preview
        if not state["tracking"]:
            raise ValueError("Enable Track Changes in Word before applying")
        return _word_live(
            "replace",
            active,
            preview["start"],
            preview["end"],
            request["original"],
            request["text"],
        )
    return _jxa(request)
