import shutil
import unittest

from .test_open_owner import CI, OpenOwner

if CI or shutil.which("zsh"):
    class OpenOwnerFromZsh(OpenOwner, unittest.TestCase):
        shell, rc, plain = "zsh", ".zshrc", "-f"
        ask = "read -q '?update? [y/n] '"
