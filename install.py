"""Install the locked environment, generate client snippets and optionally register via Magpie."""

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--magpie", action="store_true")
parser.add_argument("--agents", default="claude,opencode,cursor")
parser.add_argument(
    "--codex", action="store_true", help="Register Codex directly over STDIO"
)
parser.add_argument("--config-only", action="store_true")
args = parser.parse_args()
if not args.config_only:
    subprocess.run(["uv", "sync", "--frozen"], cwd=ROOT, check=True)
binary = (
    ROOT
    / ".venv"
    / ("Scripts/unified-doc-mcp.exe" if os.name == "nt" else "bin/unified-doc-mcp")
)
if not binary.is_file():
    raise SystemExit("Missing MCP entry point. Run uv sync --frozen first.")
command = str(binary)
configs = ROOT / ".local" / "configs"
configs.mkdir(parents=True, exist_ok=True)
(configs / "codex.toml").write_text(
    "[mcp_servers.unified-doc-mcp]\ncommand = "
    + json.dumps(command, ensure_ascii=False)
    + "\ntool_timeout_sec = 120\n",
    encoding="utf8",
)
standard = {"mcpServers": {"unified-doc-mcp": {"command": command, "args": []}}}
opencode = {
    "mcp": {
        "unified-doc-mcp": {"type": "local", "command": [command], "timeout": 120000}
    }
}
for name, config in [
    ("claude", standard),
    ("cursor", standard),
    ("opencode", opencode),
]:
    (configs / f"{name}.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
if args.magpie:
    if not shutil.which("magpie"):
        raise SystemExit("Magpie not installed. Use the generated config snippets.")
    if args.codex and "codex" in args.agents.split(","):
        raise SystemExit("Select one registration method for Codex.")
    show = subprocess.run(
        ["magpie", "library", "mcp", "show", "unified-doc-mcp"],
        capture_output=True,
        text=True,
        check=False,
    )
    if show.returncode == 0:
        existing = json.loads(show.stdout)
        if existing.get("command") != command or set(existing["agents"]) != set(
            args.agents.split(",")
        ):
            raise SystemExit(
                "Magpie already has a different unified-doc-mcp registration."
            )
    else:
        subprocess.run(
            [
                "magpie",
                "library",
                "mcp",
                "add",
                "unified-doc-mcp",
                command,
                "agents=" + args.agents,
                "timeout=30",
                "call-timeout=120",
                "--local",
            ],
            check=True,
        )
if args.codex:
    show = subprocess.run(
        ["codex", "mcp", "get", "unified-doc-mcp", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if show.returncode == 0:
        if json.loads(show.stdout)["transport"].get("command") != command:
            raise SystemExit(
                "Codex already has a different unified-doc-mcp registration."
            )
    else:
        subprocess.run(
            ["codex", "mcp", "add", "unified-doc-mcp", "--", command], check=True
        )
print(command)
