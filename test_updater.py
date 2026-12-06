import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from updater import Release, download_installer, parse_release, version_tuple


class UpdaterTests(unittest.TestCase):
    def test_parse_and_compare(self):
        digest = hashlib.sha256(b"installer bytes").hexdigest()
        release = parse_release({
            "tag_name": "v1.2.3",
            "assets": [{
                "name": "AccesoFacil-Setup-1.2.3.exe",
                "browser_download_url": "https://github.com/pablopovar/acceso-facil/releases/download/v1.2.3/AccesoFacil-Setup-1.2.3.exe",
                "digest": f"sha256:{digest}",
                "size": 15,
            }],
        })
        self.assertEqual(release.version, "1.2.3")
        self.assertTrue(version_tuple(release.version) > version_tuple("1.2.2"))

    def test_download_checks_digest_and_size(self):
        content = b"installer bytes"
        digest = hashlib.sha256(content).hexdigest()
        release = Release("1.2.3", "https://github.com/fake", digest, len(content))
        with tempfile.TemporaryDirectory() as directory:
            with patch("updater.urlopen", return_value=io.BytesIO(content)):
                target = download_installer(release, Path(directory))
            self.assertEqual(target.read_bytes(), content)

    def test_rejects_corrupted_download(self):
        release = Release("1.2.3", "https://github.com/fake", "0" * 64, 5)
        with tempfile.TemporaryDirectory() as directory:
            with patch("updater.urlopen", return_value=io.BytesIO(b"wrong")):
                with self.assertRaises(ValueError):
                    download_installer(release, Path(directory))
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
