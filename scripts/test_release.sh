#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
root="$PWD"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
uv lock --check --default-index https://pypi.org/simple
uv build --default-index https://pypi.org/simple
python3 scripts/check_dist.py
node tests/desktop.cjs
node tests/userscript.cjs
version=$(python3 -c 'import tomllib;print(tomllib.load(open("pyproject.toml","rb"))["project"]["version"])')
uv venv "$temp/env" --python "${PYTHON:-python3}"
py="$temp/env/bin/python"
uv pip install --python "$py" --default-index https://pypi.org/simple "$root/dist/unified_doc_mcp-$version-py3-none-any.whl"
cd "$temp"
unset PYTHONPATH WPS_DEFAULT_DOCUMENT
export HOME="$temp/home" WPS_BRIDGE_STATE="$temp/state"
mkdir -p "$HOME"
export PATH="$temp/env/bin:/usr/bin:/bin"
"$py" -m unittest discover -s "$root/tests"
"$py" "$root/tests/feishu_stdio.py"
"$py" "$root/tests/web_smoke.py"
"$temp/env/bin/wps-web-bridge" --help >/dev/null
