import shutil
import unittest

from .test_open_owner import CI
from .test_open_owner_coordinator import Coordinator

if CI or shutil.which("zsh"):
    class CoordinatorFromZsh(Coordinator, unittest.TestCase):
        shell, rc = "zsh", ".zshrc"
