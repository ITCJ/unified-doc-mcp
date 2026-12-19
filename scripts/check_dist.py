"""Validate the release archives without importing the checkout."""

import hashlib
import re
import tarfile
import tomllib
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
dist = root / "dist"
version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
base = f"unified_doc_mcp-{version}"
wheel = dist / f"{base}-py3-none-any.whl"
source = dist / f"{base}.tar.gz"
required = {
    "unified_doc_mcp/word.applescript",
    "unified_doc_mcp/word.js",
    "unified_doc_mcp/desktop.js",
    "unified_doc_mcp/web/wps.user.js",
    "unified_doc_mcp/server.py",
    "unified_doc_mcp/web/bridge.py",
}
blocked = {".local", ".venv", ".git", "__pycache__", "keys.json", "legacy-document"}
private = re.compile(
    rb"/Users/[a-zA-Z0-9_][^/\s]+/|/home/[a-zA-Z0-9_][^/\s]+/|[A-Za-z]:\\Users\\|/office/w/[A-Za-z0-9_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)


def inspect(name, data):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or blocked.intersection(path.parts):
        raise ValueError(f"Unexpected archive path: {name}")
    if path.suffix in {".docx", ".log", ".pyc", ".pdf"} or private.search(data):
        raise ValueError(f"Inspect potentially private content: {name}")
    if name.endswith("wps.user.js"):
        if data != (root / "src/unified_doc_mcp/web/wps.user.js").read_bytes():
            raise ValueError("Userscript differs from public source")
        if re.search(
            rb"[a-fA-F0-9]{64}|LOCAL_SCRIPT_KEY|PINNED_FILE_ID|LEGACY_FILE_ID", data
        ):
            raise ValueError("Unexpected embedded credential or template")


with zipfile.ZipFile(wheel) as z:
    names = set(z.namelist())
    if required - names or not any(n.endswith("/entry_points.txt") for n in names):
        raise ValueError(f"Missing wheel resources: {required - names}")
    for notice in (root / "licenses").glob("*.txt"):
        if not any(n.endswith("/" + notice.name) for n in names):
            raise ValueError(f"Missing notice: {notice.name}")
    for name in names:
        inspect(name, z.read(name))

with tarfile.open(source) as tar:
    names = set(tar.getnames())
    for file in (
        "uv.lock",
        "install.py",
        "README.md",
        "tests/web_smoke.py",
        "scripts/check_dist.py",
        "docs/releasing.md",
        "configs/codex.toml",
    ):
        if f"{base}/{file}" not in names:
            raise ValueError(f"Missing source file: {file}")
    for item in tar:
        if item.isfile():
            inspect(item.name, tar.extractfile(item).read())
        elif not item.isdir():
            raise ValueError(f"Unexpected link: {item.name}")

script = dist / "unified-doc-mcp.user.js"
script.write_bytes((root / "src/unified_doc_mcp/web/wps.user.js").read_bytes())
checksums = "".join(
    f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
    for p in (wheel, source, script)
)
(dist / "SHA256SUMS").write_text(checksums, encoding="ascii")
print(checksums, end="")
