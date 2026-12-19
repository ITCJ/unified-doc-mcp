"""Native Feishu documents via the user's official lark-cli session."""

import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit


def document_url(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not re.fullmatch(
            r"(?:[a-zA-Z0-9-]+\.)*(?:feishu\.cn|larksuite\.com)", parsed.netloc
        )
        or not re.fullmatch(r"/(?:docx|wiki)/[a-zA-Z0-9_-]+/?", parsed.path)
    ):
        raise ValueError(
            "Use a native Feishu /docx/ or /wiki/ HTTPS link. For /file/ use wps_status and wps_* with the file ID."
        )
    return "https://" + parsed.netloc + parsed.path.rstrip("/")


def identifier(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,200}", value):
        raise ValueError("Expected a single block or comment ID")
    return value


def cli(*args: str, content: str | None = None) -> dict:
    binary = Path.home() / ".local/bin/lark-cli"
    command = str(binary) if binary.is_file() else shutil.which("lark-cli")
    if not command:
        raise RuntimeError("Install the official lark-cli first")
    argv = [command, *args]
    if content is not None:
        argv.extend(["--content", "-"])
    try:
        proc = subprocess.run(
            argv,
            input=content or "",
            text=True,
            capture_output=True,
            timeout=45,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            "CLI timed out. Verify document state before retrying."
        ) from exc
    try:
        result = json.loads(proc.stdout or proc.stderr)
    except ValueError as exc:
        raise RuntimeError(
            "No JSON result. Check lark-cli auth status and version."
        ) from exc
    if not isinstance(result, dict):
        raise TypeError("Unexpected CLI response")
    if proc.returncode or result.get("ok") is False:
        error = result.get("error") or {}
        raise RuntimeError(str(error.get("message", "Feishu request failed"))[:300])
    return result


def fetch(document, scope, start="", end="", keyword="", depth=None, revision=None):
    args = [
        "docs",
        "+fetch",
        "--as",
        "user",
        "--doc",
        document_url(document),
        "--doc-format",
        "xml",
        "--detail",
        "with-ids",
        "--scope",
        scope,
    ]
    if scope in ("section", "range"):
        args.extend(["--start-block-id", identifier(start)])
    if scope == "range":
        args.extend(["--end-block-id", identifier(end or start)])
    if scope == "keyword":
        if not keyword.strip():
            raise ValueError("Empty search")
        args.extend(["--keyword=" + keyword])
    if depth is not None:
        args.extend(["--max-depth", str(depth)])
    if revision is not None:
        args.extend(["--revision-id", str(revision)])
    return cli(*args)


def update(document, action, block_id, content, apply):
    url = document_url(document)
    block = identifier(block_id)
    if action not in ("block_replace", "block_insert_after", "block_delete"):
        raise ValueError("Unsupported block operation")
    if (action == "block_delete" and content) or (
        action != "block_delete" and not content.strip()
    ):
        raise ValueError("Check content for the requested block operation")
    args = [
        "docs",
        "+update",
        "--as",
        "user",
        "--doc",
        url,
        "--command",
        action,
        "--block-id",
        block,
        "--doc-format",
        "markdown",
    ]
    if not apply:
        args.append("--dry-run")
    return cli(*args, content=content if action != "block_delete" else None)


def comments(document, action, comment_id, block_id, text, page_token, apply):
    url = document_url(document)
    verbs = {
        "list": "+list-comments",
        "replies": "+list-replies",
        "add": "+add-comment",
        "reply": "+add-reply",
        "resolve": "+resolve-comment",
        "restore": "+restore-comment",
    }
    args = [
        "drive",
        verbs[action],
        "--as",
        "user",
        "--doc" if action == "add" else "--url",
        url,
    ]
    if action not in ("add", "list"):
        args.extend(["--comment-id", identifier(comment_id)])
    if action in ("list", "replies"):
        args.extend(["--page-size", "10"])
        if page_token:
            args.append("--page-token=" + page_token)
        if action == "list":
            args.extend(["--need-relation", "--solved-status", "all"])
        return cli(*args)
    if action == "add":
        if block_id:
            args.extend(["--block-id", identifier(block_id)])
        else:
            args.append("--full-comment")
    if not apply:
        args.append("--dry-run")
    content = None
    if action in ("add", "reply"):
        if not text.strip():
            raise ValueError("Empty comment")
        content = json.dumps([{"type": "text", "text": text}], ensure_ascii=False)
    return cli(*args, content=content)
