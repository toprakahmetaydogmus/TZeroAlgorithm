import base64
import hashlib
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from tzero import desktop_updater as updater


class Response(io.BytesIO):
    def geturl(self):
        return "https://github.com/download"


class DesktopUpdaterTests(unittest.TestCase):
    def release(self, tag="v99.0.0", digest=None):
        return {"tag_name": tag, "draft": False, "prerelease": False, "assets": [{
            "name": updater.ASSET_NAME, "state": "uploaded", "size": 4,
            "digest": digest or "sha256:" + "a" * 64,
            "browser_download_url": updater.RELEASE_BASE + tag + "/" + updater.ASSET_NAME,
        }]}

    def test_checks_versions_and_requires_official_digest_and_asset(self):
        def fetch(release):
            with patch.object(updater.urllib.request, "urlopen", return_value=Response(json.dumps(release).encode())):
                return updater._get_release()
        self.assertEqual(fetch(self.release())["version"], "v99.0.0")
        self.assertIsNone(fetch(self.release("v0.0.1")))
        self.assertIsNone(fetch(self.release("v99.0.0-beta")))
        with self.assertRaises(ValueError):
            fetch(self.release(digest="sha256:bad"))
        altered = self.release()
        altered["assets"][0]["browser_download_url"] = "https://example.com/TZeroAlgorithm.exe"
        with self.assertRaises(ValueError):
            fetch(altered)

    def test_download_verifies_size_hash_and_removes_bad_file(self):
        data = b"test"
        asset = {"url": "https://github.com/test", "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "update.exe"
            with patch.object(updater.urllib.request, "urlopen", return_value=Response(data)):
                updater._download(asset, destination, threading.Event())
            self.assertEqual(destination.read_bytes(), data)
            asset["sha256"] = "0" * 64
            with patch.object(updater.urllib.request, "urlopen", return_value=Response(data)):
                with self.assertRaises(ValueError):
                    updater._download(asset, destination, threading.Event())
            self.assertFalse(destination.exists())

    def test_cancelled_download_is_removed(self):
        cancel = threading.Event()
        cancel.set()
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "update.exe"
            with patch.object(updater.urllib.request, "urlopen", return_value=Response(b"test")):
                with self.assertRaises(InterruptedError):
                    updater._download({"url": "https://github.com/test", "size": 4, "sha256": "0" * 64}, destination, cancel)
            self.assertFalse(destination.exists())

    def test_replacement_script_treats_paths_as_data(self):
        current = r"C:\Users\name with spaces\'semi;colon\TZeroAlgorithm.exe"
        staged = r"C:\Users\name with spaces\'semi;colon\update.exe"
        with patch.object(updater.subprocess, "Popen") as popen:
            updater._start_replacement(current, staged, "a" * 64)
        args = popen.call_args.args[0]
        script = base64.b64decode(args[-1]).decode("utf-16le")
        self.assertNotIn(current, script)
        self.assertIn(base64.b64encode(current.encode()).decode(), script)
        self.assertIn("Get-FileHash -LiteralPath", script)
        self.assertIn("[IO.File]::Move($backup, $current)", script)


if __name__ == "__main__":
    unittest.main()
