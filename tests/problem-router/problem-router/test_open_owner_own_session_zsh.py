import shutil
import unittest

from .test_open_owner import CI
from .test_open_owner_own_session import OwnSession

if CI or shutil.which("zsh"):
    class OwnSessionFromZsh(OwnSession, unittest.TestCase):
        shell, rc = "zsh", ".zshrc"
