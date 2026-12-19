import json
import os
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

from .bridge import BASE, DEFAULT, STATE, default_document, valid

http = build_opener(ProxyHandler({}))


def request(path, data):
    key = json.loads((STATE / "keys.json").read_text())["client"]
    req = Request(
        BASE + path,
        json.dumps(data).encode(),
        {"X-WPS-Key": key, "Content-Type": "application/json"},
    )
    with http.open(req, timeout=95) as response:
        return json.load(response)


def status():
    try:
        state = request("/status", {})
    except (FileNotFoundError, URLError):
        options = (
            {
                "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP
                | subprocess.DETACHED_PROCESS
            }
            if os.name == "nt"
            else {"start_new_session": True}
        )
        subprocess.Popen(
            [sys.executable, "-m", "unified_doc_mcp.web.bridge", "serve"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **options,
        )
        for _ in range(40):
            time.sleep(0.1)
            try:
                state = request("/status", {})
                break
            except (FileNotFoundError, URLError):
                continue
        else:
            raise RuntimeError(
                "Cannot start WPS bridge. Check the port and credentials."
            )
    if state.get("bridge") != "wps-web-mcp/1":
        raise RuntimeError(
            "An older bridge owns the port. Stop it before starting MCP."
        )
    return state


def command(op, *args, document=DEFAULT, apply=False):
    document = document or default_document()
    if not valid(document):
        raise ValueError("Pass a paired document ID from wps_status")
    state = status()
    if document not in state["documents"]:
        raise RuntimeError("Document offline. Open its paired tab and wait for layout.")
    result = request(
        "/command",
        {
            "op": op,
            "args": [str(x) for x in args],
            "document": document,
            "apply": apply,
        },
    )
    if "error" in result:
        raise RuntimeError(json.dumps(result, ensure_ascii=False))
    return result
