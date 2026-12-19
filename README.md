# unified-doc-mcp

[![Release](https://img.shields.io/github/v/release/ITCJ/unified-doc-mcp)](https://github.com/ITCJ/unified-doc-mcp/releases/latest)
[![CI](https://github.com/ITCJ/unified-doc-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/ITCJ/unified-doc-mcp/actions/workflows/test.yml)
[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)

[![Greasy Fork](https://img.shields.io/badge/Greasy_Fork-安装脚本-168253)](https://greasyfork.org/zh-CN/scripts/611806-unified-doc-mcp-wps)
[![ScriptCat](https://img.shields.io/badge/ScriptCat-安装脚本管理器-2563eb)](https://scriptcat.org/)
[![WPS](https://img.shields.io/badge/WPS-公开脚本_3.0-168253)](https://github.com/ITCJ/unified-doc-mcp/releases/latest/download/unified-doc-mcp.user.js)
[![Pairing](https://img.shields.io/badge/本机配对-使用指南-555)](#网页-wps)

一个本地运行的 STDIO MCP 服务，提供 19 个文档工具。只需配置自己使用的后端。未登录飞书、没有安装 Office 或浏览器插件时，仍可启动服务和列出工具。

| 文档来源 | 工具 | 能力与限制 |
| --- | --- | --- |
| 飞书原生文档 `/docx/`、`/wiki/` | `doc_*` × 7 | 用个人身份读写块、搜索、管理评论和查看版本。无实时选区 |
| 飞书内嵌 WPS `/file/` | 网页 `wps_*` × 9 | 已配对标签页的正文、选区、对象、批注、修订和编辑 |
| macOS Microsoft Word | `word_read`、`word_edit` | 实时读取、预览和单段修订。写入需开启修订，不自动保存 |
| macOS 桌面 WPS | `wps_local_read` | 列出打开的 DOCX，按段读取磁盘版本。无法读取未保存修改或写入 |

## 快速开始

需要 Python 3.11+ 和 uv。可从 GitHub 安装指定版本，再生成客户端配置或直接使用下方示例。

```sh
uv tool install git+https://github.com/ITCJ/unified-doc-mcp.git@v0.3.0
```

也可在 [Releases](https://github.com/ITCJ/unified-doc-mcp/releases) 下载 wheel，在附件所在目录安装。

```sh
uv tool install ./unified_doc_mcp-0.3.0-py3-none-any.whl
```

也可解压源码包，在含有 pyproject.toml 的目录运行下列命令。源码安装使用锁定版本，配置片段生成到本机的 .local/configs/。不加参数时不修改任何客户端。

```sh
python3 install.py
```

两种安装方式任选一种。wheel 安装后在客户端配置中添加以下条目。若客户端没有继承终端的 PATH，将 command 改成可执行文件绝对路径。源码安装可直接使用生成的配置片段。

```json
{
  "mcpServers": {
    "unified-doc-mcp": {
      "command": "unified-doc-mcp",
      "args": []
    }
  }
}
```

[configs](configs/) 包含 Codex、Claude Code、Cursor 和 OpenCode 模板。源码安装可选 `python3 install.py --codex` 直接注册 Codex，或用 `--magpie` 向 Claude Code、Cursor 和 OpenCode 分发。两项可同时传入。已存在不同路径时安装器会停止，保留原有配置。

重新连接 MCP 客户端后应看到 19 个工具。不要将 STDIO 进程作为 HTTP 服务访问。以下操作均可用于首次检查。

| 想验证的功能 | 调用 |
| --- | --- |
| 飞书个人登录 | `doc_status({})` |
| 网页 WPS 配对 | `wps_status({})` |
| 已打开的 Word 文件 | `word_read({"op":"documents"})` |
| WPS 已打开的 DOCX | `wps_local_read({})` |

## 后端配置

### 飞书原生文档

另行安装官方 Lark CLI，确保 `lark-cli` 在 PATH 或 ~/.local/bin 下。本机验证版本为 1.0.101。已有用户配置可直接运行 `lark-cli auth status --json`，避免在日志中公开输出。新账号按需运行以下命令，已有应用可省略初始化。

```sh
lark-cli config init --new --brand feishu --lang zh
lark-cli auth login --scope 'docx:document:readonly wiki:node:read docs:document.comment:read'
```

这是只读授权请求示例。请核对实际获授权限和目标文档的共享范围。编辑或评论写入需要额外授权。机器人身份无法用于本服务。先用 doc_outline 或 doc_search 找到块 ID，再用 doc_read 读取。

### 网页 WPS

**一次安装，首次配对，每份文件独立授权。** 公开版脚本不包含个人文档 ID、浏览器凭据或本机密钥。不需要网页 WPS 的用户可跳过本节。

1. 安装 [ScriptCat](https://scriptcat.org/)，点击页面顶部的 WPS 徽章安装公开脚本。也可以在本机执行 `wps-web-bridge universal`，用浏览器打开命令返回的公开脚本地址，安装 Unified Doc MCP · WPS 3.0。源码安装请把命令名换成 `.venv/bin/wps-web-bridge`。如果已有旧桥接，请先停止旧进程再运行命令。
2. 在飞书打开 /file/ 文字编辑页，点击「允许连接」。首次使用会显示 10 位配对码。在本机终端执行以下命令，用显示的配对码替换 CODE。仅确认你刚刚在目标浏览器发起的请求，配对码五分钟有效，使用一次即失效。

```sh
wps-web-bridge approve CODE
wps-web-bridge status
```

3. 等待排版完成。status 的 browsers 列出已配对浏览器的短 ID，paired_documents 关联在线文件和浏览器。也可以用 MCP 的 wps_status 查看 documents 和 titles。标题可能重复，调用时用 document 指定文件 ID。
4. 同一浏览器之后无需重新配对。新文件仍要单独允许。通过脚本菜单「切换当前文档连接」断开单个文档，或用 `wps-web-bridge revoke BROWSER_ID` 撤销整个浏览器的公开版配对。每个文件建议只打开一个编辑标签。断开后在线列表最多延迟 20 秒更新。

可以直接分发发行附件 `unified-doc-mcp.user.js`，或从上方公开脚本链接查看源码并打开 Raw 安装。默认端口下本机安装地址为 `http://127.0.0.1:18743/unified-doc-mcp.user.js`。所有入口使用同一份脚本。也可通过 [Greasy Fork](https://greasyfork.org/zh-CN/scripts/611806-unified-doc-mcp-wps) 安装脚本。其他脚本管理器未经实机验证。

从 2.0 升级时覆盖同名脚本并刷新已保存的页面。保留脚本管理器内已有的逐文件选择，旧版自动绑定的文件可能需要重新点一次允许。旧版已安装脚本能暂时连接，但不再生成带密钥的脚本。旧命令 pair 也返回公开版。旧版凭据不受新版 revoke 管理，迁移后请停用旧脚本。

服务按需启动本机桥接进程。默认地址为 127.0.0.1:18743。可通过 WPS_BRIDGE_PORT 与 WPS_BRIDGE_STATE 修改端口和状态目录，命令行和 MCP 需使用相同环境。更换端口后在脚本菜单中设置相同端口，刷新并重新配对。可用 WPS_DEFAULT_DOCUMENT 设置默认文件 ID。关闭 MCP 客户端不会关闭共享桥接进程。

### macOS 桌面

先打开文档，再授予运行 MCP 的宿主必要的自动化或文件访问权限。Word 使用系统 osascript 和随包提供的 word-live 脚本，后续调用传入已核对的活动文档绝对路径。桌面 WPS 使用系统 lsof 和 DOCX 内的 XML，无需浏览器插件。

## 使用与维护

- [工具、示例与故障排查](docs/tools.md)
- [安全与隐私](SECURITY.md)
- [测试及发布流程](docs/releasing.md)
- [变更记录](CHANGELOG.md) · [第三方来源与许可](THIRD_PARTY.md)

所有编辑默认预览。核对原文并获得用户明确授权后再传入 apply=true。超时后先回读，避免重复提交。桌面能力仅在 macOS 验证，网页功能依赖飞书 WebOffice 接口。
