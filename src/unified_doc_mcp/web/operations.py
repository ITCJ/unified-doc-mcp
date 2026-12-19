"""Compose SDK calls while the broker holds the document's write lock."""

import time


def checked(result):
    if "error" in result:
        raise RuntimeError(result["error"])
    return result


def tracking(call, enabled):
    result = call("tracking", ["on" if enabled else "off"], apply=True)
    for delay in (0, 0.3, 0.8, 1.5):
        time.sleep(delay)
        if checked(call("objects"))["tracking"] is enabled:
            return {"tracking": enabled}
    raise RuntimeError(result.get("error", "Tracking change not confirmed"))


def edit(call, action, args, apply):
    if action not in ("insert-after", "replace") or len(args) != 3:
        raise ValueError("Expected action, start, original and new text")
    preview = checked(call(action, args))
    if not apply:
        return preview
    before = checked(call("objects"))
    if not isinstance(before.get("tracking"), bool):
        raise TypeError("Unknown tracking state")
    outcome = {}
    try:
        if not before["tracking"]:
            tracking(call, True)
        result = checked(call(action, args, apply=True))
        start = result["start"]
        current = checked(call("objects"))
        matches = result.get("verified") is True
        if args[2]:
            stop = start + len(args[2].encode("utf-16-le")) // 2
            matches = checked(call("read", [str(start), str(stop)]))["text"] == args[2]
        outcome.update(
            result,
            verified=matches,
            revisions_before=before["revisions"],
            revisions_after=current["revisions"],
        )
        if not matches:
            outcome["warning"] = "Readback differs. Inspect revisions before any retry."
    except (RuntimeError, ValueError, KeyError, TypeError) as exc:
        outcome["error"] = f"{exc}. Check document before retrying."
    finally:
        if not before["tracking"]:
            try:
                tracking(call, False)
            except (RuntimeError, ValueError, KeyError, TypeError) as exc:
                outcome["restore_error"] = str(exc)
    return outcome
