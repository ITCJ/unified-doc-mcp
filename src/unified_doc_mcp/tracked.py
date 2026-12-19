"""Extracted from ykuwai/ms-word-mcp under MIT. See THIRD_PARTY.md."""

def clean_text(text: str) -> str:
    """A range's text without its paragraph mark or cell marker."""
    return (text or "").rstrip("\r\x07")


def tracked_text(read, start: int, end: int, spans: list[tuple[int, int]]) -> tuple[str, dict]:
    """The text of [start, end) as Word shows it, and what is struck out in it.

    A tracked deletion stays in a range's text while the markup is shown.
    `read(a, b)` answers the text between two positions; `spans` are the
    deletions. Answers the text left, and the fields to add to a paragraph's
    description: `deleted_text`, and `deleted` when all of it is marked.
    """
    kept, gone, at, mark_gone = [], [], start, False
    for a, b in sorted(spans):
        a, b = max(a, at), min(b, end)
        if a >= b:
            continue
        kept.append(read(at, a) or "" if a > at else "")
        gone.append(read(a, b) or "")
        at = b
        mark_gone = mark_gone or b == end
    if at < end:
        kept.append(read(at, end) or "")
    text = "".join(kept)
    if not gone:
        return text, {}
    extra = {"deleted_text": clean_text("".join(gone))}
    if mark_gone and not clean_text(text):
        extra["deleted"] = True
    return text, extra
