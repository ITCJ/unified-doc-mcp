"""Run two independent MCP clients against an isolated bridge and simulated WPS tabs."""

import asyncio
import json
import secrets
import hmac
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.request import Request, urlopen

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

OTHER = "pairedDocument2"


async def test(env, base, state, broker):
    DEFAULT = "pairedDocument1"

    keys = json.loads((state / "keys.json").read_text())

    browser = ""

    def post(path, key, data, doc=DEFAULT, universal=False):
        req = Request(
            base + path,
            json.dumps(data).encode(),
            {
                "X-WPS-Key": key,
                "X-WPS-Mode": "universal"
                if universal == "v2"
                else ("paired" if universal else "single"),
                "X-WPS-Browser": browser,
                "X-WPS-Document": doc,
                "Content-Type": "application/json",
            },
        )
        with urlopen(req, timeout=8) as res:
            return json.load(res)

    assert post("/status", keys["client"], {})["documents"] == {}
    url = post("/pair", keys["client"], {"document": OTHER})["url"]

    def fetch_script():
        with urlopen(url, timeout=8) as res:
            return res.read().decode()

    script = await asyncio.to_thread(fetch_script)
    from urllib.error import HTTPError

    assert (
        script
        == Path(__file__)
        .parents[1]
        .joinpath("src/unified_doc_mcp/web/wps.user.js")
        .read_text()
    )
    assert keys["script"] not in script and keys["client"] not in script
    assert OTHER not in script and "/office/w/*" in script
    assert post("/universal", keys["client"], {})["url"] == url
    v2_key = hmac.new(
        keys["client"].encode(), b"web-universal-v1", "sha256"
    ).hexdigest()
    legacy = post("/connect", v2_key, {}, DEFAULT, "v2")
    assert (
        legacy["key"]
        == hmac.new(v2_key.encode(), DEFAULT.encode(), "sha256").hexdigest()
    )
    assert post("/result", legacy["key"], {"id": "stale"}, DEFAULT, "v2") == {}
    token = secrets.token_hex(32)
    pending = post("/enroll", token, {}, "", True)
    assert not pending["paired"]
    assert post("/enroll", token, {}, "", True)["code"] == pending["code"]

    def denied(*args):
        try:
            post(*args)
        except HTTPError as exc:
            assert exc.code == 403
        else:
            raise AssertionError("Unauthorized request accepted")

    denied("/connect", token, {}, OTHER, True)
    denied("/approve", token, {"value": pending["code"]})
    approved = post("/approve", keys["client"], {"value": pending["code"]})
    assert approved["paired"]
    assert "error" in post("/approve", keys["client"], {"value": pending["code"]})
    browser = post("/enroll", token, {}, "", True)["browser"]
    assert browser[:12] == approved["browser"]
    denied("/connect", secrets.token_hex(32), {}, OTHER, True)
    other_key = post("/connect", token, {}, OTHER, True)["key"]
    denied("/poll", other_key, {"protocol": 3}, DEFAULT, True)
    editing = threading.Event()
    released = threading.Event()
    tracking = False
    text = "original"

    def worker(doc, key):
        nonlocal tracking, text
        while broker.poll() is None:
            try:
                j = post(
                    "/poll",
                    key,
                    {"protocol": 3, "title": "Test " + doc},
                    doc,
                    doc == OTHER,
                )
            except OSError:
                return
            if not j:
                continue
            op = j["op"]
            if op == "tracking":
                tracking = j["args"][0] == "on"
                result = {"tracking": tracking}
            elif op == "objects":
                result = {"tracking": tracking, "revisions": int(text != "original")}
            elif op == "replace" and j["apply"]:
                assert tracking
                editing.set()
                released.wait(5)
                text = j["args"][2]
                result = {"verified": True, "start": 0}
            elif op == "read":
                result = {"text": text}
            elif op == "replace":
                result = {"preview": True}
            else:
                result = {"document": doc}
            post("/result", key, {"id": j["id"], "result": result}, doc, doc == OTHER)

    first_key = hmac.new(
        keys["script"].encode(), DEFAULT.encode(), "sha256"
    ).hexdigest()
    assert first_key != other_key and first_key != keys["script"]
    for doc, key in [(DEFAULT, first_key), (OTHER, other_key)]:
        threading.Thread(target=worker, args=(doc, key), daemon=True).start()
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "unified_doc_mcp.server"], env=env
    )
    async with stdio_client(params) as a, stdio_client(params) as b:
        async with ClientSession(*a) as first, ClientSession(*b) as second:
            await asyncio.gather(first.initialize(), second.initialize())
            assert len((await first.list_tools()).tools) == 19
            for client, doc in [(first, DEFAULT), (second, OTHER)]:
                result = await client.call_tool("wps_status", {"document": doc})
                assert not result.isError, result.content
                assert result.structuredContent["info"]["document"] == doc
            assert result.structuredContent["titles"][OTHER] == "Test " + OTHER
            assert result.structuredContent["universal"] == [OTHER]
            missing = await first.call_tool("wps_read", {"start": 1})
            assert missing.isError and "paired document ID" in missing.content[0].text
            args = {
                "document": DEFAULT,
                "start": 0,
                "original": "original",
                "text": "new",
            }
            assert (await first.call_tool("wps_edit", args)).structuredContent[
                "preview"
            ]
            args["apply"] = True
            task = asyncio.create_task(first.call_tool("wps_edit", args))
            assert await asyncio.to_thread(editing.wait, 6)
            conflict = await second.call_tool("wps_edit", args)
            released.set()
            assert conflict.isError and "in progress" in conflict.content[0].text
            assert (await task).structuredContent["verified"]
            assert not tracking and text == "new"
            assert (
                post("/revoke", keys["client"], {"value": browser[:12]})["revoked"]
                == browser[:12]
            )
            denied("/poll", other_key, {"protocol": 3}, OTHER, True)
            denied("/connect", token, {}, OTHER, True)
            assert OTHER not in post("/status", keys["client"], {})["documents"]
        print(
            "PASS: two STDIO clients, 19 tools, document isolation, preview, write lock and tracking restoration"
        )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = dict(os.environ, WPS_BRIDGE_PORT=str(port), WPS_BRIDGE_STATE=tmp)
        env.pop("WPS_DEFAULT_DOCUMENT", None)
        broker = subprocess.Popen(
            [sys.executable, "-m", "unified_doc_mcp.web.bridge", "serve"], env=env
        )
        try:
            deadline = time.monotonic() + 45
            base = f"http://127.0.0.1:{port}"
            while time.monotonic() < deadline:
                if broker.poll() is not None:
                    raise RuntimeError(f"Bridge exited with status {broker.returncode}")
                try:
                    keys = json.loads((state / "keys.json").read_text())
                    req = Request(
                        base + "/status",
                        b"{}",
                        {
                            "X-WPS-Key": keys["client"],
                            "Content-Type": "application/json",
                        },
                    )
                    with urlopen(req, timeout=1) as response:
                        if json.load(response).get("pairing_version") == 1:
                            break
                except (OSError, ValueError):
                    pass
                time.sleep(0.1)
            else:
                raise RuntimeError("Bridge did not become ready within 45 seconds")
            asyncio.run(test(env, base, state, broker))
        finally:
            broker.terminate()
            broker.wait()
