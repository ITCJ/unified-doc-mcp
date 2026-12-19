import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from unified_doc_mcp.web import bridge


class PairingTests(unittest.TestCase):
    def test_migration(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(bridge, "STATE", Path(folder)),
            patch.object(bridge, "keys", {"script": "sample"}, create=True),
            patch.dict(os.environ, {}, clear=True),
        ):
            self.assertEqual(bridge.default_document(), "")
            doc = "exampleFile1"
            fresh = bridge.script_key(doc)
            self.assertNotEqual(fresh, "sample")
            (Path(folder) / "legacy-document").write_text(doc)
            self.assertEqual(bridge.script_key(doc), "sample")
            os.environ["WPS_DEFAULT_DOCUMENT"] = "exampleFile2"
            self.assertEqual(bridge.default_document(), "exampleFile2")
            self.assertNotEqual(bridge.script_key("exampleFile2"), "sample")

    def test_expiry_restart_and_revoke(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            registry = bridge.Pairings(state)
            with patch("time.monotonic", return_value=1):
                code = registry.begin("a" * 64)["code"]
            with patch("time.monotonic", return_value=301):
                with self.assertRaises(ValueError):
                    registry.approve(code)
            token = "b" * 64
            grant = registry.approve(registry.begin(token)["code"])
            fresh = bridge.Pairings(state)
            self.assertTrue(fresh.begin(token)["paired"])
            self.assertNotIn(token, (state / "browsers.json").read_text())
            fresh.revoke(grant["browser"])
            self.assertFalse(bridge.Pairings(state).begin(token)["paired"])
