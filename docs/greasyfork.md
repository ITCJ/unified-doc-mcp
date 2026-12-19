## Unified Doc MCP · WPS

此脚本将飞书内嵌的 WPS 文字编辑器连接到本机 Unified Doc MCP 服务。支持读取标题、段落、选区、表格、公式、批注和修订。编辑操作默认预览。

### 安装

1. 从 [GitHub](https://github.com/ITCJ/unified-doc-mcp) 安装 MCP。需要 Python 3.11+ 和 uv。
2. 安装本页脚本。在本机终端运行 `wps-web-bridge status` 启动桥接。
3. 打开飞书的 Word 文件编辑页，点击「允许连接」。
4. 首次连接时，页面显示配对码。在本机终端执行 `wps-web-bridge approve CODE`，将 CODE 替换为该配对码。
5. 在 MCP 客户端调用 `wps_status` 检查在线文档。

安装、客户端配置和故障排查见 [项目 README](https://github.com/ITCJ/unified-doc-mcp#readme)。

### 权限与数据

脚本只匹配飞书 WebOffice 文字编辑页。它通过 127.0.0.1 连接本机服务，使用用户脚本存储保存配对凭据。每份文档需单独确认连接，配对码五分钟有效。脚本没有内置个人密钥。要断开文档，请使用脚本菜单。要撤销浏览器授权，请运行 `wps-web-bridge revoke BROWSER_ID`。

当前的安装验证使用 ScriptCat。反馈问题请到 [GitHub Issues](https://github.com/ITCJ/unified-doc-mcp/issues)。
