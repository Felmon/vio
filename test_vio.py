import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import vio


def pair(a, b, sha="a"):
    return {s: dict(version=v, sha=sha * 40) for s, v in zip(vio.REPOS, [a, b])}


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.old = pair("155.0.1.9", "158.0.1.9")
        self.new = pair("158.0.1.10", "158.0.1.10")

    def test_gate(self):
        self.assertTrue(vio.eligible(self.old, self.new))
        self.assertFalse(vio.eligible(self.old, pair("158.0.1.10", "158.0.1.11")))
        self.assertFalse(vio.eligible(self.old, pair("157.0.0.0", "157.0.0.0")))
        self.assertFalse(vio.eligible(self.new, self.new))
        self.assertTrue(vio.eligible(self.new, pair("158.0.1.10", "158.0.1.10", "b")))

    def test_ambiguous_desktop(self):
        with self.assertRaises(ValueError):
            vio.version("desktop", lambda _: "Chromium 158.0.1.1 Chromium 158.0.1.2")

    def test_phone_manifest(self):
        with self.assertRaises(ValueError):
            vio.version("phone", lambda p: "- Chromium: `155.0.1.9`" if p == "README.md"
                        else '{"target_chromium":"155.0.1.8"}')

    def test_transaction(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.argv", ["vio", "sync"]), \
                patch.object(vio, "LOCK", Path(tmp) / "pins.json"), \
                patch.object(vio, "latest", return_value=self.new), patch.object(vio, "prepare") as prep:
            vio.LOCK.write_text(json.dumps(self.old))
            prep.side_effect = ValueError("source mismatch")
            with self.assertRaises(ValueError):
                vio.main()
            self.assertEqual(json.loads(vio.LOCK.read_text()), self.old)
            prep.side_effect = None
            vio.main()
            self.assertEqual(json.loads(vio.LOCK.read_text()), self.new)

    def test_wrong_runtime(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.argv", ["vio", "stage", "--src", tmp, "--side", "desktop"]), \
                patch.object(vio.subprocess, "run") as run:
            (Path(tmp) / "chrome").mkdir()
            (Path(tmp) / "chrome/VERSION").write_text("MAJOR=1\nMINOR=0\nBUILD=0\nPATCH=0")
            with self.assertRaises(ValueError):
                vio.main()
            run.assert_not_called()
