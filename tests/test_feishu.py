import json
import unittest
from unittest.mock import patch

from unified_doc_mcp import feishu
from unified_doc_mcp.server import doc_status

URL = "https://example.feishu.cn/docx/Example123"


class NativeDocsTests(unittest.TestCase):
    @patch("unified_doc_mcp.feishu.cli")
    def test_personal_login(self, cli):
        for available in (False, True):
            cli.return_value = {
                "identity": "bot",
                "identities": {"user": {"available": available}},
            }
            self.assertEqual(doc_status()["ready"], available)
        cli.return_value = {}
        self.assertFalse(doc_status()["ready"])

    def test_target(self):
        self.assertEqual(feishu.document_url(URL + "?from=share#x"), URL)
        for url in (
            "https://example.feishu.cn/file/File123",
            "https://notfeishu.cn/docx/Example",
            "https://example.feishu.cn.evil.org/wiki/abc",
        ):
            with self.assertRaises(ValueError):
                feishu.document_url(url)

    @patch("unified_doc_mcp.feishu.cli")
    def test_block(self, cli):
        feishu.fetch(URL, "range", start="b1")
        self.assertEqual(
            cli.call_args.args[-4:], ("--start-block-id", "b1", "--end-block-id", "b1")
        )
        with self.assertRaises(ValueError):
            feishu.update(URL, "block_delete", "b1,b2", "", True)

    @patch("unified_doc_mcp.feishu.cli")
    def test_preview(self, cli):
        feishu.update(URL, "block_replace", "b1", "@private.txt", False)
        self.assertIn("--dry-run", cli.call_args.args)
        self.assertEqual(cli.call_args.kwargs["content"], "@private.txt")
        feishu.comments(URL, "reply", "c1", "", "测试", "", False)
        self.assertIn("--dry-run", cli.call_args.args)
        self.assertEqual(json.loads(cli.call_args.kwargs["content"])[0]["text"], "测试")
        feishu.comments(URL, "resolve", "c1", "", "", "", True)
        self.assertNotIn("--dry-run", cli.call_args.args)
