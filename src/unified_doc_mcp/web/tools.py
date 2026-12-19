"""STDIO entry point. Keep browser traffic in the shared local broker."""

import json
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .bridge import DEFAULT, default_document
from .client import command, status

read_only = ToolAnnotations(readOnlyHint=True)


def wps_status(document: str = DEFAULT) -> dict[str, Any]:
    """List live document IDs and seconds since polling. Include selected document information."""
    document = document or default_document()
    state = status()
    state["selected"] = document
    if document in state["documents"]:
        state["info"] = command("info", document=document)
    return state


def wps_outline(level: int | None = None, document: str = DEFAULT) -> dict[str, Any]:
    """Return nonempty headings with WPS offsets and one-based paragraph indices."""
    data = command("headings", *([] if level is None else [level]), document=document)
    rows = [row for row in data["rows"] if row["text"].strip()]
    return {"count": len(rows), "rows": rows}


def wps_read(
    start: int,
    end: int | None = None,
    mode: Literal["paragraph", "range", "section"] = "paragraph",
    document: str = DEFAULT,
) -> dict[str, Any]:
    """Paragraphs are one-based inclusive (20 per call). Range uses [start,end). Section starts at a heading."""
    if mode == "range":
        if end is None:
            raise ValueError("Specify an exclusive end")
        return command("read", start, end, document=document)
    if mode == "section":
        rows = wps_outline(document=document)["rows"]
        heading = next((h for h in rows if h["index"] == start), None)
        if not heading:
            raise ValueError("Use a heading paragraph index from wps_outline")
        boundary = next(
            (
                h["index"] - 1
                for h in rows
                if h["index"] > start and h["level"] <= heading["level"]
            ),
            None,
        )
        if boundary is None:
            boundary = command("info", document=document)["paragraphs"]
        last = min(boundary, start + 19, end if end is not None else boundary)
        result = command("paragraph", start, last, document=document)
        return dict(
            result,
            section_end=boundary,
            next_paragraph=last + 1 if last < boundary else None,
        )
    return command("paragraph", start, start if end is None else end, document=document)


def wps_search(text: str, document: str = DEFAULT) -> dict[str, Any]:
    """Find up to 20 literal matches. Only verified positions are usable for edits."""
    return command("search", text, document=document)


def wps_selection(document: str = DEFAULT) -> dict[str, Any]:
    """Read current selection offsets and text from the paired editor."""
    return command("selection", document=document)


def wps_objects(
    kind: Literal["summary", "table", "formulas", "inline", "floating"] = "summary",
    index: int | None = None,
    first: int = 1,
    last: int | None = None,
    document: str = DEFAULT,
) -> dict[str, Any]:
    """Read counts, table rows, numbered linear formulas or an original image as a data URI."""
    if kind == "summary":
        return command("objects", document=document)
    if kind == "formulas":
        return command(
            "formulas", *([] if index is None else [index]), document=document
        )
    if not index:
        raise ValueError("Supply a one-based object index")
    if kind == "table":
        return command(
            "table", index, first, *([] if last is None else [last]), document=document
        )
    return command("image", kind, index, document=document)


def wps_edit(
    start: int,
    original: str,
    text: str,
    action: Literal["replace", "insert-after"] = "replace",
    apply: bool = False,
    document: str = DEFAULT,
) -> dict[str, Any]:
    """Preview a single tracked edit. Apply only with user authorization. Original is exact text or insertion anchor."""
    if start < 0 or not original:
        raise ValueError("Supply verified start and original text")
    return command(
        "edit", action, start, original, text, apply=apply, document=document
    )


def wps_comments(
    action: Literal["list", "ref", "add", "edit", "reply", "delete"] = "list",
    comment_id: str = "",
    text: str = "",
    start: int | None = None,
    original: str = "",
    offset: int = 0,
    limit: int = 10,
    apply: bool = False,
    document: str = DEFAULT,
) -> dict[str, Any]:
    """Read WPS comments and references. Mutations preview by default. Add requires start and original."""
    if action == "list":
        return command("comments", offset, limit, document=document)
    if action == "add":
        if start is None or not original:
            raise ValueError("Missing anchor")
        args = [start, original, text]
    else:
        if not comment_id:
            raise ValueError("Missing comment_id")
        args = [comment_id, text]
    return command("comment-" + action, *args, document=document, apply=apply)


def wps_revisions(
    action: Literal["list", "on", "off", "accept", "reject"] = "list",
    index: int | None = None,
    current: dict | None = None,
    offset: int = 0,
    limit: int = 10,
    apply: bool = False,
    document: str = DEFAULT,
) -> dict[str, Any]:
    """List revisions or preview changes. Accept/reject require explicit authorization and the preview current object."""
    if action == "list":
        return command("revisions", offset, limit, document=document)
    if action in ("on", "off"):
        return command("tracking", action, apply=apply, document=document)
    if not index or (apply and not current):
        raise ValueError("Supply index and, when applying, current from preview")
    ordered = {
        k: current[k]
        for k in ("index", "author", "date", "type", "start", "end", "text")
        if current and k in current
    }
    return command(action, index, json.dumps(ordered), apply=apply, document=document)


def register(mcp: FastMCP) -> None:
    for tool in (
        wps_status,
        wps_outline,
        wps_read,
        wps_search,
        wps_selection,
        wps_objects,
    ):
        mcp.add_tool(tool, annotations=read_only)
    for tool in (wps_edit, wps_comments, wps_revisions):
        mcp.add_tool(tool)
