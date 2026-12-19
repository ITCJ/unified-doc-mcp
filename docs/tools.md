# 使用示例

将示例占位符替换为自己的文档和块 ID。客户端通过 MCP 调用工具，参数为 JSON。

## 飞书

1. doc_status 检查个人登录。doc_outline 读取标题，doc_search 搜索关键字。无标题文档可直接搜索。
2. doc_read 传入 document、start，可选 end、revision。mode 为 range 时含首尾块，为 section 时读取标题下的内容。
3. doc_edit 的 action 可选 block_replace、block_insert_after 或 block_delete。插入和替换使用 Markdown。以下参数只预览。

```json
{"document":"https://example.feishu.cn/docx/Example123","block_id":"BLOCK_ID","action":"block_insert_after","content":"示例段落","apply":false}
```

4. doc_comments 支持 list、replies、add、reply、resolve、restore。doc_history 列出历史快照，不能接受或拒绝修订。

## 网页 WPS

- wps_status 列出在线文档。wps_outline 读取标题。wps_read 的 paragraph 模式使用一基段号，最多 20 段。section 模式用 next_paragraph 续读，range 使用左闭右开字符范围。
- wps_search 返回最多 20 个匹配。仅用 verified=true 的位置编辑。wps_selection 读取当前选区。wps_objects 读取表格、公式、图片和统计。
- wps_edit 预览 replace 或 insert-after。wps_comments 读取、添加、修改、回复或删除批注。wps_revisions 管理修订开关及单条修订。接受或拒绝时必须带上预览返回的 current 对象。
- 检查 verified、restore_error 和修订列表。锁只协调服务发起的写入，网页协作者可同时修改。

## 桌面

word_read 的 op 可选 documents、info、selection、context、headings、paragraph、read、search、comments、revisions。除 documents 外均提供 path。paragraph 的 start 和 end 是一基段号，最多 20 段。context 使用字符位置 start。read 使用左闭右开范围，最多 8000 个宿主坐标单位。comments 和 revisions 按 offset、limit 分页。

word_edit 需要 path、start、original 和 text。只处理单段普通文字，避开域、公式和已有修订。先检查 info 和原文。提交需要开启修订，修改后回读并由用户决定是否保存。现代批注的回复和草稿可能不可见。

wps_local_read 省略 path 时列出文件。指定返回的 path 后，从 start 开始读取 limit 段，最多 20 段。段号按 DOCX XML 顺序计数，包含表格段落。仅返回已保存的普通文字。正文 XML 超过 32 MiB 时拒绝解析。

## 排查

- 看不到工具时检查客户端可执行文件路径，重新连接后再列出工具。
- 飞书提示未就绪时检查运行客户端的用户、PATH、钥匙串和个人登录。文档无权限时先确认同账号可在浏览器访问。
- 网页 WPS 离线时唤醒已配对标签页，检查 ScriptCat 与端口。需要看启动错误时，先检查有无正在运行的共享进程，再在前台运行 wps-web-bridge serve。
- Word 提示路径变化时重新列出文档，确认当前活动窗口。WPS 没列出文档时确认文件已保存为本地 DOCX，且应用仍持有该文件。
