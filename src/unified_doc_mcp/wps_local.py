"""Read saved DOCX paragraphs for files held open by WPS on macOS."""

import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def open_paths():
    if sys.platform != "darwin":
        raise RuntimeError("Requires WPS for macOS")
    result = subprocess.run(
        ["/usr/sbin/lsof", "-nP", "-c", "/^wpsoffice$/", "-F0n"],
        capture_output=True,
        timeout=12,
    )
    if result.returncode and not result.stdout and result.stderr:
        raise RuntimeError("Unable to list WPS open files")
    paths = set()
    for field in result.stdout.split(b"\0"):
        field = field.lstrip(b"\n")
        if field.startswith(b"n/") and field.lower().endswith(b".docx"):
            file = Path(field[1:].decode())
            if not file.name.startswith(("~$", ".~")) and file.is_file():
                paths.add(str(file))
    return sorted(paths)


def snapshot(path, start, limit):
    paths = open_paths()
    meta = {"source": "saved_docx", "includes_unsaved_changes": False}
    if not path:
        return dict(meta, documents=paths)
    if path not in paths:
        raise ValueError("Select an open DOCX path returned by wps_local_read")
    if start < 1 or not 1 <= limit <= 20:
        raise ValueError("Use start >= 1 and limit 1..20")
    with ZipFile(path) as archive:
        part = archive.getinfo("word/document.xml")
        if part.file_size > 32 * 1024**2:
            raise ValueError("Document XML exceeds 32 MiB")
        body = ET.fromstring(archive.read(part)).find(W + "body")
    rows = []
    for index, para in enumerate(body.iter(W + "p"), 1):
        if index < start:
            continue
        if len(rows) == limit:
            return dict(meta, rows=rows, next_paragraph=index)
        rows.append(
            {"index": index, "text": "".join(t.text or "" for t in para.iter(W + "t"))}
        )
    return dict(meta, rows=rows, next_paragraph=None)
