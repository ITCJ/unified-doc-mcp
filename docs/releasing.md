# 维护及发布

使用 Python 3.11+、uv 和 Node.js。项目采用 src 布局，pyproject.toml 定义包、版本和入口。uv.lock 固定源码安装环境。configs/ 只存可移植示例，本机生成的绝对路径在 .local/configs/。

## 本地验证

在项目根目录执行以下命令。依赖下载需要网络。测试不要求飞书账号、真实 Office 应用或浏览器。

```sh
uv sync --frozen
sh scripts/test_release.sh
```

脚本先检查锁文件并从源码包构建 wheel，检查资源和个人路径，生成 dist/SHA256SUMS，再在临时环境安装 wheel。测试在源码目录之外运行，使用独立的 HOME、临时回环端口和模拟浏览器。CI 在 Linux 和 macOS 执行相同检查。

可选实机测试使用 WPS_DEFAULT_DOCUMENT 指定已配对文件，运行 .venv/bin/python tests/web_live.py。只验证读取和预览。实机测试不进入 CI。

## 发布检查表

1. 修改 pyproject.toml 版本并更新 README 的安装示例及 CHANGELOG.md。运行 uv lock --default-index https://pypi.org/simple。
2. 核对代码及脚本的分发授权、第三方声明、发布账号和包名。确认 README 的平台及权限说明仍然准确。
3. 运行上述验证，复查构建物内容和校验值。自动扫描只覆盖常见风险，不能替代人工检查。
4. 仅分发本次版本的 wheel、tar.gz、unified-doc-mcp.user.js 和 SHA256SUMS。不要打包工作目录、虚拟环境、安装链接或任何用户凭据。公开上传需维护者另行确认。
