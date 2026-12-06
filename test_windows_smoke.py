"""Exercise the actual Windows credential backend on the release builder."""

import sys
import unittest

from credentials import CredentialStore


@unittest.skipUnless(sys.platform == "win32", "Windows Credential Manager only")
class WindowsCredentialTests(unittest.TestCase):
    def test_round_trip(self):
        vault = CredentialStore()
        target = "release-smoke-test"
        try:
            vault.save(target, "sample-user", "sample-password")
            self.assertEqual(vault.get(target), ("sample-user", "sample-password"))
        finally:
            vault.delete(target)


if __name__ == "__main__":
    unittest.main()
