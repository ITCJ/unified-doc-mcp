# 上游来源

本目录按提交固定来源。每项附带上游完整 MIT 许可和版权声明。路径以各仓库根目录为基准。

| 上游及固定提交 | 取用的文件与函数 | 本地实现 | 许可 |
|---|---|---|---|
| [lc2panda/wps-skills](https://github.com/lc2panda/wps-skills/tree/a82533662268b3245f93d8685bc45dffede048b6) | wps-claude-assistant/main.js 中的 handleGetOpenDocuments、handleGetComments，handlers/word-handler.js 中的 getActiveDocument | wps.js 将宿主作为参数传入，统一一基索引、选区、评论锚点和文档状态。没有引入上游服务器或注册脚本。 | [MIT](licenses/wps-skills.txt) |
| [ykuwai/ms-word-mcp](https://github.com/ykuwai/ms-word-mcp/tree/12aa01c9509e1485cffa17e364d74d12e46c87fe) | src/ms_word_mcp/tools/_outline.py，_word.py 的 clean_text、tracked_text，mac.py 的 _info | outline.py 保留上游实现。tracked.py 仅提取两个纯函数。word.js 参考大纲级别映射。 | [MIT](licenses/ms-word-mcp.txt) |
| [ykarapazar/word-mcp-live](https://github.com/ykarapazar/word-mcp-live/tree/9d5324a2b884149e76d05026615ca60a084396cf) | word_document_server/core/word_mac.py 中的 _run_jxa、_doc_finder_js、mac_list_open、mac_get_comments、mac_list_revisions、mac_replace_text | desktop.py 通过独立 JSON 参数传递请求。word.js 和 desktop.js 适配文档枚举、批注、修订、同名检测与 finally 恢复。搜索逐段回读，避免移动选区。 | [MIT](licenses/word-mcp-live.txt) |

原始仓库仅用于提取。运行本目录无需下载其余源码、宏模板或安装其 MCP 服务。
