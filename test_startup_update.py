import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from startup_update import check_for_update
from updater import Release
from version import APP_VERSION


class StartupUpdateTests(unittest.TestCase):
    def test_current_release_does_not_download_or_launch(self):
        release = Release(APP_VERSION, "https://github.com/example.exe", "0" * 64, 10)
        with patch("startup_update.latest_release", return_value=release), patch(
            "startup_update.download_installer"
        ) as download, patch("startup_update.subprocess.Popen") as launch:
            self.assertIsNone(check_for_update(delay=0))
        download.assert_not_called()
        launch.assert_not_called()

    def test_newer_release_downloads_and_silently_launches(self):
        release = Release("99.0.0", "https://github.com/example.exe", "0" * 64, 10)
        with tempfile.TemporaryDirectory() as directory:
            installer = Path(directory) / "setup.exe"
            with patch("startup_update.latest_release", return_value=release), patch(
                "startup_update.download_installer", return_value=installer
            ) as download, patch("startup_update.subprocess.Popen") as launch:
                self.assertEqual(check_for_update(delay=0), installer)
            download.assert_called_once()
            args = launch.call_args.args[0]
            self.assertEqual(args[0], str(installer))
            self.assertIn("/VERYSILENT", args)


if __name__ == "__main__":
    unittest.main()
