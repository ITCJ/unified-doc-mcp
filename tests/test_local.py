from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from unified_doc_mcp import desktop, wps_local


class LocalTests(TestCase):
    @patch.object(wps_local, "open_paths")
    def test_saved_page(self, paths):
        with TemporaryDirectory() as folder:
            path = str(Path(folder) / "test.docx")
            with ZipFile(path, "w") as doc:
                doc.writestr(
                    "word/document.xml",
                    '<document xmlns="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                    "<body><p><r><t>one</t></r></p><p><r><t>two</t></r></p></body></document>",
                )
            paths.return_value = [path]
            data = wps_local.snapshot(path, 1, 1)
            self.assertEqual(data["next_paragraph"], 2)
            self.assertEqual(data["rows"][0]["text"], "one")
            self.assertFalse(data["includes_unsaved_changes"])
            paths.return_value = []
            with self.assertRaises(ValueError):
                wps_local.snapshot(path, 1, 1)

    @patch("sys.platform", "darwin")
    @patch.object(desktop, "_word_live")
    @patch.object(desktop, "_jxa")
    def test_no_write_without_tracking(self, jxa, live):
        live.return_value = {"path": "/test.docx", "tracking": False}
        with self.assertRaisesRegex(ValueError, "Track Changes"):
            desktop.word_query(dict(path="/test.docx", op="replace", apply=True))
        live.assert_called_once_with("status")
        self.assertFalse(jxa.call_args.args[0]["apply"])
